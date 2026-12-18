from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select, or_, func, case, desc
from sqlalchemy.orm import joinedload

from app.loading.schemas.stores_schemas import (
    Stock, Issuance, StoreRequisition, PurchasesData,
)
from app.masters.models import Item, Branch
from app.imports.models import (
    Consignment, ConsignmentBatchGroup, ConsignmentItem, ConsignmentOrderItem,
)
from app.dashboard.period import coverage, DEAD_STOCK_WINDOW_DAYS
from app.dashboard.references import clamp, paginate, sql_search_clause


CONSUMPTION_WINDOW_DAYS = 90


DEMAND_WINDOW_DAYS = 180
DEFAULT_LEAD_TIME_DAYS = 30
SAFETY_FACTOR = Decimal("0.2")


_UNSET = object()


def latest_issuance_date(db):


    return db.execute(select(func.max(Issuance.from_date))).scalar()


def fetch_stock(db):
    query = select(Stock).options(joinedload(Stock.item))
    return db.execute(query).scalars().all()


def option_lists(db):
    branches = sorted(v for (v,) in db.execute(select(Stock.branch).distinct()).all() if v)
    items = sorted(v for (v,) in db.execute(select(Stock.item_name).distinct()).all() if v)
    item_categories = sorted(
        v for (v,) in db.execute(
            select(Item.category)
            .join(Stock, Stock.item_code == Item.item_code)
            .distinct()
        ).all() if v
    )
    return {
        "branches": branches,
        "items": items,
        "item_categories": item_categories,
    }


def fetch_filtered_stock(db, branch, item, item_category, search):
    query = select(Stock).options(joinedload(Stock.item))

    if branch:
        query = query.where(Stock.branch.in_(branch))

    if item:
        query = query.where(Stock.item_name.in_(item))

    if item_category:
        query = query.where(Stock.item.has(Item.category.in_(item_category)))

    if search:
        pattern = "%" + search.strip() + "%"
        query = query.where(
            or_(
                Stock.item_name.ilike(pattern),
                Stock.item_code.ilike(pattern),
                Stock.branch.ilike(pattern),
            )
        )

    return db.execute(query).scalars().all()


UNCATEGORISED = "Uncategorised"


def _category_totals(db, model, amount_column, date_column, item_category,
                     date_from, date_to):
    label = func.coalesce(Item.category, UNCATEGORISED)

    query = (
        select(label, func.coalesce(func.sum(amount_column), 0))
        .select_from(model)
        .outerjoin(Item, Item.item_code == model.item_code)
        .group_by(label)
    )

    if item_category:
        query = query.where(Item.category.in_(item_category))

    if date_from is not None and date_to is not None:
        query = query.where(date_column.between(date_from, date_to))

    return dict(db.execute(query).all())


def _comparable_window(db):


    p_min, p_max = db.execute(
        select(func.min(PurchasesData.purchase), func.max(PurchasesData.purchase))
    ).one()
    i_min, i_max = db.execute(
        select(func.min(Issuance.from_date), func.max(Issuance.from_date))
    ).one()

    if None in (p_min, p_max, i_min, i_max):
        return None, None

    start, end = max(p_min, i_min), min(p_max, i_max)
    if start > end:
        
        
        return None, None

    return start, end


def purchase_vs_issuance_by_category(db, item_category=None, limit=10):


    date_from, date_to = _comparable_window(db)

    purchased = _category_totals(
        db, PurchasesData, PurchasesData.amount, PurchasesData.purchase,
        item_category, date_from, date_to,
    )
    issued = _category_totals(
        db, Issuance, Issuance.total_price, Issuance.from_date,
        item_category, date_from, date_to,
    )

    rows = []
    for category in set(purchased) | set(issued):
        rows.append({
            "category": category,
            "purchased": purchased.get(category, Decimal("0")),
            "issued": issued.get(category, Decimal("0")),
        })


    rows.sort(key=lambda r: max(r["purchased"], r["issued"]), reverse=True)

    for row in rows:
        row["net"] = row["purchased"] - row["issued"]

    return {
        "categories_total": len(rows),
        "rows": rows[:limit],


        "period": {"from": date_from, "to": date_to},


        "branch_filtered": False,
    }


MONTHS_12_DAYS = DEAD_STOCK_WINDOW_DAYS
MONTHS_3_DAYS = 92


def issuance_window_bounds(latest):


    if latest is None:
        return {"latest": None, "from_12m": None, "from_3m": None,
                "days_12m": MONTHS_12_DAYS, "days_3m": MONTHS_3_DAYS}
    return {
        "latest": latest,
        "from_12m": latest - timedelta(days=MONTHS_12_DAYS),
        "from_3m": latest - timedelta(days=MONTHS_3_DAYS),
        "days_12m": MONTHS_12_DAYS,
        "days_3m": MONTHS_3_DAYS,
    }


