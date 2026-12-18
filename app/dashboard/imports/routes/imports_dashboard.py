from app.dashboard.imports.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_IMPORTS_DASHBOARD
from app.dashboard.imports.helpers import (
    fetch_consignments, fetch_filtered_consigments, source_coverage,
    fetch_shaft_lines, fetch_period_lines, DATE_FIELD_OPTIONS, DATE_FIELD_DEFAULT,
    fetch_all_consignments, fetch_open_shaft_rows,
)
from app.dashboard.imports.calculations import (
    shafts_from_lines, period_value_from_lines, population_from_lines,
)
from app.dashboard.period import resolve_period, serialize_period
from app.dashboard.imports.serializers import serialize_imports_dashboard
from typing import Optional
from datetime import date
import logging
from app.imports.order_view import (
    line_category, line_item_master, order_branch_name,
    order_origin, order_supplier_name,
)

logger = logging.getLogger(__name__)

@router.get("/imports")
def imports_dashboard(
    request : Request,
    work : Optional[str] = None,
    supplier : Optional[str] = None,
    country : Optional[str] = None,
    item_category : Optional[str] = None,
    status : Optional[str] = None,
    mode_of_shipment : Optional[str] = None,
    from_date : Optional[date] = None,
    to_date : Optional[date] = None,
    
    date_from : Optional[date] = None,
    date_to : Optional[date] = None,


    date_field : Optional[str] = None,
    
    search : Optional[str] = None,
    
    shafts_only : bool = False,
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_VIEW_IMPORTS_DASHBOARD, db)

        period_from, period_to, period_kind = resolve_period(date_from, date_to)

        consignments = fetch_consignments(db)
        period_lines = fetch_period_lines(
            db, period_from, period_to, date_field, work, supplier, country,
            shafts_only,
        )


        all_consignments = fetch_all_consignments(db, shafts_only=shafts_only)


        shaft_rows = fetch_open_shaft_rows(db) if shafts_only else None


        all_shaft_lines = fetch_shaft_lines(db) if shafts_only else None

        filtered_consignments = fetch_filtered_consigments(
            db, work, status, item_category, supplier, country,
            from_date, to_date, mode_of_shipment,
            period_from, period_to,
            date_field=date_field, search=search, shafts_only=shafts_only,
        )

        works = set()
        suppliers = set()
        countries = set()
        item_categories = set()
        statuses = set()

        for consignment in consignments:


            branch_name = order_branch_name(consignment)
            if branch_name:
                works.add(branch_name)
            supplier_name = order_supplier_name(consignment)
            if supplier_name:
                suppliers.add(supplier_name)
            origin = order_origin(consignment)
            if origin:
                countries.add(origin)
            for item in consignment.items:
                if line_item_master(item) and line_category(item):
                    item_categories.add(line_category(item))

            if consignment.current_status:
                statuses.add(consignment.current_status)


        data = {
            "consignments": serialize_imports_dashboard(
                filtered_consignments, period_from, period_to, shafts_only,


                shafts=shafts_from_lines(fetch_shaft_lines(
                    db, period_from, period_to, date_field, work, supplier, country
                )),
                period_value=period_value_from_lines(period_lines),
                population=population_from_lines(period_lines),


                all_consignments=all_consignments,
                period_lines=period_lines,
                shaft_rows=shaft_rows,
                all_shaft_lines=all_shaft_lines,
                
                
                today=date.today(),
            ),
            
            
            "period": serialize_period(period_from, period_to, period_kind),
            "coverage": source_coverage(db, period_from, period_to, date_field),
            
            
            "date_field": date_field or DATE_FIELD_DEFAULT,
            "date_field_options": DATE_FIELD_OPTIONS,
            "works" : sorted(works),
            "suppliers" : sorted(suppliers),
            "countries" : sorted(countries),
            "item_categories" : sorted(item_categories),
            "status" : sorted(statuses)
        }

        return {
            "status_code":200,
            "detail":"Imports dashboard fetched",
            "data": data
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.dashboard.imports.routes.imports_dashboard")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
