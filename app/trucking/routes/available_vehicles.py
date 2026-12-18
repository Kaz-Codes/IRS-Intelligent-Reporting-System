from fastapi import HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.accounts.permissions import CAN_VIEW_TRUCKING
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.database import SessionLocal
from app.enums import VehicleTrackingStatus
from app.trucking.allocation import job_allocatable_items
from app.trucking.models import TruckingVehicle, TruckingVehicleJob
from app.trucking.routes.router import router

import logging

logger = logging.getLogger(__name__)


LOADABLE = [
    VehicleTrackingStatus.GOING_TO_LOAD.value,
    VehicleTrackingStatus.LOADING.value,
]

IN_LINE = LOADABLE + [VehicleTrackingStatus.ON_ROAD.value]


def _num(value):
    return float(value) if value is not None else None


def _job_lines(link):


    job = link.consignment
    if job is None:
        return []

    packages = {
        str(line.get("source_package_id")): line
        for line in (job.taken_snapshot or [])
        if line.get("source_package_id")
    }

    lines = [{
        "label": packages[str(ref.get("package_id"))].get("label"),
        "details": packages[str(ref.get("package_id"))].get("item_details"),
        "gross_weight": _num(packages[str(ref.get("package_id"))].get("gross_weight")),
    } for ref in (link.package_refs or [])
        if str(ref.get("package_id")) in packages]


    items = job_allocatable_items(job)

    for row in (link.item_allocations or []):
        item = items.get(str(row.get("item_id")))
        if item is None:
            continue
        lines.append({
            "label": item.get("item_details"),
            "details": item.get("uom"),
            "quantity": _num(row.get("quantity")),
            "gross_weight": _num(row.get("weight")),
        })

    return lines


@router.get("/available-vehicles")
def available_vehicles(
    request: Request,
    exclude_job: int | None = None,


    statuses: list[str] | None = Query(None),
):
    db = SessionLocal()

    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_TRUCKING, db)

        vehicles = db.execute(
            select(TruckingVehicle)
            .where(TruckingVehicle.is_deleted == False)
            .where(TruckingVehicle.tracking_status.in_(statuses or LOADABLE))
            .options(
                selectinload(TruckingVehicle.job_links)
                .selectinload(TruckingVehicleJob.consignment)
            )
            .order_by(TruckingVehicle.id.desc())
        ).scalars().all()

        rows = []
        for vehicle in vehicles:
            links = [l for l in vehicle.job_links if not l.is_deleted]


            if exclude_job is not None and any(l.consignment_id == exclude_job for l in links):
                continue

            rows.append({
                "id": vehicle.id,
                "vehicle_number": vehicle.vehicle_number,
                "vehicle_type": vehicle.vehicle_type,
                "driver_phone": vehicle.driver_phone,
                "tracking_status": vehicle.tracking_status,
                
                
                "containers": vehicle.containers or [],
                "container_no": vehicle.container_no,
                "container_type": vehicle.container_type,
                
                
                "no_of_packages": vehicle.no_of_packages,
                "gross_weight": _num(vehicle.gross_weight),
                "quoted_freight": _num(vehicle.quoted_freight),
                "actual_freight": _num(vehicle.actual_freight),
                "jobs": [{
                    "consignment_id": link.consignment_id,
                    "reference_no": link.consignment.reference_no if link.consignment else None,
                    "movement_type": link.consignment.movement_type if link.consignment else None,
                    "packages": len(link.package_refs or []),
                    "lines": _job_lines(link),
                } for link in links],
            })

        return {"status_code": 200, "detail": "Available vehicles", "data": rows}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Unhandled error in app.trucking.routes.available_vehicles")
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()
