from fastapi import Request, HTTPException
from sqlalchemy import func, select
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_ADD_LOGISTICS
from app.database import SessionLocal
from app.logistics.models import LogisticsOrderGroup
from app.logistics.routes.router import router
import logging

logger = logging.getLogger(__name__)


@router.get("/check-mo")
def check_mo(request: Request, mo_no: str):
    db = SessionLocal()
    try:
        authorize(authenticate(request), CAN_ADD_LOGISTICS, db)

        mo_no = mo_no.strip()
        if not mo_no:
            raise HTTPException(status_code=422, detail="mo_no is required")


        order_group_id = db.execute(
            select(LogisticsOrderGroup.id)
            .where(func.lower(func.trim(LogisticsOrderGroup.mo_no)) == mo_no.lower())
            .where(LogisticsOrderGroup.is_deleted == False)  # noqa: E712
            .limit(1)
        ).scalar()

        return {
            "status_code": 200,
            "detail": "MO checked",
            "data": {"exists": order_group_id is not None, "order_group_id": order_group_id},
        }

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        logger.exception("Unhandled error in app.logistics.routes.check_mo")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()
