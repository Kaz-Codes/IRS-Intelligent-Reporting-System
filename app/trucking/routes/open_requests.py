from app.trucking.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_TRUCKING
from app.cross_module import derive_open_requests
import logging

logger = logging.getLogger(__name__)


@router.get("/open-requests")
def open_requests(request : Request):

    db = SessionLocal()

    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_TRUCKING, db)

        requests = derive_open_requests(db)

        return {
            "status_code": 200,
            "detail": "Open trucking requests fetched",
            "data": requests,
            "total": len(requests),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.trucking.routes.open_requests")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
