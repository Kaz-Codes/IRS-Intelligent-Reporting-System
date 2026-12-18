from app.trucking.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_TRUCKING
from app.trucking.helpers import fetch_all_consignment_history, fetch_consignment
from app.trucking.serializers import serialize_consignment_history
from typing import Optional
import logging

logger = logging.getLogger(__name__)

@router.get("/change-history/{consignment_id}")
def get_consignment_history_list(
    request : Request,
    consignment_id : int,
    include_reverted : Optional[bool] = False,
    page : int = 1,
    page_size : int = 20
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_VIEW_TRUCKING, db)

        consignment = fetch_consignment(db, consignment_id)

        if not consignment:
            raise HTTPException(
                status_code=404,
                detail="Trucking trip not found"
            )

        
        if page < 1:
            page = 1

        if page_size < 1 or page_size > 100:
            page_size = 20

        consignment_history, total = fetch_all_consignment_history(
            db, include_reverted, consignment.id, page, page_size
        )

        
        serialized_consignment_history = [
            serialize_consignment_history(history) for history in consignment_history
        ]

        return {
            "status_code":200,
            "detail":"Trucking trip history fetched",
            "data":serialized_consignment_history,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size if total else 0
            }
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.trucking.routes.get_consignment_history_list")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
