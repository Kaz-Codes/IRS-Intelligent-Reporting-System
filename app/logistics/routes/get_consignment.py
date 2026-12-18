from app.logistics.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_LOGISTICS
from app.logistics.helpers import fetch_consignment
from app.logistics import batching
from app.logistics.serializers import serialize_consignment
import logging

logger = logging.getLogger(__name__)

@router.get("/{consignment_id}")
def get_consignment(
    request : Request,
    consignment_id : int
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_VIEW_LOGISTICS, db)

        consignment = fetch_consignment(db, consignment_id)

        if not consignment:
            raise HTTPException(
                status_code=404,
                detail="Order not found"
            )

        is_founding = batching.is_current_founding(db, consignment)
        batches_ever = batching.group_batch_count(db, consignment.order_group_id)

        return {
            "status_code":200,
            "detail":"Order fetched",
            "data":serialize_consignment(consignment, batches_ever=batches_ever, is_founding=is_founding)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.logistics.routes.get_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
