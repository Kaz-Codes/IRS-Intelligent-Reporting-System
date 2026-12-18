from datetime import date
from decimal import Decimal

from app.dashboard.stock_runway import days_of_stock as value_days_of_stock


from app.dashboard.inventory.calculations import (
    MOVE_FAST, MOVE_SLOW, MOVE_DEAD,
)
from app.dashboard.period import (
    AGED_REQUEST_WARNING_DAYS, AGED_REQUEST_CRITICAL_DAYS,
    
    
    STOCK_DAYS_GOOD, STOCK_DAYS_BAD_BELOW, STOCK_DAYS_BAD_ABOVE,
    FAST_SHARE_GOOD_MIN, FAST_SHARE_BAD_BELOW,
    SLOW_SHARE_GOOD_MAX, SLOW_SHARE_BAD_ABOVE,
    DEAD_SHARE_GOOD_MAX, DEAD_SHARE_BAD_ABOVE,
)


ZERO = Decimal("0")


def _num(value):
    return value if value is not None else ZERO


def pct(part, whole, digits=1):


    if not whole:
        return None
    return round((part / whole) * 100, digits)


def resolve_period(date_from, date_to, today=None):
    today = today or date.today()

    if date_from is None and date_to is None:
        return today.replace(day=1), today, "month_to_date"

    return (
        date_from or date.min,
        date_to or today,
        "custom",
    )


def imports_period_value(total, rows, undated_rows=0, undated_value=None,
                         lines=None, date_field=None, orders=None):


    return {
        "value": _num(total),
        "consignments": rows,
        "orders": orders,
        "lines": lines,
        "basis": "consignment required date" if date_field == "required_date"
                 else "consignment ETA at works",
        "undated": {
            "consignments": undated_rows,
            "value": _num(undated_value),
        },
    }


def imports_import_value(rollup, arrived, undated_rows=0, undated_value=None,
                         date_field=None, orders=None):


    value = _num(rollup["value"]) + _num(arrived["value"])
    return {
        "value": value,


        "in_process": {"count": rollup["count"], "value": _num(rollup["value"])},
        "arrived": {"count": arrived["count"], "value": _num(arrived["value"])},
        "consignments": rollup["count"] + arrived["count"],


        "orders": orders,


        "basis": "in process (all time) + arrived in the period, by "
                 + ("required date" if date_field == "required_date"
                    else "consignment ETA at works"),
        "undated": {
            "consignments": undated_rows,
            "value": _num(undated_value),
        },
    }


def imports_in_process(stage_counts):
    
    
    total = sum(stage_counts.values())
    return {


        "count": total,
        "total": total,
        "by_stage": [
            {"stage": stage, "consignments": count}
            for stage, count in stage_counts.items()
        ],
    }


def imports_shafts(in_process, arrived):
    total = in_process + arrived
    return {
        "in_process": in_process,
        "arrived": arrived,
        "total": total,
        "arrived_pct": pct(arrived, total),
    }


def procurement_period_value(total, orders, quantity):

    return {
        "value": _num(total),
        "orders": orders,
        "quantity": _num(quantity),
        "basis": "purchase_date",
    }


def procurement_category_split(category_totals, top=4):


    total = sum(category_totals.values(), ZERO)

    ordered = sorted(category_totals.items(), key=lambda kv: kv[1], reverse=True)
    leaders, rest = ordered[:top], ordered[top:]

    split = [
        {"category": name, "value": value, "share_pct": pct(value, total)}
        for name, value in leaders
    ]

    if rest:
        other = sum((value for _, value in rest), ZERO)
        split.append({
            "category": "Other",
            "value": other,
            "share_pct": pct(other, total),
            "categories": len(rest),
        })

    return {
        "total": total,
        "split": split,
        "categories_total": len(category_totals),
    }


def procurement_delay(late, comparable):
    return {
        "delay_pct": pct(late, comparable),
        "late_orders": late,
        "basis": comparable,
    }


def procurement_cycle_time(from_store, from_store_rows, from_po, from_po_rows):


    return {
        "store_to_purchase_days": from_store,
        "store_to_purchase_basis": from_store_rows,
        "po_to_purchase_days": from_po,
        "po_to_purchase_basis": from_po_rows,
    }


