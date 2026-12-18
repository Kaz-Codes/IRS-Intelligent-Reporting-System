from app.dashboard.purchases.routes.router import router
from fastapi import Request, HTTPException, Query
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_PURCHASES_DASHBOARD
from app.dashboard.purchases.helpers import (
    fetch_filtered_consignments, option_lists, source_coverage,
    DATE_FIELDS, DATE_FIELD_DEFAULT, DATE_FIELD_OPTIONS,
)
from app.dashboard.period import resolve_period, serialize_period
from app.dashboard.purchases.serializers import serialize_purchases_dashboard
from app.dashboard.purchases.calculations import (
    PURCHASE_STATUSES, group_orders, order_status,
)
from typing import Optional
from datetime import date
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

logger = logging.getLogger(__name__)


def _run_with_own_session(fn, *args, **kwargs):


    db = SessionLocal()
    try:
        return fn(db, *args, **kwargs)
    finally:
        db.close()


@router.get("/purchases")
def purchases_dashboard(
    request : Request,
    status : Optional[list[str]] = Query(None),
    supplier : Optional[list[str]] = Query(None),
    branch : Optional[list[str]] = Query(None),
    item_category : Optional[list[str]] = Query(None),
    mop : Optional[list[str]] = Query(None),
    sourcing_o : Optional[list[str]] = Query(None),
    po_from_date : Optional[date] = None,
    po_to_date : Optional[date] = None,
    search : Optional[str] = None,
    
    date_from : Optional[date] = None,
    date_to : Optional[date] = None,
    
    date_field : Optional[str] = None,
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)

        
        authorize(user_payload, CAN_VIEW_PURCHASES_DASHBOARD, db)


        period_from, period_to, period_kind = resolve_period(date_from, date_to)


        field = date_field if date_field in DATE_FIELDS else DATE_FIELD_DEFAULT


        jobs = {
            "rows": (fetch_filtered_consignments, (
                supplier, branch, item_category, mop,
                sourcing_o, po_from_date, po_to_date, search,
                period_from, period_to, field,
            )),
            "coverage": (source_coverage, (period_from, period_to, field)),
            "option_lists": (option_lists, ()),
        }
        results = {}
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = {
                pool.submit(_run_with_own_session, fn, *args): name
                for name, (fn, args) in jobs.items()
            }
            for future in as_completed(futures):
                results[futures[future]] = future.result()

        rows = results["rows"]


        if status:
            wanted = set(status)
            rows = [
                line
                for lines in group_orders(rows)
                if order_status(lines) in wanted
                for line in lines
            ]

        data = {


            **serialize_purchases_dashboard(rows, period_from, period_to, date_field=field,
                                            branch_filtered=bool(branch)),


            "period": serialize_period(period_from, period_to, period_kind),
            "coverage": results["coverage"],
            "date_field": field,
            "date_field_options": DATE_FIELD_OPTIONS,
            "statuses": PURCHASE_STATUSES,
            **results["option_lists"],
        }

        return {
            "status_code": 200,
            "detail": "Purchases dashboard fetched",
            "data": data,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.dashboard.purchases.routes.purchases_dashboard")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
