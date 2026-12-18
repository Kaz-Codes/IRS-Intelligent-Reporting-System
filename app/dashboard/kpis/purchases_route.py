import logging
from datetime import date
from typing import Optional

from fastapi import HTTPException, Query, Request

from app.accounts.permissions import CAN_VIEW_PURCHASES_DASHBOARD
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.dashboard.kpis.purchases import blocks
from app.dashboard.kpis.purchases import helpers
from app.dashboard.kpis.router import router
from app.database import SessionLocal

logger = logging.getLogger(__name__)


@router.get("/purchases")
def kpis_purchases(request: Request,
                   date_from: Optional[date] = None,
                   date_to: Optional[date] = None,
                   all_data: bool = False,
                   date_field: Optional[str] = Query(None),
                   supplier: Optional[list[str]] = Query(None),
                   branch: Optional[list[str]] = Query(None),
                   sourcing_o: Optional[list[str]] = Query(None)):


    db = SessionLocal()
    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_PURCHASES_DASHBOARD, db)

        if date_from and date_to and date_from > date_to:
            raise HTTPException(status_code=400, detail="date_from cannot be after date_to")

        raw = helpers.gather(db, date_from, date_to, date_field,
                             supplier, branch, sourcing_o, all_data)
        return {"status_code": 200, "detail": "KPIs purchases fetched",
                "data": blocks.assemble(raw)}

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        logger.exception("Unhandled error in kpis_purchases")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()