def logistics_shipments_handled(counts):


    return {
        "total": counts["export"],
        "coverage": {
            "export_datable": counts["export_datable"],
            "export_total": counts["export_total"],
        },
    }


def stores_stock_value(total_value, available_value, items):
    return {
        "stock_value": _num(total_value),
        "available_value": _num(available_value),
        "items": items,
    }


def stock_days(available_value, consumed_value, window_days):
    return value_days_of_stock(available_value, consumed_value, window_days)


def stores_stock_days(stock_by_branch, consumption, period_label=None):


    effective_days = consumption["effective_days"]
    by_branch_values = consumption["by_branch"]

    per_branch = []
    total_available = ZERO
    total_consumed = ZERO

    for branch, available, _lines in stock_by_branch:
        available = _num(available)
        consumed = _num(by_branch_values.get(branch))

        total_available += available
        total_consumed += consumed

        per_branch.append({
            "branch": branch,


            "available_value": available,
            "consumed_value": consumed,
            "days_of_stock": stock_days(available, consumed, effective_days),
        })

    per_branch.sort(
        
        
        key=lambda b: (b["days_of_stock"] is None, b["days_of_stock"])
    )

    return {
        "by_branch": per_branch,
        "total_days_of_stock": stock_days(total_available, total_consumed,
                                          effective_days),
        "total_available_value": total_available,


        "window_days": effective_days,
        "effective_days": effective_days,
        "effective_from": consumption["from"],
        "effective_to": consumption["to"],
        "basis": stock_days_basis(effective_days, consumption["from"],
                                  consumption["to"], period_label),
    }


def stock_days_basis(effective_days, start, end, period_label=None):


    if not effective_days:
        return ("no issuance recorded inside this period, so no runway can be "
                "stated")

    named = f" ({period_label})" if period_label else ""
    return (
        f"value issued over the {effective_days} days of this period{named} "
        f"that the issuance data covers, {start:%d %b %Y} to {end:%d %b %Y}"
    )


def stores_dead_stock(items, value, threshold_days, total_items, total_value,
                      history_days=0):


    return {
        "items": items,
        "value": _num(value),
        "threshold_days": threshold_days,
        "items_pct": pct(items, total_items),
        "value_pct": pct(_num(value), _num(total_value)),
        "history_days": history_days,
        "exceeds_history": bool(history_days) and threshold_days >= history_days,
    }


def share(part, whole, digits=1):


    if not whole:
        return None
    return round(float(part) / float(whole) * 100, digits)


DAYS_PER_YEAR = 365


TURNOVER_PRECISION = 6


def stock_turnover(days_of_stock):


    if days_of_stock is None or days_of_stock <= 0:
        return None
    return round(DAYS_PER_YEAR / float(days_of_stock), TURNOVER_PRECISION)


GOOD = "good"
NORMAL = "normal"
BAD = "bad"


def stock_days_status(days):


    if days is None:
        return None
    low, high = STOCK_DAYS_GOOD
    if low <= days <= high:
        return GOOD
    if days < STOCK_DAYS_BAD_BELOW or days > STOCK_DAYS_BAD_ABOVE:
        return BAD
    return NORMAL


def share_status_floor(share, good_min, bad_below):

    if share is None:
        return None
    if share >= good_min:
        return GOOD
    if share < bad_below:
        return BAD
    return NORMAL


def share_status_ceiling(share, good_max, bad_above):

    if share is None:
        return None
    if share <= good_max:
        return GOOD
    if share > bad_above:
        return BAD
    return NORMAL


def _days_rule():
    low, high = STOCK_DAYS_GOOD
    return (f"standard: {low} to {high} days good, "
            f"under {STOCK_DAYS_BAD_BELOW} or over {STOCK_DAYS_BAD_ABOVE} bad")


def _floor_rule(good_min, bad_below):
    return f"standard: {good_min}% or more good, under {bad_below}% bad"


def _ceiling_rule(good_max, bad_above):
    return f"standard: {good_max}% or less good, over {bad_above}% bad"


