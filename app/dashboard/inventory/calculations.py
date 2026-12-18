from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select

from app.loading.schemas.stores_schemas import Stock
from app.masters.models import Item

from app.dashboard.references import paginate, search_filter

from app.dashboard.stock_runway import (
    days_of_stock as value_days_of_stock, turnover as value_turnover,
    BASIS as RUNWAY_BASIS,
)
from app.dashboard.inventory.helpers import PURCHASES_BRANCH_TO_STOCK_BRANCH


OUT_OF_STOCK = "Out of Stock"
BELOW_REORDER = "Below Reorder"
OK = "OK"
STOCK_STATUSES = [OUT_OF_STOCK, BELOW_REORDER, OK]

REORDER_NEEDED = "Reorder Needed"
ADEQUATE = "Adequate"
REORDER_STATUSES = [REORDER_NEEDED, ADEQUATE]

RISK_STATUSES = (OUT_OF_STOCK, BELOW_REORDER)


def _num(value):
    return value if value is not None else Decimal("0")


def derive_stock_status(available_qty, reorder_level):
    available = _num(available_qty)
    if available <= 0:
        return OUT_OF_STOCK
    if reorder_level is not None and available < reorder_level:
        return BELOW_REORDER
    return OK


def derive_reorder_status(available_qty, reorder_level):
    available = _num(available_qty)
    if reorder_level is not None and available < reorder_level:
        return REORDER_NEEDED
    return ADEQUATE


def days_of_stock(available_qty, avg_daily_issue):


    if (avg_daily_issue and avg_daily_issue > 0
            and available_qty is not None and available_qty > 0):
        return round(float(available_qty / avg_daily_issue), 1)
    return None


def item_key(row):


    return row["item_code"] or f'~{row["item"]}|{row["branch"]}'


def _money(amount):
    value = float(amount or 0)
    if abs(value) >= 1_000_000_000:
        return f"Rs {value / 1_000_000_000:.2f}B"
    if abs(value) >= 1_000_000:
        return f"Rs {value / 1_000_000:.1f}M"
    if abs(value) >= 1_000:
        return f"Rs {value / 1_000:.0f}K"
    return f"Rs {value:,.0f}"


def item_references(items, badge_key="available_amount", page=None, page_size=None, search=None):


    rows = []

    for item in items:
        branches = item.get("branches") or []
        rows.append({
            "id": item["item_code"] or item["item"],
            "reference": item["item_code"] or "(no code)",
            "detail": item["item"],
            "meta": " · ".join(p for p in (
                item.get("item_category"),
                f"{len(branches)} store{'' if len(branches) == 1 else 's'}"
                if branches else None,
            ) if p) or None,
            "badge": _money(item.get(badge_key)),
            "sort": float(_num(item.get(badge_key))),
        })

    rows.sort(key=lambda r: r["sort"], reverse=True)
    for row in rows:
        row.pop("sort")

    return paginate(search_filter(rows, search), page, page_size)


def items_where(items, predicate):
    return [i for i in items if predicate(i)]


def movement_references(items):


    return {
        movement: item_references(
            items_where(items, lambda i, m=movement: movement_class(i) == m)
        )
        for movement in MOVEMENT_CLASSES
    }


def kpis(rows):


    out_of_stock = sum(1 for r in rows if r["stock_status"] == OUT_OF_STOCK)
    below_reorder = sum(1 for r in rows if r["stock_status"] == BELOW_REORDER)


    items_shown = sum(1 for r in rows if _num(r["available_qty"]) > 0)

    total_stock_value = sum((_num(r["stock_qty_amount"]) for r in rows), Decimal("0"))
    available_value = sum((_num(r["available_amount"]) for r in rows), Decimal("0"))

    return {
        "items_total": len(rows),
        "items_shown": items_shown,
        "out_of_stock": out_of_stock,
        "below_reorder": below_reorder,
        "total_stock_value": total_stock_value,
        "available_value": available_value,
    }


