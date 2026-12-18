from app.trucking.routes.router import router
from app.notifications.lifecycle import notify_created
from app.trucking.helpers import job_reference
from app.trucking.schemas import TruckingConsignmentSchema
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_ADD_TRUCKING
from app.trucking.helpers import (
    create_consignment_object, fetch_consignment, link_vehicle, posted_refs,
    recompute_job_freight, recompute_vehicle_loads, sync_vehicle_containers, sync_consignment_lines, sync_invoices, resolve_posted_vehicle,
    resolve_transporter_id, sync_route_singulars, apply_job_sources,
)
from app.trucking.serializers import serialize_consignment
from app.trucking.allocation import over_allocation_message
from app.cross_module import snapshot_for_source
import logging

logger = logging.getLogger(__name__)

@router.post("/")
def create_consignment(
        consignment_data : TruckingConsignmentSchema,
        request : Request
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_ADD_TRUCKING, db)

        
        consignment = create_consignment_object(consignment_data, user)


        db.add(consignment)
        db.flush()


        consignment.taken_snapshot = snapshot_for_source(
            db, consignment.source, consignment.source_ref,
        )
        db.flush()


        apply_job_sources(db, consignment, consignment_data.sources)


        resolve_transporter_id(consignment, db)


        sync_route_singulars(consignment)


        for posted in consignment_data.vehicles:
            vehicle, _is_new = resolve_posted_vehicle(db, consignment, posted)
            db.flush()
            link_vehicle(db, consignment, vehicle, refs=posted_refs(posted))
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

        
        notify_created(
            db, "trucking", consignment.id,
            reference=job_reference(consignment),
            party=consignment.transporter_name or "no transporter named",
        )

        consignment = fetch_consignment(db, consignment.id)

        return {
            "status_code":201,
            "detail":"Trucking trip created",
            "data":serialize_consignment(consignment)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.trucking.routes.create_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