FACTORY_STANDARDS = {
    "stock_value": {
        "rule": "Never coloured. Holding more than another factory is not "
                "in itself better or worse — what matters is how long it "
                "lasts and whether it moves, which the rows below judge.",
    },
    "stock_days": {
        "good_min": STOCK_DAYS_GOOD[0],
        "good_max": STOCK_DAYS_GOOD[1],
        "bad_below": STOCK_DAYS_BAD_BELOW,
        "bad_above": STOCK_DAYS_BAD_ABOVE,
        "rule": f"{STOCK_DAYS_GOOD[0]} to {STOCK_DAYS_GOOD[1]} days of cover "
                f"is good; under {STOCK_DAYS_BAD_BELOW} days or over "
                f"{STOCK_DAYS_BAD_ABOVE} days is bad.",
    },
    "stock_turnover": {
        "good_min": STOCK_DAYS_GOOD[0],
        "good_max": STOCK_DAYS_GOOD[1],
        "bad_below": STOCK_DAYS_BAD_BELOW,
        "bad_above": STOCK_DAYS_BAD_ABOVE,
        "rule": f"Coloured by Stock Days, which this row is the reciprocal of: "
                f"{STOCK_DAYS_GOOD[0]} to {STOCK_DAYS_GOOD[1]} days of cover "
                f"is good; under {STOCK_DAYS_BAD_BELOW} days or over "
                f"{STOCK_DAYS_BAD_ABOVE} days is bad.",
    },
    "fast_value": {
        "good_min": FAST_SHARE_GOOD_MIN,
        "bad_below": FAST_SHARE_BAD_BELOW,
        "rule": f"{FAST_SHARE_GOOD_MIN}% or more of that factory's own "
                f"available value is good; under {FAST_SHARE_BAD_BELOW}% is "
                f"bad.",
    },
    "slow_value": {
        "good_max": SLOW_SHARE_GOOD_MAX,
        "bad_above": SLOW_SHARE_BAD_ABOVE,
        "rule": f"{SLOW_SHARE_GOOD_MAX}% or less of that factory's own "
                f"available value is good; over {SLOW_SHARE_BAD_ABOVE}% is "
                f"bad.",
    },
    "dead_value": {
        "good_max": DEAD_SHARE_GOOD_MAX,
        "bad_above": DEAD_SHARE_BAD_ABOVE,
        "rule": f"{DEAD_SHARE_GOOD_MAX}% or less of that factory's own "
                f"available value is good; over {DEAD_SHARE_BAD_ABOVE}% is "
                f"bad.",
    },
}