MOVE_FAST = "Fast moving"
MOVE_SLOW = "Slow moving"
MOVE_DEAD = "Dead"
MOVEMENT_CLASSES = [MOVE_FAST, MOVE_SLOW, MOVE_DEAD]


def derive_movement(issued_3m, issued_12m, available_qty=None, recently_purchased=False):
    if issued_3m and issued_3m > 0:
        return MOVE_FAST
    if issued_12m and issued_12m > 0:
        return MOVE_SLOW


    if available_qty is not None and available_qty <= 0:
        return None


    if recently_purchased:
        return None

    return MOVE_DEAD


def holds_available(row):

    return _num(row.get("available_qty")) > 0


def movement_class(row):


    if not holds_available(row):
        return None
    return row["movement"]


def movement_split(rows):


    stats = {c: {"items": 0, "value": Decimal("0")} for c in MOVEMENT_CLASSES}

    for row in rows:


        klass = movement_class(row)
        if klass is None:
            continue
        entry = stats[klass]
        entry["items"] += 1


        entry["value"] += _num(row["available_amount"])


    total_value = sum((_num(r["available_amount"]) for r in rows), Decimal("0"))
    total_items = sum(1 for r in rows if holds_available(r))

    return [
        {
            "movement": name,
            "items": stats[name]["items"],
            "count": stats[name]["items"],
            "value": stats[name]["value"],
            "items_pct": round(stats[name]["items"] / total_items * 100, 1) if total_items else None,
            "value_pct": round(float(stats[name]["value"] / total_value * 100), 1) if total_value else None,
        }
        for name in MOVEMENT_CLASSES
    ]


def movement_kpis(rows, window_12m, window_3m):

    issued_12m = sum((_num(r["issued_value_12m"]) for r in rows), Decimal("0"))
    issued_3m = sum((_num(r["issued_value_3m"]) for r in rows), Decimal("0"))

    dead = [r for r in rows if movement_class(r) == MOVE_DEAD]
    dead_value = sum((_num(r["available_amount"]) for r in dead), Decimal("0"))


    total_value = sum((_num(r["available_amount"]) for r in rows), Decimal("0"))

    return {
        "issued_value_12m": issued_12m,
        "issued_value_3m": issued_3m,
        "dead_items": len(dead),
        "dead_value": dead_value,
        "dead_value_pct": round(float(dead_value / total_value * 100), 1) if total_value else None,
        
        
        "window_12m": window_12m,
        "window_3m": window_3m,
    }


def movement_by_branch(rows):


    totals = {}

    for row in rows:
        movement = movement_class(row)
        branch = row["branch"]
        if not branch:
            continue
        
        
        if movement is None:
            continue
        entry = totals.setdefault(
            branch, {c: 0 for c in MOVEMENT_CLASSES} | {"dead_value": Decimal("0")}
        )
        entry[movement] += 1
        if movement == MOVE_DEAD:
            entry["dead_value"] += _num(row["available_amount"])

    result = []
    for branch, entry in totals.items():
        lines = sum(entry[c] for c in MOVEMENT_CLASSES)
        result.append({
            "branch": branch,
            "label": branch,
            "fast": entry[MOVE_FAST],
            "slow": entry[MOVE_SLOW],
            "dead": entry[MOVE_DEAD],
            
            
            "count": entry[MOVE_DEAD],
            "value": entry["dead_value"],
            "dead_value": entry["dead_value"],
            "dead_pct": round(entry[MOVE_DEAD] / lines * 100, 1) if lines else None,
        })

    result.sort(key=lambda r: r["value"], reverse=True)
    return result


stock_days_from_value = value_days_of_stock