def issuance_windows(db, latest=_UNSET):

    if latest is _UNSET:
        latest = db.execute(select(func.max(Issuance.from_date))).scalar()

    windows = issuance_window_bounds(latest)
    if latest is None:
        return {}, windows

    from_12m = windows["from_12m"]
    from_3m = windows["from_3m"]

    rows = db.execute(
        select(
            Issuance.item_code,
            Issuance.branch,
            func.coalesce(
                func.sum(func.coalesce(Issuance.total_price, 0)), 0
            ).label("v12"),
            func.coalesce(
                func.sum(
                    case((Issuance.from_date >= from_3m,
                          func.coalesce(Issuance.total_price, 0)), else_=0)
                ), 0
            ).label("v3"),
        )
        .where(Issuance.item_code.isnot(None))
        .where(Issuance.from_date.between(from_12m, latest))
        .group_by(Issuance.item_code, Issuance.branch)
    ).all()

    by_key = {
        (item_code, branch): {"v12": v12 or Decimal("0"), "v3": v3 or Decimal("0")}
        for item_code, branch, v12, v3 in rows
    }

    return by_key, windows


def issuance_totals_by_item(db, branch=None, latest=_UNSET):


    if latest is _UNSET:
        latest = db.execute(select(func.max(Issuance.from_date))).scalar()
    if latest is None:
        return {}

    from_12m = latest - timedelta(days=MONTHS_12_DAYS)
    from_3m = latest - timedelta(days=MONTHS_3_DAYS)

    query = (
        select(
            Issuance.item_code,
            func.coalesce(
                func.sum(func.coalesce(Issuance.total_price, 0)), 0
            ).label("v12"),
            func.coalesce(
                func.sum(
                    case((Issuance.from_date >= from_3m,
                          func.coalesce(Issuance.total_price, 0)), else_=0)
                ), 0
            ).label("v3"),
        )
        .where(Issuance.item_code.isnot(None))
        .where(Issuance.from_date.between(from_12m, latest))
    )

    if branch:
        query = query.where(Issuance.branch.in_(branch))

    rows = db.execute(query.group_by(Issuance.item_code)).all()

    return {
        item_code: {"v12": v12 or Decimal("0"), "v3": v3 or Decimal("0")}
        for item_code, v12, v3 in rows
    }


PURCHASES_BRANCH_TO_STOCK_BRANCH = {
    "DCL": "DemoCast (Pvt) Ltd.",
    "BF": "Blueforge Engineering (Pvt) Ltd.",
    "NEN": "Northstar Engineering (Pvt) Ltd.",
    "NB2": "Northstar Brothers (Pvt.) Ltd. (Unit-II)",


    "BF-II": "Blueforge Engineering (Pvt) Ltd. (Unit-II)",
}


FACTORY_DISPLAY_CODE = {"NB2": "NBL2", "BF-II": "BF2"}


FACTORY_COLUMNS = [
    (FACTORY_DISPLAY_CODE.get(code, code), PURCHASES_BRANCH_TO_STOCK_BRANCH[code])
    for code in ("DCL", "NB2", "BF", "BF-II", "NEN")
]


SEGMENTS = [
    ("foundries", "Foundries", ("DCL", "NBL2")),
    ("machine_shops", "Machine Shops", ("BF", "NEN", "BF2")),
]


STOCK_BRANCH_TO_FACTORY_CODE = {name: code for code, name in FACTORY_COLUMNS}


def latest_purchase_map(db):


    rows = db.execute(
        select(
            PurchasesData.item_code, PurchasesData.branch,
            func.max(PurchasesData.purchase),
        )
        .where(PurchasesData.item_code.isnot(None))
        .where(PurchasesData.branch.in_(PURCHASES_BRANCH_TO_STOCK_BRANCH))
        .group_by(PurchasesData.item_code, PurchasesData.branch)
    ).all()

    result = {}
    for item_code, code, purchased in rows:
        if not purchased:
            continue
        key = (item_code, PURCHASES_BRANCH_TO_STOCK_BRANCH[code])
        if key not in result or purchased > result[key]:
            result[key] = purchased

    return result


