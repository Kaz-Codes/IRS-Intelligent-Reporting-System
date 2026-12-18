from app.trucking.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_EDIT_TRUCKING
from app.trucking.helpers import (
    fetch_consignment, fetch_consignment_history,
    fetch_latest_consignment_history, revert,
    recompute_job_freight, recompute_vehicle_loads, sync_vehicle_containers, sync_consignment_lines, resolve_transporter_id, sync_route_singulars, sync_job_sources,
)
from app.trucking.serializers import serialize_consignment
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)

@router.put("/revert-update/{consignment_id}/{change_history_id}")
def revert_update(
        consignment_id : int,
        change_history_id : int,
        request : Request
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_EDIT_TRUCKING, db)

        consignment = fetch_consignment(db, consignment_id)

        if not consignment:
            raise HTTPException(
                status_code=404,
                detail="Trucking trip not found"
            )

        consignment_history = fetch_consignment_history(db, consignment.id, change_history_id)
        latest_consignment_history = fetch_latest_consignment_history(db, consignment.id)

        if not consignment_history or not latest_consignment_history:
            raise HTTPException(
                status_code=404,
                detail="Trucking trip history not found"
            )

        if consignment_history.is_reverted:
            raise HTTPException(
                status_code=400,
                detail="Changes have already been reverted"
            )

        if consignment_history.id != latest_consignment_history.id:
            raise HTTPException(
                status_code=400,
                detail="Revert latest changes first"
            )

        
        consignment_history.is_reverted = True
        consignment_history.reverted_by_id = user.id
        consignment_history.reverted_at = datetime.now(timezone.utc)

        
        revert(consignment_history, consignment, db)


        resolve_transporter_id(consignment, db)


        sync_route_singulars(consignment)


        sync_job_sources(consignment)


        sync_vehicle_containers(consignment)
        sync_consignment_lines(consignment)
        recompute_vehicle_loads(consignment, db)
        recompute_job_freight(consignment, db)

        db.commit()
        db.refresh(consignment)

        consignment = fetch_consignment(db, consignment.id)

        return {
            "status_code":200,
            "detail":"Trucking trip reverted",
            "data":serialize_consignment(consignment)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.trucking.routes.revert_update")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
