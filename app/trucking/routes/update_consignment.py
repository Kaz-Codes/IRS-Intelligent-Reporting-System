from app.trucking.routes.router import router
from app.notifications.lifecycle import notify_status_changed, notify_completed
from app.trucking.helpers import job_reference, job_tracking_status
from app.enums import VehicleTrackingStatus
from app.trucking.schemas import TruckingConsignmentSchema
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_EDIT_TRUCKING
from app.trucking.helpers import (
    updated_fields, apply_updates, new_vehicles_to_add,
    updated_vehicles, unlink_missing_vehicles, add_in_consignment_change_history,
    fetch_consignment, find_link, link_vehicle, posted_refs,
    recompute_job_freight, recompute_vehicle_loads, sync_vehicle_containers, sync_consignment_lines, sync_invoices, resolve_posted_vehicle,
    resolve_transporter_id, sync_route_singulars, apply_job_sources,
)
from app.trucking.models import TruckingVehicle
from app.trucking.serializers import serialize_consignment, serialize_many
from app.trucking.allocation import over_allocation_message
import logging

logger = logging.getLogger(__name__)


def _notify_status_lifecycle(db, consignment, status_before):
    try:
        status_after = job_tracking_status(consignment)


        if status_after is None or status_after == status_before:
            return

        reference = job_reference(consignment)
        party = consignment.transporter_name or "no transporter named"

        if status_after == VehicleTrackingStatus.DELIVERED.value:
            notify_completed(
                db, "trucking", consignment.id,
                reference=reference, party=party, status=status_after,
            )
            return

        notify_status_changed(
            db, "trucking", consignment.id,
            reference=reference,
            old_status=status_before,
            new_status=status_after,
        )

    except Exception:
        logger.exception(
            "Could not raise the lifecycle notification for trucking trip %s — "
            "swallowed; the update itself is already committed",
            getattr(consignment, "id", None),
        )


@router.put("/{consignment_id}")
def update_consignment(
        consignment_data : TruckingConsignmentSchema,
        request : Request,
        consignment_id : int
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_EDIT_TRUCKING, db)

        consignment = fetch_consignment(db, consignment_id)

        if consignment is None:
            raise HTTPException(
                status_code=404,
                detail="Trucking trip not found"
            )


        status_before = job_tracking_status(consignment)


        if consignment.is_locked:
            raise HTTPException(
                status_code=423,
                detail="This trucking trip is closed. An admin must reopen it before it can be edited."
            )

        updation_dict = updated_fields(consignment, consignment_data, db)
        new_vehicles = new_vehicles_to_add(consignment, consignment_data)
        vehicle_updates = updated_vehicles(consignment, consignment_data, db)

        
        present_vehicle_ids = [
            vehicle.id
            for vehicle in consignment_data.vehicles
            if vehicle.id is not None
        ]


        deleted_vehicles = unlink_missing_vehicles(consignment, present_vehicle_ids, db)


        created_vehicles = []
        for vehicle_schema in new_vehicles:
            vehicle, _is_new = resolve_posted_vehicle(db, consignment, vehicle_schema)
            created_vehicles.append((vehicle, vehicle_schema))

        db.flush()

        for vehicle, posted in created_vehicles:
            link_vehicle(db, consignment, vehicle, refs=posted_refs(posted))

        created_vehicles = [v for v, _ in created_vehicles]
        db.flush()

        
        add_in_consignment_change_history(updation_dict, serialize_many(created_vehicles), deleted_vehicles, vehicle_updates, consignment, user, db)

        
        apply_updates(updation_dict, consignment)


        resolve_transporter_id(consignment, db)


        sync_route_singulars(consignment)


        if consignment_data.sources is not None:
            apply_job_sources(db, consignment, consignment_data.sources)

        consignment_vehicles_map = {vehicle.id : vehicle for vehicle in consignment.vehicles}


        for updated_vehicle in vehicle_updates:
            vehicle_id = updated_vehicle.get("id")
            old_vehicle = consignment_vehicles_map.get(vehicle_id)
            if old_vehicle:
                apply_updates(updated_vehicle, old_vehicle)


        for posted in consignment_data.vehicles:
            vehicle = consignment_vehicles_map.get(posted.id)
            if vehicle is None:
                continue
            link = find_link(db, consignment.id, vehicle.id)
            if link is None:
                continue
            if posted.package_refs is not None:
                link.package_refs = [r.model_dump() for r in posted.package_refs]
            if posted.import_consignment_refs is not None:
                link.import_consignment_refs = [
                    r.model_dump() for r in posted.import_consignment_refs]
            if posted.item_allocations is not None:
                link.item_allocations = [a.model_dump() for a in posted.item_allocations]

        db.flush()


        refusal = over_allocation_message(consignment)
        if refusal:
            db.rollback()
            raise HTTPException(status_code=422, detail=refusal)

        sync_vehicle_containers(consignment)
        sync_consignment_lines(consignment)
        sync_invoices(db, consignment, consignment_data.invoices)
        recompute_vehicle_loads(consignment, db)
        recompute_job_freight(consignment, db)


        db.commit()
        db.refresh(consignment)

        consignment = fetch_consignment(db, consignment.id)

        
        _notify_status_lifecycle(db, consignment, status_before)

        return {
            "status_code":200,
            "detail":"Trucking trip updated",
            "data":serialize_consignment(consignment)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.trucking.routes.update_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