def stock_days(rows, window_days):


    by_branch = {}

    for row in rows:
        branch = row["branch"] or "(no branch)"
        entry = by_branch.setdefault(branch, {"available": Decimal("0"),
                                              "issued": Decimal("0")})
        entry["available"] += _num(row["available_amount"])
        entry["issued"] += _num(row["issued_value_12m"])

    def _row(branch, entry):
        days = stock_days_from_value(entry["available"], entry["issued"], window_days)
        return {
            "branch": branch,
            
            
            "available_value": entry["available"],
            "issued_value": entry["issued"],
            "days_of_stock": days,
            "turnover": value_turnover(days),
        }

    branches = [_row(branch, entry) for branch, entry in by_branch.items()]


    branches.sort(key=lambda b: (b["days_of_stock"] is None, b["days_of_stock"]))

    total_available = sum((b["available_value"] for b in branches), Decimal("0"))
    total_issued = sum((b["issued_value"] for b in branches), Decimal("0"))

    total_days = stock_days_from_value(total_available, total_issued, window_days)

    return {
        "total_days_of_stock": total_days,
        
        "total_turnover": value_turnover(total_days),
        "total_available_value": total_available,
        "by_branch": branches,
        "window_days": window_days,
        "basis": RUNWAY_BASIS,
    }

def stock_health_split(rows):
    counts = {}
    values = {}
    for row in rows:
        status = row["stock_status"]
        counts[status] = counts.get(status, 0) + 1
        values[status] = values.get(status, Decimal("0")) + _num(row["available_amount"])

    return [
        {"label": status, "count": counts[status], "value": values[status]}
        for status in [OK, BELOW_REORDER, OUT_OF_STOCK]
        if counts.get(status)
    ]


def movement_value_by_branch(rows, purchase_map, from_12m, branch_issuance):


    totals = {}
    for row in rows:
        branch = row["branch"]
        if not branch:
            continue
        issued = branch_issuance.get((row["item_code"], branch)) or {}
        last_purchase = (purchase_map or {}).get((row["item_code"], branch))
        movement = derive_movement(
            issued.get("v3"), issued.get("v12"), row["available_qty"],
            recently_purchased=bool(last_purchase and from_12m
                                    and last_purchase >= from_12m),
        )


        if movement is None or _num(row["available_qty"]) <= 0:
            continue
        entry = totals.setdefault(branch, {c: Decimal("0") for c in MOVEMENT_CLASSES})
        entry[movement] += _num(row["available_amount"])
    return totals


def narrow_stock_rows(db):


    rows = db.execute(
        select(
            Stock.item_code,
            Stock.item_name,
            Stock.branch,
            Stock.available_qty,
            Stock.available_amount,
            Item.category,
        ).outerjoin(Item, Item.item_code == Stock.item_code)
    ).all()

    return [
        {
            "item_code": item_code,
            "item": item_name,
            "branch": branch,
            "item_category": category,
            "available_qty": available_qty,
            "available_amount": available_amount,
            
            
            "issued_value_12m": Decimal("0"),
            "issued_value_3m": Decimal("0"),
            
            "reorder_level": None,
        }
        for (item_code, item_name, branch, available_qty,
             available_amount, category) in rows
    ]


def days_of_cover(item, consumption, branches=None):


    available = _num(item.get("available_qty"))
    if available <= 0:
        return None


    scope = set(branches) if branches else None
    daily = Decimal("0")
    for branch in (item.get("branches") or []):
        if scope is not None and branch not in scope:
            continue
        rate = consumption.get((item.get("item_code"), branch))
        if rate:
            daily += Decimal(str(rate))

    if daily <= 0:
        return None


    cover = (Decimal(str(available)) / daily).quantize(SIX_PLACES, ROUND_HALF_UP)
    return float(cover.quantize(ONE_PLACE, ROUND_HALF_UP))


SIX_PLACES = Decimal("0.000001")
ONE_PLACE = Decimal("0.1")


UNCATEGORISED = "Uncategorised"

def item_categories(db, item_codes):


    if not item_codes:
        return {}
    rows = db.execute(
        select(Item.item_code, Item.category)
        .where(Item.item_code.in_(list(item_codes)))
    ).all()
    return {code: category for code, category in rows}


def item_master_fields(db, item_codes):


    if not item_codes:
        return {}

    rows = db.execute(
        select(Item.item_code, Item.name, Item.default_specification)
        .where(Item.item_code.in_(list(item_codes)))
    ).all()

    return {code: (name, spec) for code, name, spec in rows}
