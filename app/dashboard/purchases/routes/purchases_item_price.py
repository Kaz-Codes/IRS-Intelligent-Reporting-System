from datetime import date
from typing import Optional

from fastapi import Request, HTTPException, Query

from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_PURCHASES_DASHBOARD
from app.dashboard.period import resolve_period
from app.dashboard.purchases.helpers import fetch_filtered_consignments
from app.dashboard.purchases import calculations as calc
from app.dashboard.purchases.routes.router import router
import logging

logger = logging.getLogger(__name__)


@router.get("/purchases/item-price")
def purchases_item_price(
    request: Request,
    item_code: str = Query(..., description="The item whose price history to draw"),


    month: Optional[str] = Query(None, description="YYYY-MM"),

    supplier: Optional[list[str]] = Query(None),
    branch: Optional[list[str]] = Query(None),
    item_category: Optional[list[str]] = Query(None),
    mop: Optional[list[str]] = Query(None),
    sourcing_o: Optional[list[str]] = Query(None),
    po_from_date: Optional[date] = None,
    po_to_date: Optional[date] = None,
    search: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    date_field: Optional[str] = None,
):
    db = SessionLocal()

    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_PURCHASES_DASHBOARD, db)

        period_from, period_to, _kind = resolve_period(date_from, date_to)


        rows = fetch_filtered_consignments(
            db, supplier, branch, item_category, mop, sourcing_o,
            po_from_date, po_to_date, search,
            period_from, period_to, date_field,
            item_code=item_code,
        )


        series = calc.item_price_series(rows, item_code, date_field, month)

        return {
            "status_code": 200,
            "detail": "Item price history fetched",
            "data": series,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        logger.exception(
            "Unhandled error in app.dashboard.purchases.routes.purchases_item_price")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
