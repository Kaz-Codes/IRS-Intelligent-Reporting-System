from app.logistics.routes.router import router
from app.logistics import packing_progress
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import require_admin
from app.logistics.helpers import fetch_consignment
from app.logistics import batching
from app.logistics.serializers import serialize_consignment
import logging

logger = logging.getLogger(__name__)

@router.post("/undo-delete/{consignment_id}")
def undo_delete(
        consignment_id : int,
        request : Request
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = require_admin(user_payload, db)

        consignment = fetch_consignment(db, consignment_id)

        if not consignment:
            raise HTTPException(
                status_code=404,
                detail="Order not found"
            )

        if not consignment.is_deleted:
            raise HTTPException(
                status_code=400,
                detail="Order is not deleted"
            )

        
        consignment.is_deleted = False
        consignment.deleted_by_id = None
        consignment.deleted_at = None


        batching.sync_group_deleted_state(db, consignment.order_group_id)

        
        packing_progress.recompute(db, consignment.order_group_id)

        db.commit()
        db.refresh(consignment)

        consignment = fetch_consignment(db, consignment.id)
        is_founding = batching.is_current_founding(db, consignment)
        batches_ever = batching.group_batch_count(db, consignment.order_group_id)

        return {
            "status_code":200,
            "detail":"Order restored",
            "data":serialize_consignment(consignment, batches_ever=batches_ever, is_founding=is_founding)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.logistics.routes.undo_delete")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
