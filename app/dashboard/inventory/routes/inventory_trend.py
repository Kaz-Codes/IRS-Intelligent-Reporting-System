from datetime import date
from typing import Optional

from fastapi import Request, HTTPException, Query

from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_INVENTORY_DASHBOARD
from app.dashboard.period import resolve_period, serialize_period
from app.dashboard.inventory.helpers import (
    category_stock_rows, issuance_by_day, purchases_by_day, trend_coverage,
)
from app.dashboard.inventory.trend import top_categories, trend_payload
from app.dashboard.inventory.routes.router import router
import logging

logger = logging.getLogger(__name__)


@router.get("/inventory/purchase-issuance-trend")
def purchase_issuance_trend(
    request: Request,


    start: Optional[date] = None,
    end: Optional[date] = None,
    branch: Optional[list[str]] = Query(None),
):
    db = SessionLocal()
    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_INVENTORY_DASHBOARD, db)

        period_from, period_to, period_kind = resolve_period(start, end)

        purchase_cov, issuance_cov = trend_coverage(db, branch)
        payload = trend_payload(
            period_from, period_to,
            purchases_by_day(db, period_from, period_to, branch),
            issuance_by_day(db, period_from, period_to, branch),
            purchase_cov, issuance_cov,
        )
        payload["period"] = serialize_period(period_from, period_to, period_kind)

        return {
            "status_code": 200,
            "detail": "Purchase vs issuance trend fetched",
            "data": payload,
        }

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        logger.exception("Unhandled error in purchase_issuance_trend")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()


@router.get("/inventory/top-categories")
def inventory_top_categories(
    request: Request,
    start: Optional[date] = None,
    end: Optional[date] = None,
    branch: Optional[list[str]] = Query(None),
    limit: int = Query(5, ge=1, le=20),
):
    db = SessionLocal()
    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_INVENTORY_DASHBOARD, db)

        period_from, period_to, period_kind = resolve_period(start, end)


        period_days = (period_to - period_from).days + 1

        payload = top_categories(
            category_stock_rows(db, period_from, period_to, branch),
            period_days, limit=limit,
        )
        payload["period"] = serialize_period(period_from, period_to, period_kind)
        payload["period_days"] = period_days

        return {
            "status_code": 200,
            "detail": "Top categories fetched",
            "data": payload,
        }

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        logger.exception("Unhandled error in inventory_top_categories")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()
