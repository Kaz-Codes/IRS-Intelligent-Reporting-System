from app.logistics.routes.router import router
from app.logistics import packing_progress
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_EDIT_LOGISTICS
from app.logistics.helpers import (
    fetch_consignment, fetch_consignment_history,
    fetch_latest_consignment_history, revert,
    resolve_customer_id, recompute_job_derived, recompute_package_derived,
    recompute_hub_charges,
)
from app.logistics.serializers import serialize_consignment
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


        user = authorize(user_payload, CAN_EDIT_LOGISTICS, db)

        consignment = fetch_consignment(db, consignment_id)

        if not consignment:
            raise HTTPException(
                status_code=404,
                detail="Order not found"
            )

        consignment_history = fetch_consignment_history(db, consignment.id, change_history_id)
        latest_consignment_history = fetch_latest_consignment_history(db, consignment.id)

        if not consignment_history or not latest_consignment_history:
            raise HTTPException(
                status_code=404,
                detail="Order history not found"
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


        resolve_customer_id(consignment.order_group, db)


        db.flush()
        db.refresh(consignment)
        for job in consignment.order_group.jobs:
            recompute_job_derived(job)
        for package in consignment.packages:
            recompute_package_derived(package, consignment)
        recompute_hub_charges(consignment)
        packing_progress.recompute(db, consignment.order_group_id)

        db.commit()
        db.refresh(consignment)

        consignment = fetch_consignment(db, consignment.id)

        return {
            "status_code":200,
            "detail":"Order reverted",
            "data":serialize_consignment(consignment)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.logistics.routes.revert_update")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
