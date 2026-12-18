from datetime import date
from typing import Optional

from fastapi import Request, HTTPException, Query

from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_OVERVIEW_DASHBOARD
from app.dashboard.period import resolve_period, DEAD_STOCK_WINDOW_DAYS
from app.dashboard.whole.helpers import (
    IMPORTS_DATE_FIELDS, IMPORTS_DATE_DEFAULT,
    PURCHASES_DATE_FIELDS, PURCHASES_DATE_DEFAULT,
    TRUCKING_DATE_FIELDS, LOGISTICS_DATE_DEFAULT,
)
from app.dashboard.whole.serializers import serialize_overview
from app.dashboard.whole.routes.router import router
import logging

logger = logging.getLogger(__name__)


DEFAULT_DEAD_STOCK_DAYS = DEAD_STOCK_WINDOW_DAYS


def _section(date_from, date_to, field, allowed, default, all_data=False):


    start, end, kind = resolve_period(date_from, date_to, all_data=all_data)
    return {
        "from": start,
        "to": end,
        "kind": kind,
        "field": field if field in allowed else default,
    }


@router.get("/overview")
def overview_dashboard(
    request: Request,

    
    imports_date_from: Optional[date] = None,
    imports_date_to: Optional[date] = None,
    imports_date_field: Optional[str] = Query(
        None, description="eta_works | required_date"
    ),

    
    purchases_date_from: Optional[date] = None,
    purchases_date_to: Optional[date] = None,
    purchases_date_field: Optional[str] = Query(
        None, description="po_date | purchase"
    ),

    
    logistics_date_from: Optional[date] = None,
    logistics_date_to: Optional[date] = None,
    logistics_date_field: Optional[str] = Query(None, description="etd | eta"),


    logistics_all_data: bool = False,

    
    stores_date_from: Optional[date] = None,
    stores_date_to: Optional[date] = None,
    dead_stock_days: int = Query(DEFAULT_DEAD_STOCK_DAYS, ge=1, le=1825),


    shafts_only: bool = False,
):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)

        
        authorize(user_payload, CAN_VIEW_OVERVIEW_DASHBOARD, db)

        for label, start, end in [
            ("imports", imports_date_from, imports_date_to),
            ("purchases", purchases_date_from, purchases_date_to),
            ("logistics", logistics_date_from, logistics_date_to),
            ("stores", stores_date_from, stores_date_to),
        ]:
            if start and end and start > end:
                raise HTTPException(
                    status_code=400,
                    detail=f"{label}_date_from cannot be after {label}_date_to",
                )

        sections = {
            "imports": _section(
                imports_date_from, imports_date_to, imports_date_field,
                IMPORTS_DATE_FIELDS, IMPORTS_DATE_DEFAULT,
            ),
            "procurement": _section(
                purchases_date_from, purchases_date_to, purchases_date_field,
                PURCHASES_DATE_FIELDS, PURCHASES_DATE_DEFAULT,
            ),
            "logistics": _section(
                logistics_date_from, logistics_date_to, logistics_date_field,
                TRUCKING_DATE_FIELDS, LOGISTICS_DATE_DEFAULT, all_data=logistics_all_data,
            ),
            "stores": {"from": stores_date_from, "to": stores_date_to},
        }

        data = serialize_overview(db, sections, dead_stock_days, shafts_only)


        data["date_field_options"] = {
            "imports": [
                {"value": "eta_works", "label": "ETA at works"},
                {"value": "required_date", "label": "Required date"},
            ],
            "purchases": [
                {"value": "po_date", "label": "PO date (ordered)"},
                {"value": "purchase", "label": "Purchase date (bought)"},
            ],
            "logistics": [
                {"value": "etd", "label": "ETD (departure)"},
                {"value": "eta", "label": "ETA (arrival)"},
            ],
            
            "stores": [
                {"value": "issuance_date", "label": "Issuance date"},
            ],
        }

        return {
            "status_code": 200,
            "detail": "Overview dashboard fetched",
            "data": data,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.dashboard.whole.routes.overview_dashboard")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
