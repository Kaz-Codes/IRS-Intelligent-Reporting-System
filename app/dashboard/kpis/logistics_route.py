import logging
from datetime import date
from typing import Optional

from fastapi import HTTPException, Query, Request

from app.accounts.permissions import CAN_VIEW_LOGISTICS_DASHBOARD
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.dashboard.kpis.logistics import blocks
from app.dashboard.kpis.logistics import helpers
from app.dashboard.kpis.router import router
from app.database import SessionLocal

logger = logging.getLogger(__name__)


@router.get("/logistics")
def kpis_logistics(request: Request,
                   date_from: Optional[date] = None,
                   date_to: Optional[date] = None,
                   all_data: bool = False,
                   movement_type: Optional[list[str]] = Query(None),
                   transporter: Optional[list[str]] = Query(None),
                   shipment_scope: Optional[str] = Query(None)):


    db = SessionLocal()
    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_LOGISTICS_DASHBOARD, db)

        if date_from and date_to and date_from > date_to:
            raise HTTPException(status_code=400, detail="date_from cannot be after date_to")

        raw = helpers.gather(db, date_from, date_to, movement_type, transporter,
                             all_data, shipment_scope=shipment_scope)
        return {"status_code": 200, "detail": "KPIs logistics fetched",
                "data": blocks.assemble(raw)}

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        logger.exception("Unhandled error in kpis_logistics")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()
