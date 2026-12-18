from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import Request, HTTPException, Query

from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_INVENTORY_DASHBOARD
from app.dashboard.period import resolve_period, RUNNING_OUT_DAYS
from app.dashboard.references import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, paginate
from app.dashboard.inventory.helpers import (
    fetch_filtered_stock, consumption_map, reorder_level_map, issuance_windows,
    latest_purchase_map, issuance_totals_by_item, issued_value_by_item,
    STOCK_BRANCH_TO_FACTORY_CODE,
)
from app.dashboard.inventory.serializers import serialize_rows
from app.dashboard.inventory import calculations as calc
from app.dashboard.inventory.routes.router import router
import logging

logger = logging.getLogger(__name__)


CLASSES = {
    "dead":         lambda i, days: calc.movement_class(i) == calc.MOVE_DEAD,
    "slow":         lambda i, days: calc.movement_class(i) == calc.MOVE_SLOW,
    "fast":         lambda i, days: calc.movement_class(i) == calc.MOVE_FAST,
    "out_of_stock": lambda i, days: i["stock_status"] == calc.OUT_OF_STOCK,
    "running_out":  lambda i, days: days is not None and 0 < days <= RUNNING_OUT_DAYS,
}


def _multi(values):


    if not values:
        return None
    out = []
    for value in values:
        out += [part.strip() for part in str(value).split(",") if part.strip()]
    return out or None


def _table_search(rows, term):


    term = (term or "").strip().lower()
    if not term:
        return rows
    return [
        r for r in rows
        if term in " ".join(str(r.get(f) or "") for f in
                            ("item_code", "name", "specification")).lower()
    ]


def _name_and_spec(item, masters):


    master = masters.get(item["item_code"])
    if master and master[0]:
        name = master[0]
    else:
        name = (item.get("item") or "").split("|")[0].strip() or item.get("item")
    spec = master[1] if master else None
    
    
    if spec is not None and spec.strip() in ("", "-"):
        spec = None
    return name, spec


@router.get("/inventory/items")
def inventory_items(
    request: Request,
    item_class: str = Query(..., alias="class",
                            description=" | ".join(sorted(CLASSES))),
    page: int = Query(1, ge=1),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),

    status: Optional[list[str]] = Query(None),
    reorder_status: Optional[list[str]] = Query(None),
    movement: Optional[list[str]] = Query(None),
    category: Optional[list[str]] = Query(None),
    branch: Optional[list[str]] = Query(None),
    item: Optional[list[str]] = Query(None),
    search: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    
    
    list_search: Optional[str] = None,
):
    if item_class not in CLASSES:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown class '{item_class}'. Expected one of: "
                   f"{', '.join(sorted(CLASSES))}",
        )

    db = SessionLocal()

    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_INVENTORY_DASHBOARD, db)

        period_from, period_to, _kind = resolve_period(date_from, date_to)

        branch, category, item = _multi(branch), _multi(category), _multi(item)

        consumption = consumption_map(db)
        reorder_levels = reorder_level_map(db)
        issuance, windows = issuance_windows(db)
        purchase_map = latest_purchase_map(db)

        rows = serialize_rows(
            fetch_filtered_stock(db, branch, item, category, search),
            consumption, reorder_levels, issuance,
            purchase_map, windows["from_12m"],
        )


        if status:
            rows = [r for r in rows if r["stock_status"] in set(status)]
        if reorder_status:
            rows = [r for r in rows if r["reorder_status"] in set(reorder_status)]
        if movement:


            rows = [r for r in rows if calc.movement_class(r) in set(movement)]


        selected, cover, row_branch = [], {}, {}
        for row in rows:
            key = (row["branch"], row["item_code"], row["item"])
            
            
            cover[key] = calc.days_of_cover(
                {"available_qty": row["available_qty"],
                 "item_code": row["item_code"],
                 "branches": [row["branch"]] if row["branch"] else []},
                consumption, [row["branch"]] if row["branch"] else None,
            )
            row_branch[key] = row["branch"]
            row["_row_key"] = key
            selected.append(row)

        predicate = CLASSES[item_class]
        selected = [i for i in selected if predicate(i, cover[i["_row_key"]])]

        codes = [i["item_code"] for i in selected if i["item_code"]]
        masters = calc.item_master_fields(db, codes)
        categories = calc.item_categories(db, codes)


        issued_by_branch = {
            name: issued_value_by_item(db, period_from, period_to,
                                       [i["item_code"] for i in selected
                                        if i["item_code"] and row_branch[i["_row_key"]] == name],
                                       [name])
            for name in {row_branch[i["_row_key"]] for i in selected}
        }

        table = []
        for i in selected:
            name, spec = _name_and_spec(i, masters)
            branch_name = row_branch[i["_row_key"]]
            table.append({
                "item_code": i["item_code"],
                "name": name,
                "specification": spec,


                "branch": STOCK_BRANCH_TO_FACTORY_CODE.get(branch_name, branch_name),
                "branch_name": branch_name,
                "category": categories.get(i["item_code"]),


                "available_qty": i["available_qty"],
                "available_value": i["available_amount"],
                "days_of_cover": cover[i["_row_key"]],
                "issued_value": issued_by_branch.get(branch_name, {}).get(
                    i["item_code"], Decimal("0")),
            })


        if item_class == "running_out":
            table.sort(key=lambda r: r["days_of_cover"])
        else:
            table.sort(key=lambda r: float(r["available_value"] or 0), reverse=True)

        return {
            "status_code": 200,
            "detail": "Inventory items fetched",


            "data": paginate(_table_search(table, list_search), page, page_size,
                             unit="stock position"),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        logger.exception("Unhandled error in app.dashboard.inventory.routes.inventory_items")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
