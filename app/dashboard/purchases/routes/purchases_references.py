from datetime import date
from typing import Optional

from fastapi import Request, HTTPException, Query

from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_PURCHASES_DASHBOARD
from app.dashboard.period import resolve_period
from app.dashboard.references import (
    DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, paginate, search_filter,
)
from app.dashboard.purchases.helpers import fetch_filtered_consignments
from app.dashboard.purchases import calculations as calc
from app.dashboard.purchases.routes.router import router
import logging

logger = logging.getLogger(__name__)


def _category_month_suppliers(rows, orders, opts):


    category, month = opts.get("category"), opts.get("month")
    if not category:
        raise HTTPException(
            status_code=400,
            detail="category is required for 'category_month_suppliers'")

    items = calc.category_month_suppliers(
        rows, category, month, opts.get("date_field"))

    rows_out = [
        {
            "id": r["supplier"],
            "reference": r["supplier"],


            "detail": f"{r['spend_pct']:.1f}% of the month",
            "meta": f"{r['orders']:,} purchase order{'' if r['orders'] == 1 else 's'}",
            "badge": f"PKR {float(r['spend']):,.0f}",
            
            
            "spend": r["spend"],
            "spend_pct": r["spend_pct"],
            "orders": r["orders"],
        }
        for r in items
    ]

    if opts.get("list_search"):
        rows_out = search_filter(rows_out, opts["list_search"])

    return paginate(rows_out, opts.get("page"), opts.get("page_size"),
                    unit="supplier")


def _category_month_items(rows, orders, opts):


    category, month = opts.get("category"), opts.get("month")
    if not category:
        raise HTTPException(
            status_code=400,
            detail="category is required for 'category_month_items'")

    items = calc.category_month_items(
        rows, category, month, opts.get("date_field"))

    rows_out = [
        {
            "id": r["item_code"] or r["item"] or "(unnamed)",
            "reference": r["item"] or r["item_code"] or "(unnamed)",
            "detail": f"{r['spend_pct']:.1f}% of the month",
            "meta": r["item_code"],
            "badge": f"PKR {float(r['spend']):,.0f}",
            "item_code": r["item_code"],
            "item": r["item"],
            "uom": r["uom"],
            "spend": r["spend"],
            "spend_pct": r["spend_pct"],
            "quantity": r["quantity"],
            "orders": r["orders"],
            "suppliers": r["suppliers"],
        }
        for r in items
    ]

    if opts.get("list_search"):
        rows_out = search_filter(rows_out, opts["list_search"])

    return paginate(rows_out, opts.get("page"), opts.get("page_size"),
                    unit="item")


BUILDERS = {
    "category_month_suppliers": _category_month_suppliers,
    "category_month_items": _category_month_items,
}


@router.get("/purchases/references")
def purchases_references(
    request: Request,
    key: str = Query(..., description=" | ".join(sorted(BUILDERS))),
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),

    status: Optional[list[str]] = Query(None),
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
    
    
    list_search: Optional[str] = None,


    category: Optional[str] = None,
    month: Optional[str] = Query(None, description="YYYY-MM"),
):
    if key not in BUILDERS:
        raise HTTPException(status_code=400, detail=f"Unknown reference key '{key}'")

    db = SessionLocal()

    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_PURCHASES_DASHBOARD, db)

        period_from, period_to, _kind = resolve_period(date_from, date_to)


        rows = fetch_filtered_consignments(
            db, supplier, branch, item_category, mop, sourcing_o,
            po_from_date, po_to_date, search,
            period_from, period_to, date_field,
            category=category, month=month,
        )
        orders = calc.group_orders(rows)


        if status:
            wanted = set(status)
            orders = [lines for lines in orders if calc.order_status(lines) in wanted]


        opts = {
            "page": page,
            "page_size": page_size,
            "list_search": list_search,
            "date_field": date_field,
            "category": category,
            "month": month,
        }

        return {
            "status_code": 200,
            "detail": "Purchases references fetched",
            "data": BUILDERS[key](rows, orders, opts),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.dashboard.purchases.routes.purchases_references")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
