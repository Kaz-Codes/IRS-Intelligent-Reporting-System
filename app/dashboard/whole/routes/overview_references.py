from datetime import date
from typing import Optional

from fastapi import Request, HTTPException, Query

from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_OVERVIEW_DASHBOARD
from app.dashboard.period import resolve_period, DEAD_STOCK_WINDOW_DAYS
from app.dashboard.references import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE
from app.dashboard.whole import references as refs
from app.dashboard.whole.helpers import (
    IMPORTS_DATE_FIELDS, IMPORTS_DATE_DEFAULT,
    PURCHASES_DATE_FIELDS, PURCHASES_DATE_DEFAULT,
    TRUCKING_DATE_FIELDS, LOGISTICS_DATE_DEFAULT,
)
from app.dashboard.whole.routes.router import router
import logging

logger = logging.getLogger(__name__)


DEFAULT_DEAD_STOCK_DAYS = DEAD_STOCK_WINDOW_DAYS


BUILDERS = {
    "imports.period_value":  ("imports", lambda db, w, o, p, s, q: refs.imports_value_references(
        db, w["from"], w["to"], w["field"], o["shafts_only"], page=p, page_size=s, search=q)),
    "imports.in_process":    ("imports", lambda db, w, o, p, s, q: refs.imports_in_process_references(
        db, w["from"], w["to"], w["field"], o["shafts_only"], page=p, page_size=s, search=q)),
    "imports.arrived":       ("imports", lambda db, w, o, p, s, q: refs.imports_status_references(
        db, "arrived", w["from"], w["to"], w["field"], o["shafts_only"], page=p, page_size=s, search=q)),
    "imports.cancelled":     ("imports", lambda db, w, o, p, s, q: refs.imports_status_references(
        db, "cancelled", w["from"], w["to"], w["field"], o["shafts_only"], page=p, page_size=s, search=q)),
    "imports.delayed":       ("imports", lambda db, w, o, p, s, q: refs.imports_delayed_references(
        db, w["from"], w["to"], w["field"], o["shafts_only"], page=p, page_size=s, search=q)),

    "procurement.period_value": ("procurement", lambda db, w, o, p, s, q: refs.procurement_value_references(
        db, w["from"], w["to"], w["field"], page=p, page_size=s, search=q)),
    "procurement.delay":        ("procurement", lambda db, w, o, p, s, q: refs.procurement_delay_references(
        db, w["from"], w["to"], w["field"], page=p, page_size=s, search=q)),

    "logistics.trucking_cost":     ("logistics", lambda db, w, o, p, s, q: refs.trucking_cost_references(
        db, w["from"], w["to"], w["field"], page=p, page_size=s, search=q)),
    "logistics.shipments_handled": ("logistics", lambda db, w, o, p, s, q: refs.shipments_handled_references(
        db, w["from"], w["to"], w["field"], page=p, page_size=s, search=q)),

    "stores.stock_value": ("stores", lambda db, w, o, p, s, q: refs.stock_value_references(
        db, page=p, page_size=s, search=q)),
    "stores.dead_stock":  ("stores", lambda db, w, o, p, s, q: refs.dead_stock_references(
        db, o["dead_stock_days"], page=p, page_size=s, search=q)),
    "stores.issuance":    ("stores", lambda db, w, o, p, s, q: refs.issuance_references(
        db, w["from"], w["to"], page=p, page_size=s, search=q)),
}

FIELD_SETS = {
    "imports": (IMPORTS_DATE_FIELDS, IMPORTS_DATE_DEFAULT),
    "procurement": (PURCHASES_DATE_FIELDS, PURCHASES_DATE_DEFAULT),
    "logistics": (TRUCKING_DATE_FIELDS, LOGISTICS_DATE_DEFAULT),
    "stores": ({}, None),
}


@router.get("/overview/references")
def overview_references(
    request: Request,
    key: str = Query(..., description=" | ".join(sorted(BUILDERS))),
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),


    list_search: Optional[str] = None,


    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    date_field: Optional[str] = None,
    
    all_data: bool = False,

    
    shafts_only: bool = False,
    dead_stock_days: int = Query(DEFAULT_DEAD_STOCK_DAYS, ge=1, le=1825),
):
    if key not in BUILDERS:
        raise HTTPException(status_code=400, detail=f"Unknown reference key '{key}'")

    db = SessionLocal()

    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_OVERVIEW_DASHBOARD, db)

        if date_from and date_to and date_from > date_to:
            raise HTTPException(status_code=400,
                                detail="date_from cannot be after date_to")

        section, build = BUILDERS[key]
        allowed, default = FIELD_SETS[section]
        start, end, _kind = resolve_period(date_from, date_to, all_data=all_data)

        window = {
            "from": start,
            "to": end,
            "field": date_field if date_field in allowed else default,
        }
        options = {
            "shafts_only": shafts_only,
            "dead_stock_days": dead_stock_days,
        }

        return {
            "status_code": 200,
            "detail": "Overview references fetched",
            "data": build(db, window, options, page, page_size, list_search),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.dashboard.whole.routes.overview_references")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
