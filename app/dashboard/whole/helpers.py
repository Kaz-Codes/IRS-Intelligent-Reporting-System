from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select, func, and_, or_, case

from app.imports.models import (
    Consignment, ConsignmentBatchGroup, ConsignmentItem, ConsignmentOrderItem,
)
from app.imports.demand_dates import EARLIEST_REQUIRED_DATE
from app.imports.helpers import STAGE_GROUPS
from app.logistics.models import LogisticsConsignment, LogisticsPackage
from app.trucking.models import TruckingConsignment
from app.loading.schemas.stores_schemas import (
    Stock, Issuance, PurchasesData,
)
from app.masters.models import Item
from app.enums import Status, PackingStatus, UNDISPATCHED_STATUSES

from app.dashboard.imports.helpers import LINE_EFFECTIVE_UNIT_PRICE
from app.dashboard.imports.helpers import PERIOD_ETA
from app.dashboard.shafts import shaft_consignment_ids as _shaft_consignment_ids
from app.dashboard.period import (
    coverage, PURCHASES_DATE_DEFAULT as SHARED_PURCHASES_DATE_DEFAULT,
)
from app.dashboard.inventory.helpers import PURCHASES_BRANCH_TO_STOCK_BRANCH


from app.dashboard.purchases.helpers import population_clause
from app.dashboard.inventory import helpers as inventory_helpers
from app.dashboard.inventory import serializers as inventory_serializers
from app.dashboard.inventory import calculations as inventory_calculations


TERMINAL_STATUSES = [Status.ARRIVED_AT_WORKS.value, Status.ORDER_CANCELLED.value]

def _live_consignments():
    return Consignment.is_deleted.is_(False)


IMPORTS_DATE_FIELDS = {
    "eta_works": Consignment.eta_works,


    "required_date": EARLIEST_REQUIRED_DATE,
}
IMPORTS_DATE_DEFAULT = "eta_works"


PURCHASES_DATE_FIELDS = {
    "po_date": PurchasesData.po_date,
    "purchase": PurchasesData.purchase,
}

PURCHASES_DATE_DEFAULT = SHARED_PURCHASES_DATE_DEFAULT


def purchases_date_column(field):
    return PURCHASES_DATE_FIELDS.get(field or PURCHASES_DATE_DEFAULT,
                                     PURCHASES_DATE_FIELDS[PURCHASES_DATE_DEFAULT])


def purchases_window(field, date_from, date_to):


    return and_(purchases_date_column(field).between(date_from, date_to),
                population_clause())


TRUCKING_DATE_FIELDS = {
    "etd": TruckingConsignment.execution_date,
    "eta": TruckingConsignment.eta_works,
}
LOGISTICS_ORDER_DATE_FIELDS = {
    "etd": LogisticsConsignment.etd_sailing_date,
    "eta": LogisticsConsignment.actual_arrival_date,
}
LOGISTICS_DATE_DEFAULT = "etd"


def imports_date_column(field):
    return IMPORTS_DATE_FIELDS.get(field or IMPORTS_DATE_DEFAULT,
                                   IMPORTS_DATE_FIELDS[IMPORTS_DATE_DEFAULT])