def consumption_map(db, latest=_UNSET):
    if latest is _UNSET:
        latest = db.execute(select(func.max(Issuance.from_date))).scalar()
    if latest is None:
        return {}

    start = latest - timedelta(days=CONSUMPTION_WINDOW_DAYS)

    rows = db.execute(
        select(
            Issuance.item_code,
            Issuance.branch,
            func.sum(Issuance.quantity),
        )
        .where(Issuance.from_date >= start)
        .where(Issuance.from_date <= latest)
        .where(Issuance.quantity.isnot(None))
        .group_by(Issuance.item_code, Issuance.branch)
    ).all()

    window = Decimal(CONSUMPTION_WINDOW_DAYS)
    result = {}
    for item_code, branch, total in rows:
        if total is None:
            continue
        result[(item_code, branch)] = Decimal(str(total)) / window

    return result


def _reorder_level_map_legacy(db):


    latest = db.execute(select(func.max(StoreRequisition.prepare_date))).scalar()
    if latest is None:
        return {}

    window_start = latest - timedelta(days=DEMAND_WINDOW_DAYS)

    rows = db.execute(
        select(
            StoreRequisition.item_code,
            StoreRequisition.branch,
            StoreRequisition.prepare_date,
            StoreRequisition.stock_in_date,
            StoreRequisition.req_quantity,
        )
    ).all()

    demand = {}
    lead_sum = {}
    lead_count = {}

    for item_code, branch, prepare_date, stock_in_date, req_quantity in rows:
        key = (item_code, branch)

        
        if prepare_date and window_start <= prepare_date <= latest and req_quantity:
            demand[key] = demand.get(key, Decimal("0")) + req_quantity

        
        if prepare_date and stock_in_date and stock_in_date >= prepare_date:
            lead_sum[key] = lead_sum.get(key, 0) + (stock_in_date - prepare_date).days
            lead_count[key] = lead_count.get(key, 0) + 1

    window = Decimal(DEMAND_WINDOW_DAYS)
    default_lead = Decimal(DEFAULT_LEAD_TIME_DAYS)
    buffer_multiplier = Decimal("1") + SAFETY_FACTOR

    result = {}
    for key, total in demand.items():
        if total <= 0:
            continue
        avg_daily = total / window
        lead = (Decimal(lead_sum[key]) / Decimal(lead_count[key])) if lead_count.get(key) else default_lead
        result[key] = (avg_daily * lead * buffer_multiplier).quantize(Decimal("0.001"))

    return result


def reorder_level_map(db):


    latest = db.execute(select(func.max(StoreRequisition.prepare_date))).scalar()
    if latest is None:
        return {}

    window_start = latest - timedelta(days=DEMAND_WINDOW_DAYS)


    demand_rows = db.execute(
        select(
            StoreRequisition.item_code,
            StoreRequisition.branch,
            func.sum(StoreRequisition.req_quantity),
        )
        .where(StoreRequisition.prepare_date.between(window_start, latest))
        .where(StoreRequisition.req_quantity.isnot(None))
        .where(StoreRequisition.req_quantity != 0)
        .group_by(StoreRequisition.item_code, StoreRequisition.branch)
    ).all()


    lead_rows = db.execute(
        select(
            StoreRequisition.item_code,
            StoreRequisition.branch,
            func.avg(StoreRequisition.stock_in_date - StoreRequisition.prepare_date),
            func.count(StoreRequisition.id),
        )
        .where(StoreRequisition.prepare_date.isnot(None))
        .where(StoreRequisition.stock_in_date.isnot(None))
        .where(StoreRequisition.stock_in_date >= StoreRequisition.prepare_date)
        .group_by(StoreRequisition.item_code, StoreRequisition.branch)
    ).all()

    demand = {(item_code, branch): total for item_code, branch, total in demand_rows if total}
    lead = {(item_code, branch): avg_days for item_code, branch, avg_days, count in lead_rows if count}

    window = Decimal(DEMAND_WINDOW_DAYS)
    default_lead = Decimal(DEFAULT_LEAD_TIME_DAYS)
    buffer_multiplier = Decimal("1") + SAFETY_FACTOR

    result = {}
    for key, total in demand.items():
        if total <= 0:
            continue
        avg_daily = Decimal(str(total)) / window
        lead_days = Decimal(str(lead[key])) if key in lead else default_lead
        result[key] = (avg_daily * lead_days * buffer_multiplier).quantize(Decimal("0.001"))

    return result


def issuance_in_period(db, date_from, date_to, branch=None, category=None):

    conditions = [Issuance.from_date.between(date_from, date_to)]
    if branch:
        conditions.append(Issuance.branch.in_(branch))

    value, items, lines, quantity = db.execute(
        select(
            func.coalesce(func.sum(Issuance.total_price), 0),
            func.count(func.distinct(Issuance.item_code)),
            func.count(Issuance.id),
            func.coalesce(func.sum(Issuance.quantity), 0),
        ).where(*conditions)
    ).one()

    return {"value": value, "items": items, "lines": lines, "quantity": quantity}