def stores_by_factory(stock_by_branch, stock_days_by_branch, factory_columns,
                      branch_to_code, movement_by_branch=None):


    for branch, _available, _items in stock_by_branch:
        if branch not in branch_to_code:
            raise UnknownFactoryBranch(branch, sorted(branch_to_code))


    available_value = {}
    for branch, available, _items in stock_by_branch:
        code = branch_to_code[branch]
        available_value[code] = available_value.get(code, ZERO) + _num(available)

    runway = {}
    for row in stock_days_by_branch:
        branch = row["branch"]
        if branch not in branch_to_code:
            raise UnknownFactoryBranch(branch, sorted(branch_to_code))
        runway[branch_to_code[branch]] = row["days_of_stock"]

    movement_by_branch = movement_by_branch or {}
    for branch in movement_by_branch:
        if branch not in branch_to_code:
            raise UnknownFactoryBranch(branch, sorted(branch_to_code))


    movement = {}
    for branch, per_class in movement_by_branch.items():
        code = branch_to_code[branch]
        target = movement.setdefault(code, {})
        for klass, value in per_class.items():
            target[klass] = target.get(klass, ZERO) + _num(value)

    def movement_row(klass):
        return {code: movement.get(code, {}).get(klass, ZERO)
                for code, _name in factory_columns}

    columns = [{"code": code, "company_name": name}
               for code, name in factory_columns]

    def row(key, label, unit, values, help_key, missing=None,
            statuses=None, details=None):


        statuses = statuses or {}
        details = details or {}
        return {
            "key": key, "label": label, "unit": unit, "help_key": help_key,
            "values": [values.get(c["code"], missing) for c in columns],
            "status": [statuses.get(c["code"]) for c in columns],
            "detail": [details.get(c["code"]) for c in columns],
        }


    def movement_judgement(values, status_of, label, rule_text):
        statuses, details = {}, {}
        for code, _name in factory_columns:
            pct_of_own = share(values.get(code, ZERO), available_value.get(code))
            if pct_of_own is None:
                continue
            statuses[code] = status_of(pct_of_own)
            details[code] = (f"{label} {pct_of_own:.1f}% of this factory's "
                             f"available value — {rule_text}")
        return statuses, details


    days_status = {code: stock_days_status(days) for code, days in runway.items()}
    days_detail = {code: f"Stock days {float(days):.1f} — {_days_rule()}"
                   for code, days in runway.items() if days is not None}
    turnover_detail = {
        code: (f"Stock turnover follows stock days ({float(days):.1f}) — "
               f"{_days_rule()}")
        for code, days in runway.items() if days is not None
    }

    fast_values = movement_row(MOVE_FAST)
    slow_values = movement_row(MOVE_SLOW)
    dead_values = movement_row(MOVE_DEAD)

    fast_status, fast_detail = movement_judgement(
        fast_values,
        lambda s: share_status_floor(s, FAST_SHARE_GOOD_MIN, FAST_SHARE_BAD_BELOW),
        "Fast-moving stock",
        _floor_rule(FAST_SHARE_GOOD_MIN, FAST_SHARE_BAD_BELOW))
    slow_status, slow_detail = movement_judgement(
        slow_values,
        lambda s: share_status_ceiling(s, SLOW_SHARE_GOOD_MAX, SLOW_SHARE_BAD_ABOVE),
        "Slow-moving stock",
        _ceiling_rule(SLOW_SHARE_GOOD_MAX, SLOW_SHARE_BAD_ABOVE))
    dead_status, dead_detail = movement_judgement(
        dead_values,
        lambda s: share_status_ceiling(s, DEAD_SHARE_GOOD_MAX, DEAD_SHARE_BAD_ABOVE),
        "Dead stock",
        _ceiling_rule(DEAD_SHARE_GOOD_MAX, DEAD_SHARE_BAD_ABOVE))

    return {
        "columns": columns,
        
        
        "standards": FACTORY_STANDARDS,


        "sections": [
            {
                "key": "position",
                "label": "Position",
                
                "window": "period",
                "rows": [


                    row("stock_value", "Available Value", "currency",
                        available_value, "byFactoryStockValue", missing=ZERO),
                    row("stock_days", "Stock Days", "days",
                        runway, "byFactoryStockDays",
                        statuses=days_status, details=days_detail),
                    row("stock_turnover", "Stock Turnover", "turnover",
                        {c: stock_turnover(d) for c, d in runway.items()},
                        "byFactoryTurnover",
                        statuses=days_status, details=turnover_detail),
                ],
            },
            {
                "key": "movement",
                "label": "Movement",


                "window": "fixed",
                "rows": [


                    row("fast_value", "Fast-moving", "currency",
                        fast_values, "byFactoryFast",
                        statuses=fast_status, details=fast_detail),
                    row("slow_value", "Slow-moving", "currency",
                        slow_values, "byFactorySlow",
                        statuses=slow_status, details=slow_detail),
                    row("dead_value", "Dead Stock", "currency",
                        dead_values, "byFactoryDead",
                        statuses=dead_status, details=dead_detail),
                ],
            },
        ],
    }


class UnknownFactoryBranch(ValueError):


    def __init__(self, branch, known):
        self.branch = branch
        self.known = known
        super().__init__(
            f"stores.by_factory has no column for branch {branch!r}. "
            f"Known branches: {known}. A branch is never dropped silently — "
            f"add it to PURCHASES_BRANCH_TO_STOCK_BRANCH and FACTORY_COLUMNS "
            f"(app/dashboard/inventory/helpers.py) so its stock is counted."
        )