_LINE_VALUE = (
    select(func.sum(ConsignmentItem.quantity * LINE_EFFECTIVE_UNIT_PRICE))
    .select_from(ConsignmentItem)
    .join(ConsignmentOrderItem,
          ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
    .where(ConsignmentItem.consignment_id == Consignment.id)
    .where(ConsignmentItem.is_deleted.is_(False))
    .correlate(Consignment)
    .scalar_subquery()
)


_ORDER_RATE = (
    select(ConsignmentBatchGroup.exchange_rate)
    .where(ConsignmentBatchGroup.id == Consignment.batch_group_id)
    .correlate(Consignment)
    .scalar_subquery()
)

CONSIGNMENT_VALUE = func.coalesce(
    Consignment.pkr_total,
    _LINE_VALUE * _ORDER_RATE,
    0,
)


def _imports_line_column(date_field):


    if (date_field or IMPORTS_DATE_DEFAULT) == "required_date":
        return ConsignmentOrderItem.required_date
    return PERIOD_ETA


def _imports_window_membership(date_field, date_from, date_to):


    return Consignment.id.in_(
        select(ConsignmentItem.consignment_id)
        .join(Consignment, Consignment.id == ConsignmentItem.consignment_id)


        .join(ConsignmentOrderItem,
              ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
        .where(ConsignmentItem.is_deleted.is_(False))
        .where(_imports_line_column(date_field).between(date_from, date_to))
        .distinct()
        .scalar_subquery()
    )


def _imports_dated_ids(date_field):


    return (
        select(ConsignmentItem.consignment_id)
        .join(Consignment, Consignment.id == ConsignmentItem.consignment_id)


        .join(ConsignmentOrderItem,
              ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
        .where(ConsignmentItem.is_deleted.is_(False))
        .where(_imports_line_column(date_field).isnot(None))
        .distinct()
        .scalar_subquery()
    )


def shaft_consignment_ids():
    return _shaft_consignment_ids().scalar_subquery()


def _imports_scope(shafts_only):

    scope = [_live_consignments()]
    if shafts_only:
        scope.append(Consignment.id.in_(shaft_consignment_ids()))
    return scope


def imports_period_value(db, date_from, date_to, date_field=None, shafts_only=False):


    scope = [*_imports_scope(shafts_only),
             _imports_window_membership(date_field, date_from, date_to)]


    value, consignments, orders = db.execute(
        select(
            func.coalesce(func.sum(CONSIGNMENT_VALUE), 0),
            func.count(Consignment.id),
            func.count(Consignment.batch_group_id.distinct()),
        )
        .where(*scope)
    ).one()

    lines = db.execute(
        select(func.count(ConsignmentItem.id))
        .select_from(ConsignmentItem)
        .join(Consignment, Consignment.id == ConsignmentItem.consignment_id)
        .where(ConsignmentItem.is_deleted.is_(False))
        .where(*scope)
    ).scalar()

    return value, consignments, orders, lines


def imports_value_undated(db, date_field=None, shafts_only=False):


    return db.execute(
        select(
            func.count(Consignment.id),
            func.coalesce(func.sum(CONSIGNMENT_VALUE), 0),
        )
        .where(*_imports_scope(shafts_only))
        .where(~Consignment.id.in_(_imports_dated_ids(date_field)))
    ).one()


def imports_date_coverage(db, date_field=None, shafts_only=False):


    column = imports_date_column(date_field)

    return db.execute(
        select(func.count(column), func.count(Consignment.id))
        .where(*_imports_scope(shafts_only))
    ).one()


def trucking_date_coverage(db, date_field=None):

    column = TRUCKING_DATE_FIELDS.get(date_field or LOGISTICS_DATE_DEFAULT,
                                      TRUCKING_DATE_FIELDS[LOGISTICS_DATE_DEFAULT])

    return db.execute(
        select(func.count(column), func.count(TruckingConsignment.id))
        .where(TruckingConsignment.is_deleted.is_(False))
    ).one()


def imports_in_process_by_stage(db, date_from=None, date_to=None,
                                date_field=None, shafts_only=False):


    status_counts = dict(
        db.execute(
            select(Consignment.current_status, func.count(Consignment.id))
            .where(*_imports_scope(shafts_only))
            .where(*([_imports_window_membership(date_field, date_from, date_to)]
                     if date_from is not None and date_to is not None else []))
            .where(Consignment.current_status.notin_(TERMINAL_STATUSES))
            .group_by(Consignment.current_status)
        ).all()
    )

    stage_counts = {}
    for stage, statuses in STAGE_GROUPS.items():
        if stage == "Closed":
            continue
        count = sum(status_counts.get(status, 0) for status in statuses)
        if count:
            stage_counts[stage] = count

    return stage_counts


def imports_shaft_counts(db):
    
    shaft_consignments = shaft_consignment_ids()

    arrived, in_process = db.execute(
        select(
            func.count(case((Consignment.current_status.in_(TERMINAL_STATUSES), 1))),
            func.count(case((Consignment.current_status.notin_(TERMINAL_STATUSES), 1))),
        )
        .where(_live_consignments())
        .where(Consignment.id.in_(shaft_consignments))
    ).one()

    return in_process, arrived


def procurement_period_totals(db, date_from, date_to, date_field=None):


    total, orders, quantity = db.execute(
        select(
            
            func.coalesce(func.sum(PurchasesData.amount), 0),
            func.count(func.distinct(PurchasesData.po_number)),
            func.coalesce(func.sum(PurchasesData.qty), 0),
        )
        .where(purchases_window(date_field, date_from, date_to))
    ).one()

    return total, orders, quantity


def procurement_category_totals(db, date_from, date_to, date_field=None):


    rows = db.execute(
        select(
            func.coalesce(Item.category, "Uncategorised"),
            func.coalesce(func.sum(PurchasesData.amount), 0),
        )
        .select_from(PurchasesData)
        .outerjoin(Item, Item.item_code == PurchasesData.item_code)
        .where(purchases_window(date_field, date_from, date_to))
        .group_by(func.coalesce(Item.category, "Uncategorised"))
    ).all()

    return {name: value for name, value in rows}


def procurement_delay(db, date_from, date_to, date_field=None):
    
    comparable, late = db.execute(
        select(
            func.count(func.distinct(PurchasesData.po_number)),
            func.count(func.distinct(
                case((PurchasesData.required_d < PurchasesData.purchase,
                      PurchasesData.po_number))
            )),
        )
        .where(purchases_window(date_field, date_from, date_to))
        .where(PurchasesData.required_d.isnot(None))
    ).one()

    return late, comparable


def procurement_cycle_times(db, date_from, date_to, date_field=None):


    in_window = purchases_window(date_field, date_from, date_to)

    store_days, store_rows = db.execute(
        select(
            func.avg(PurchasesData.purchase - PurchasesData.ppc_store),
            func.count(func.distinct(PurchasesData.po_number)),
        )
        .where(in_window)
        .where(PurchasesData.ppc_store.isnot(None))
        .where(PurchasesData.ppc_store <= PurchasesData.purchase)
    ).one()

    po_days, po_rows = db.execute(
        select(
            func.avg(PurchasesData.purchase - PurchasesData.po_date),
            func.count(func.distinct(PurchasesData.po_number)),
        )
        .where(in_window)
        .where(PurchasesData.po_date.isnot(None))
        .where(PurchasesData.po_date <= PurchasesData.purchase)
    ).one()

    to_days = lambda v: round(float(v), 1) if v is not None else None
    return to_days(store_days), store_rows, to_days(po_days), po_rows


def procurement_overview_metrics(db, date_from, date_to, date_field=None):


    in_window = purchases_window(date_field, date_from, date_to)
    has_required = PurchasesData.required_d.isnot(None)
    is_late = has_required & (PurchasesData.required_d < PurchasesData.purchase)
    store_ok = (PurchasesData.ppc_store.isnot(None)
                & (PurchasesData.ppc_store <= PurchasesData.purchase))
    po_ok = (PurchasesData.po_date.isnot(None)
             & (PurchasesData.po_date <= PurchasesData.purchase))

    row = db.execute(
        select(
            
            func.coalesce(func.sum(PurchasesData.amount), 0),
            func.count(func.distinct(PurchasesData.po_number)),
            func.coalesce(func.sum(PurchasesData.qty), 0),
            func.count(func.distinct(PurchasesData.po_number)).filter(has_required),
            func.count(func.distinct(PurchasesData.po_number)).filter(is_late),
            func.avg(PurchasesData.purchase - PurchasesData.ppc_store).filter(store_ok),
            func.count(func.distinct(PurchasesData.po_number)).filter(store_ok),
            func.avg(PurchasesData.purchase - PurchasesData.po_date).filter(po_ok),
            func.count(func.distinct(PurchasesData.po_number)).filter(po_ok),
        )
        .where(in_window)
    ).one()

    to_days = lambda v: round(float(v), 1) if v is not None else None

    return {
        "total": row[0], "orders": row[1], "quantity": row[2],
        "comparable": row[3], "late": row[4],
        "store_days": to_days(row[5]), "store_rows": row[6],
        "po_days": to_days(row[7]), "po_rows": row[8],
    }


def trucking_cost_total(db, date_from=None, date_to=None, date_field=None):


    column = TRUCKING_DATE_FIELDS.get(date_field or LOGISTICS_DATE_DEFAULT,
                                      TRUCKING_DATE_FIELDS[LOGISTICS_DATE_DEFAULT])

    query = (
        select(func.coalesce(func.sum(TruckingConsignment.actual_freight), 0))
        .where(TruckingConsignment.is_deleted.is_(False))
    )

    if date_from is not None and date_to is not None:
        query = query.where(column.between(date_from, date_to))

    return db.execute(query).scalar_one()


def shipments_handled(db, date_from=None, date_to=None, date_field=None):


    field = date_field or LOGISTICS_DATE_DEFAULT
    order_column = LOGISTICS_ORDER_DATE_FIELDS.get(
        field, LOGISTICS_ORDER_DATE_FIELDS[LOGISTICS_DATE_DEFAULT]
    )

    on_plan = (
        LogisticsConsignment.is_deleted.is_(False),
        LogisticsConsignment.on_shipping_plan.is_(True),
    )

    export_total, export_datable = db.execute(
        select(
            func.count(LogisticsConsignment.id),
            func.count(order_column),
        ).where(*on_plan)
    ).one()

    if date_from is None or date_to is None:
        return {
            "export": export_total,
            "export_datable": export_datable, "export_total": export_total,
        }

    export_orders = db.execute(
        select(func.count(LogisticsConsignment.id))
        .where(*on_plan)
        .where(order_column.between(date_from, date_to))
    ).scalar_one()

    return {
        "export": export_orders,
        "export_datable": export_datable, "export_total": export_total,
    }


def stock_totals(db):


    return db.execute(
        select(
            func.coalesce(func.sum(Stock.stock_qty_amount), 0),
            func.coalesce(func.sum(Stock.available_amount), 0),
            func.count(),
        ).select_from(Stock)
    ).one()


def stock_by_branch(db):


    return db.execute(
        select(
            Stock.branch,
            func.coalesce(func.sum(Stock.available_amount), 0),
            func.count(),
        )
        .where(Stock.branch.isnot(None))
        .group_by(Stock.branch)
    ).all()


def issuance_bounds(db):

    return db.execute(
        select(func.min(Issuance.from_date), func.max(Issuance.from_date))
    ).one()


def clip_period_to_issuance(date_from, date_to, earliest, latest):


    if earliest is None or latest is None:
        return None, None, None

    start = max(date_from, earliest)
    end = min(date_to, latest)
    if start > end:
        return None, None, None

    return (end - start).days + 1, start, end


def consumption_by_branch_for_period(db, date_from, date_to):


    earliest, latest = issuance_bounds(db)
    effective_days, start, end = clip_period_to_issuance(
        date_from, date_to, earliest, latest
    )
    if effective_days is None:
        return {"by_branch": {}, "effective_days": None, "from": None, "to": None}


    depletes_stock = (
        select(1)
        .where(Stock.item_code == Issuance.item_code)
        .where(Stock.branch == Issuance.branch)
        .correlate(Issuance)
        .exists()
    )

    rows = db.execute(
        select(
            Issuance.branch,
            func.coalesce(func.sum(Issuance.total_price), 0),
        )
        .where(Issuance.branch.isnot(None))
        .where(Issuance.from_date.between(start, end))
        .where(depletes_stock)
        .group_by(Issuance.branch)
    ).all()

    return {
        "by_branch": {branch: value for branch, value in rows},
        "effective_days": effective_days,
        "from": start,
        "to": end,
    }


def movement_value_by_factory(db):


    latest = inventory_helpers.latest_issuance_date(db)
    windows = inventory_helpers.issuance_window_bounds(latest)
    purchase_map = inventory_helpers.latest_purchase_map(db)


    branch_issuance, _ = inventory_helpers.issuance_windows(db, latest=latest)
    rows = inventory_calculations.narrow_stock_rows(db)
    return inventory_calculations.movement_value_by_branch(
        rows, purchase_map, windows["from_12m"], branch_issuance,
    )


def dead_item_ids(db, cutoff):


    branch_case = case(
        *[(PurchasesData.branch == code, name)
          for code, name in PURCHASES_BRANCH_TO_STOCK_BRANCH.items()],
        else_=None,
    )
    issued_since = (
        select(
            Issuance.item_code.label("item_code"),
            Issuance.branch.label("branch"),
            func.coalesce(func.sum(Issuance.total_price), 0).label("issued"),
        )
        .where(Issuance.item_code.isnot(None))
        .where(Issuance.from_date >= cutoff)
        .group_by(Issuance.item_code, Issuance.branch)
        .subquery()
    )


    purchased_since = (
        select(
            PurchasesData.item_code.label("item_code"),
            branch_case.label("branch"),
        )
        .where(PurchasesData.item_code.isnot(None))
        .where(PurchasesData.purchase >= cutoff)
        .where(PurchasesData.branch.in_(PURCHASES_BRANCH_TO_STOCK_BRANCH))
        .group_by(PurchasesData.item_code, branch_case)
        .subquery()
    )


    positions = (
        select(
            Stock.item_code.label("item_code"),
            Stock.branch.label("branch"),
            func.sum(Stock.available_qty).label("available_qty"),


            func.sum(Stock.available_amount).label("available_amount"),
        )
        .where(Stock.item_code.isnot(None))
        .group_by(Stock.item_code, Stock.branch)
        .subquery()
    )

    return (
        select(
            positions.c.item_code,
            positions.c.branch,
            positions.c.available_qty,
            positions.c.available_amount,
        )
        .outerjoin(issued_since,
                   (issued_since.c.item_code == positions.c.item_code)
                   & (issued_since.c.branch == positions.c.branch))
        .outerjoin(purchased_since,
                   (purchased_since.c.item_code == positions.c.item_code)
                   & (purchased_since.c.branch == positions.c.branch))
        .where(positions.c.available_qty > 0)
        .where(func.coalesce(issued_since.c.issued, 0) <= 0)
        .where(purchased_since.c.item_code.is_(None))
        .subquery()
    )


def dead_stock(db, threshold_days):


    earliest, latest = db.execute(
        select(func.min(Issuance.from_date), func.max(Issuance.from_date))
    ).one()

    if latest is None:
        return 0, Decimal("0"), 0

    history_days = (latest - earliest).days if earliest else 0
    cutoff = latest - timedelta(days=threshold_days)

    dead = dead_item_ids(db, cutoff)

    lines, value = db.execute(
        select(
            func.count(dead.c.item_code),
            func.coalesce(func.sum(dead.c.available_amount), 0),
        )
    ).one()

    return lines, value, history_days


def imports_population(db, date_from=None, date_to=None, date_field=None,
                       shafts_only=False):
    scope = _imports_scope(shafts_only)
    if date_from is not None and date_to is not None:
        scope.append(_imports_window_membership(date_field, date_from, date_to))

    in_process = Consignment.current_status.notin_(TERMINAL_STATUSES)
    arrived = Consignment.current_status == Status.ARRIVED_AT_WORKS.value
    cancelled = Consignment.current_status == Status.ORDER_CANCELLED.value

    def bucket(condition):
        return (
            func.count(case((condition, 1))),
            func.coalesce(func.sum(case((condition, CONSIGNMENT_VALUE))), 0),
        )

    row = db.execute(
        select(
            func.count(Consignment.id),
            func.coalesce(func.sum(CONSIGNMENT_VALUE), 0),
            *bucket(in_process), *bucket(arrived), *bucket(cancelled),


            func.count(Consignment.batch_group_id.distinct()),
        ).where(*scope)
    ).one()

    keys = ("total", "in_process", "arrived", "cancelled")
    population = {
        key: {"count": row[i * 2], "value": row[i * 2 + 1]}
        for i, key in enumerate(keys)
    }
    population["total"]["orders"] = row[8]
    return population


def imports_delay(db, date_from=None, date_to=None, date_field=None,
                  shafts_only=False):
    from app.dashboard.imports.calculations import DELAY_GRACE_DAYS

    scope = _imports_scope(shafts_only)
    if date_from is not None and date_to is not None:
        scope.append(_imports_window_membership(date_field, date_from, date_to))


    required = EARLIEST_REQUIRED_DATE
    measurable = and_(required.isnot(None), Consignment.eta_works.isnot(None))
    late = Consignment.eta_works > required + DELAY_GRACE_DAYS

    comparable, late_count, late_value = db.execute(
        select(
            func.count(case((measurable, 1))),
            func.count(case((and_(measurable, late), 1))),
            func.coalesce(func.sum(case((and_(measurable, late), CONSIGNMENT_VALUE))), 0),
        ).where(*scope)
    ).one()

    return {
        "count": late_count,
        "value": late_value,
        "basis": comparable,
        "grace_days": DELAY_GRACE_DAYS,
        "delay_pct": round(late_count / comparable * 100, 1) if comparable else None,
    }


def imports_coverage(db, date_from, date_to, date_field=None, shafts_only=False):
    column = imports_date_column(date_field)
    label = "ETA at works" if (date_field or IMPORTS_DATE_DEFAULT) == "eta_works" else "required date"
    scope = _imports_scope(shafts_only)

    earliest, latest, total = db.execute(
        select(func.min(column), func.max(column), func.count(Consignment.id)).where(*scope)
    ).one()
    in_period = db.execute(
        select(func.count(Consignment.id)).where(*scope)
        .where(column.between(date_from, date_to))
    ).scalar_one()

    return coverage(earliest, latest, in_period, total, label)


def imports_live_rows(db, shafts_only=False):


    from app.dashboard.imports.helpers import (
        fetch_all_consignments, fetch_shaft_lines,
    )
    consignments = fetch_all_consignments(db, shafts_only=shafts_only)
    shaft_lines = fetch_shaft_lines(db) if shafts_only else None
    return consignments, shaft_lines


def imports_window_lines(db, date_from, date_to, date_field=None,
                         shafts_only=False):


    from app.dashboard.imports.helpers import fetch_period_lines
    return fetch_period_lines(
        db, date_from, date_to, date_field,
        work=None, supplier=None, country=None, shafts_only=shafts_only,
    )


def purchases_coverage(db, date_from, date_to, date_field=None):
    column = purchases_date_column(date_field)
    label = "PO date" if (date_field or PURCHASES_DATE_DEFAULT) == "po_date" else "purchase date"


    earliest, latest, total = db.execute(
        select(func.min(column), func.max(column),
               func.count(func.distinct(PurchasesData.po_number)))
        .where(population_clause())
    ).one()
    in_period = db.execute(
        select(func.count(func.distinct(PurchasesData.po_number)))
        .where(purchases_window(date_field, date_from, date_to))
    ).scalar_one()

    return coverage(earliest, latest, in_period, total, label)


def logistics_coverage(db, date_from, date_to, date_field=None):
    column = TRUCKING_DATE_FIELDS.get(date_field or LOGISTICS_DATE_DEFAULT,
                                      TRUCKING_DATE_FIELDS[LOGISTICS_DATE_DEFAULT])
    label = "ETD (departure)" if (date_field or LOGISTICS_DATE_DEFAULT) == "etd" else "ETA (arrival)"
    live = TruckingConsignment.is_deleted.is_(False)

    earliest, latest, total = db.execute(
        select(func.min(column), func.max(column),
               func.count(TruckingConsignment.id)).where(live)
    ).one()
    if date_from is None or date_to is None:
        in_period = total             
    else:
        in_period = db.execute(
            select(func.count(TruckingConsignment.id)).where(live)
            .where(column.between(date_from, date_to))
        ).scalar_one()
    dated = db.execute(
        select(func.count(column)).where(live)
    ).scalar_one()

    
    return {**coverage(earliest, latest, in_period, total, label), "rows_dated": dated}


def issuance_period(db, date_from, date_to):
    value, items, lines, quantity = db.execute(
        select(
            func.coalesce(func.sum(Issuance.total_price), 0),
            func.count(func.distinct(Issuance.item_code)),
            func.count(Issuance.id),
            func.coalesce(func.sum(Issuance.quantity), 0),
        ).where(Issuance.from_date.between(date_from, date_to))
    ).one()

    return {"value": value, "items": items, "lines": lines, "quantity": quantity}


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


def issuance_overview_metrics(db, date_from, date_to):


    period = issuance_period(db, date_from, date_to)

    earliest, latest, total = db.execute(
        select(func.min(Issuance.from_date), func.max(Issuance.from_date),
               func.count(Issuance.id))
    ).one()

    return {
        "period": period,
        "coverage": coverage(earliest, latest, period["lines"], total, "issuance date"),
    }


def logistics_packed_tonnage(db, date_from=None, date_to=None):


    packed = PackingStatus.PACKED.value
    status_match = or_(
        LogisticsPackage.line_packing_status == packed,
        and_(
            LogisticsPackage.line_packing_status.is_(None),
            LogisticsPackage.consignment.has(LogisticsConsignment.packing_status == packed),
        ),
    )
    conditions = [
        LogisticsPackage.is_deleted.is_(False),


        LogisticsPackage.consignment.has(LogisticsConsignment.is_deleted.is_(False)),
        status_match,


        LogisticsPackage.consignment.has(LogisticsConsignment.current_status.in_(UNDISPATCHED_STATUSES)),
    ]
    if date_from is not None and date_to is not None:


        conditions.append(
            LogisticsPackage.consignment.has(
                func.coalesce(LogisticsConsignment.packing_date,
                              LogisticsConsignment.actual_rfd_date)
                .between(date_from, date_to)
            )
        )

    weight, weighed, packages = db.execute(
        select(
            func.coalesce(func.sum(LogisticsPackage.box_gross_weight), 0),
            func.count(LogisticsPackage.box_gross_weight),
            func.coalesce(func.sum(func.coalesce(LogisticsPackage.package_count, 1)), 0),
        ).where(*conditions)
    ).one()

    return {
        "kilograms": weight,
        "tonnes": round(float(weight) / 1000, 1) if weight else 0.0,
        "packages": packages,
        
        "basis": weighed,
    }


def logistics_transit_time(db, date_from=None, date_to=None, date_field=None):

    column = LOGISTICS_ORDER_DATE_FIELDS.get(
        date_field or LOGISTICS_DATE_DEFAULT,
        LOGISTICS_ORDER_DATE_FIELDS[LOGISTICS_DATE_DEFAULT],
    )

    measurable = and_(
        LogisticsConsignment.etd_sailing_date.isnot(None),
        LogisticsConsignment.actual_arrival_date.isnot(None),
        
        
        LogisticsConsignment.actual_arrival_date >= LogisticsConsignment.etd_sailing_date,
    )

    conditions = [LogisticsConsignment.is_deleted.is_(False), measurable]
    if date_from is not None and date_to is not None:
        conditions.append(column.between(date_from, date_to))

    days, orders = db.execute(
        select(
            func.avg(LogisticsConsignment.actual_arrival_date
                     - LogisticsConsignment.etd_sailing_date),
            func.count(LogisticsConsignment.id),
        ).where(*conditions)
    ).one()

    return {
        "days": round(float(days), 1) if days is not None else None,
        "basis": orders,
    }