def issuance_item_references(db, date_from, date_to, branch=None,
                             page=None, page_size=None, search=None):


    conditions = [Issuance.from_date.between(date_from, date_to),
                  Issuance.item_code.isnot(None)]
    if branch:
        conditions.append(Issuance.branch.in_(branch))

    clause = sql_search_clause(search, Issuance.item_code, Issuance.item_name)
    if clause is not None:
        conditions.append(clause)

    total = db.execute(
        select(func.count(func.distinct(Issuance.item_code))).where(*conditions)
    ).scalar()

    page, size = clamp(page, page_size)
    rows = db.execute(
        select(
            Issuance.item_code,
            func.min(Issuance.item_name),
            func.coalesce(func.sum(Issuance.quantity), 0),
            func.count(Issuance.id),
            func.coalesce(func.sum(Issuance.total_price), 0).label("value"),
        )
        .where(*conditions)
        .group_by(Issuance.item_code)
        .order_by(desc("value"), Issuance.item_code)
        .offset((page - 1) * size).limit(size)
    ).all()

    def money(amount):
        v = float(amount or 0)
        if abs(v) >= 1_000_000_000:
            return f"Rs {v / 1_000_000_000:.2f}B"
        if abs(v) >= 1_000_000:
            return f"Rs {v / 1_000_000:.1f}M"
        if abs(v) >= 1_000:
            return f"Rs {v / 1_000:.0f}K"
        return f"Rs {v:,.0f}"

    def qty(value):
        number = float(value or 0)
        return f"{number:,.0f}" if number.is_integer() else f"{number:,.3f}".rstrip("0").rstrip(".")

    items = [
        {
            "id": code,
            "reference": code,
            "detail": name,
            "meta": f"{qty(quantity)} issued over {lines} line{'' if lines == 1 else 's'}",
            "badge": money(value),
        }
        for code, name, quantity, lines, value in rows
    ]

    return paginate(items, page, size, total=total or 0)


def issuance_coverage(db, date_from, date_to):
    earliest, latest, total = db.execute(
        select(func.min(Issuance.from_date), func.max(Issuance.from_date),
               func.count(Issuance.id))
    ).one()
    in_period = db.execute(
        select(func.count(Issuance.id))
        .where(Issuance.from_date.between(date_from, date_to))
    ).scalar_one()

    return coverage(earliest, latest, in_period, total, "issuance date")


def issued_value_by_item(db, date_from, date_to, item_codes, branch=None):

    if not item_codes:
        return {}

    conditions = [Issuance.from_date.between(date_from, date_to),
                  Issuance.item_code.in_(list(item_codes))]
    if branch:
        conditions.append(Issuance.branch.in_(branch))

    rows = db.execute(
        select(Issuance.item_code,
               func.coalesce(func.sum(Issuance.total_price), 0))
        .where(*conditions)
        .group_by(Issuance.item_code)
    ).all()

    return dict(rows)


STOCK_BRANCH_TO_PURCHASES_CODES = {}
for _code, _name in PURCHASES_BRANCH_TO_STOCK_BRANCH.items():
    STOCK_BRANCH_TO_PURCHASES_CODES.setdefault(_name, []).append(_code)

MAPPED_PURCHASE_CODES = sorted(PURCHASES_BRANCH_TO_STOCK_BRANCH)


def _purchase_codes_for(branch):


    if not branch:
        return list(MAPPED_PURCHASE_CODES)
    codes = []
    for name in branch:
        codes += STOCK_BRANCH_TO_PURCHASES_CODES.get(name, [])
    return codes


def purchases_by_day(db, date_from, date_to, branch=None):

    codes = _purchase_codes_for(branch)
    if not codes:
        return []
    return db.execute(
        select(PurchasesData.purchase,
               func.coalesce(func.sum(PurchasesData.amount), 0))
        .where(PurchasesData.purchase.between(date_from, date_to))
        .where(PurchasesData.branch.in_(codes))
        .group_by(PurchasesData.purchase)
    ).all()


def issuance_by_day(db, date_from, date_to, branch=None):


    conditions = [Issuance.from_date.between(date_from, date_to)]
    if branch:
        conditions.append(Issuance.branch.in_(branch))
    return db.execute(
        select(Issuance.from_date, func.coalesce(func.sum(Issuance.total_price), 0))
        .where(*conditions)
        .group_by(Issuance.from_date)
    ).all()


def trend_coverage(db, branch=None):


    codes = _purchase_codes_for(branch)
    if codes:
        p_min, p_max = db.execute(
            select(func.min(PurchasesData.purchase), func.max(PurchasesData.purchase))
            .where(PurchasesData.branch.in_(codes))
        ).one()
    else:
        p_min = p_max = None

    conditions = [Issuance.branch.in_(branch)] if branch else []
    i_min, i_max = db.execute(
        select(func.min(Issuance.from_date), func.max(Issuance.from_date))
        .where(*conditions)
    ).one()

    return (p_min, p_max), (i_min, i_max)


def category_stock_rows(db, date_from, date_to, branch=None):


    issued_conditions = [Issuance.from_date.between(date_from, date_to)]
    if branch:
        issued_conditions.append(Issuance.branch.in_(branch))

    issued = dict(db.execute(
        select(Issuance.item_code, func.coalesce(func.sum(Issuance.total_price), 0))
        .where(*issued_conditions)
        .group_by(Issuance.item_code)
    ).all())

    conditions = [Stock.branch.in_(branch)] if branch else []


    rows = db.execute(
        select(Stock.item_code, Item.category, Item.default_unit_of_measurement,
               Stock.available_qty, Stock.available_amount)
        .select_from(Stock)
        .join(Item, Item.item_code == Stock.item_code, isouter=True)
        .where(*conditions)
    ).all()


    seen = set()
    out = []
    for item_code, category, unit, available_qty, available in rows:
        issued_value = 0
        if item_code and item_code not in seen:
            seen.add(item_code)
            issued_value = issued.get(item_code, 0)
        out.append({
            "category": category,
            "quantity": available_qty,
            "unit": unit,


            "amount": available,
            "available": available,
            "issued_in_period": issued_value,
        })
    return out


IMPORTS_WORKS_TO_STOCK_BRANCH = {
    "DCL":    "DemoCast (Pvt) Ltd.",
    "BF":     "Blueforge Engineering (Pvt) Ltd.",
    "NEN":    "Northstar Engineering (Pvt) Ltd.",
    "NBL-II": "Northstar Brothers (Pvt.) Ltd. (Unit-II)",
}


def _in_process_import_lines(branch=None):


    from app.dashboard.imports.calculations import IN_PROCESS_STATUSES

    works = case(
        *[(Branch.name == code, name)
          for code, name in IMPORTS_WORKS_TO_STOCK_BRANCH.items()],
        else_=None,
    ).label("branch")

    query = (
        select(
            ConsignmentOrderItem.item_code.label("item_code"),
            works,
            ConsignmentOrderItem.item_name.label("item_name"),
            ConsignmentBatchGroup.instrument_number.label("instrument_number"),
            ConsignmentBatchGroup.payment_instrument.label("payment_instrument"),
            Consignment.current_status.label("current_status"),
            ConsignmentItem.eta_works.label("eta_works"),
            Consignment.eta_works.label("header_eta_works"),
        )
        .select_from(ConsignmentItem)
        .join(Consignment, Consignment.id == ConsignmentItem.consignment_id)
        .join(ConsignmentBatchGroup,
              ConsignmentBatchGroup.id == Consignment.batch_group_id)
        .join(ConsignmentOrderItem,
              ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
        .join(Branch, Branch.id == ConsignmentBatchGroup.works_branch_id)
        .where(ConsignmentItem.is_deleted.is_(False))
        .where(Consignment.is_deleted.is_(False))
        .where(Consignment.current_status.in_(list(IN_PROCESS_STATUSES)))
        .where(Branch.name.in_(list(IMPORTS_WORKS_TO_STOCK_BRANCH)))
        .where(ConsignmentOrderItem.item_code.isnot(None))
    )
    if branch:
        query = query.where(works.in_(list(branch)))
    return query


def being_imported_pairs(db, branch=None):


    rows = db.execute(_in_process_import_lines(branch)).all()
    return {(r.item_code, r.branch) for r in rows if r.item_code and r.branch}


def being_imported_rows(db, branch=None):

    rows = db.execute(_in_process_import_lines(branch)).all()
    best = {}
    for r in rows:
        key = (r.item_code, r.branch)
        if not r.item_code or not r.branch:
            continue
        
        
        eta = r.eta_works or r.header_eta_works
        current = best.get(key)
        if current is None or (eta is not None and
                               (current["eta_works"] is None or eta < current["eta_works"])):
            best[key] = {
                "item_code": r.item_code,
                "item_name": r.item_name,
                "branch": r.branch,
                "instrument_number": r.instrument_number,
                "payment_instrument": r.payment_instrument,
                "current_status": r.current_status,
                "eta_works": eta,
            }
    return list(best.values())
