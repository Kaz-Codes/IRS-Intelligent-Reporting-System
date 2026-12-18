from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload

from app.imports.models import (
    Consignment, ConsignmentBatchGroup, ConsignmentItem, ConsignmentOrderItem,
)
from app.logistics.models import (
    LogisticsConsignment, LogisticsOrderGroup, LogisticsJob, LogisticsJobItem,
)
from app.loading.schemas.stores_schemas import (
    PurchasesData, Stock, StoreRequisition,
)
from app.dashboard.shafts import shaft_item_codes, shaft_line_ids_named, shaft_names
from app.masters.models import Branch, Item, Supplier
from app.reports.models import SavedReport


from app.dashboard.inventory.helpers import (
    DEMAND_WINDOW_DAYS, DEFAULT_LEAD_TIME_DAYS, SAFETY_FACTOR,
)


TYPE_ORDER = ["purchases", "imports", "inventory", "logistics"]


FILTER_SUPPORT = {
    "purchases": {"item", "shaft", "supplier", "branch", "category", "date"},
    "imports":   {"shaft", "supplier", "branch", "category", "date"},
    "inventory": {"item", "shaft", "branch", "category"},
    "logistics": {"date"},
}


@dataclass
class Filters:


    item: Optional[list[str]] = None
    shaft: Optional[list[str]] = None
    supplier: Optional[list[str]] = None
    branch: Optional[list[str]] = None
    category: Optional[list[str]] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    search: Optional[str] = None

    def active_names(self):


        names = set()
        if self.item:
            names.add("item")
        if self.shaft:
            names.add("shaft")
        if self.supplier:
            names.add("supplier")
        if self.branch:
            names.add("branch")
        if self.category:
            names.add("category")
        if self.date_from or self.date_to:
            names.add("date")
        return names


def type_included(report_type, filters):
    return filters.active_names().issubset(FILTER_SUPPORT[report_type])


def selected_types(types):
    
    if not types:
        return list(TYPE_ORDER)
    return [t for t in TYPE_ORDER if t in types]


def _like(term):
    return "%" + term.strip() + "%"


def _purchases_conditions(f):
    conds = []
    if f.item:
        conds.append(PurchasesData.item_name.in_(f.item))
    if f.shaft:
        conds.append(PurchasesData.item_code.in_(shaft_item_codes(f.shaft)))
    if f.supplier:
        conds.append(PurchasesData.supplier.in_(f.supplier))
    if f.branch:
        conds.append(PurchasesData.branch.in_(f.branch))
    if f.category:
        conds.append(PurchasesData.item.has(Item.category.in_(f.category)))
    if f.date_from:
        conds.append(PurchasesData.purchase >= f.date_from)
    if f.date_to:
        conds.append(PurchasesData.purchase <= f.date_to)
    if f.search:
        p = _like(f.search)
        conds.append(or_(
            PurchasesData.item_name.ilike(p),
            PurchasesData.po_number.ilike(p),
            PurchasesData.ref_no.ilike(p),
            PurchasesData.supplier.ilike(p),
            PurchasesData.bill_no.ilike(p),
        ))
    return conds


def _imports_conditions(f):


    conds = [
        ConsignmentItem.is_deleted == False,  # noqa: E712
        Consignment.is_deleted == False,  # noqa: E712
    ]
    if f.shaft:
        conds.append(ConsignmentItem.id.in_(shaft_line_ids_named(f.shaft)))


    if f.supplier:
        conds.append(Consignment.batch_group.has(
            ConsignmentBatchGroup.supplier.has(Supplier.name.in_(f.supplier))
        ))
    if f.branch:
        conds.append(Consignment.batch_group.has(
            ConsignmentBatchGroup.works_branch.has(Branch.name.in_(f.branch))
        ))
    if f.category:
        conds.append(ConsignmentItem.order_item.has(
            ConsignmentOrderItem.item.has(Item.category.in_(f.category))
        ))


    if f.date_from:
        conds.append(ConsignmentOrderItem.requisition_date >= f.date_from)
    if f.date_to:
        conds.append(ConsignmentOrderItem.requisition_date <= f.date_to)

    if f.search:
        p = _like(f.search)
        conds.append(or_(
            ConsignmentOrderItem.item_name.ilike(p),
            Consignment.gd_number.ilike(p),
            
            
            Consignment.batch_group.has(or_(
                ConsignmentBatchGroup.instrument_number.ilike(p),
                ConsignmentBatchGroup.origin.ilike(p),
                ConsignmentBatchGroup.supplier.has(Supplier.name.ilike(p)),
            )),
        ))
    return conds


def _inventory_conditions(f):
    conds = []
    if f.item:
        conds.append(Stock.item_name.in_(f.item))
    if f.shaft:
        conds.append(Stock.item_code.in_(shaft_item_codes(f.shaft)))
    if f.branch:
        conds.append(Stock.branch.in_(f.branch))
    if f.category:
        conds.append(Stock.item.has(Item.category.in_(f.category)))
    if f.search:
        p = _like(f.search)
        conds.append(or_(
            Stock.item_name.ilike(p),
            Stock.item_code.ilike(p),
            Stock.branch.ilike(p),
        ))
    return conds


def _logistics_conditions(f):


    conds = [
        LogisticsJobItem.is_deleted == False,  # noqa: E712
        LogisticsJob.is_deleted == False,  # noqa: E712
        LogisticsConsignment.is_deleted == False,  # noqa: E712
    ]
    if f.date_from:
        conds.append(LogisticsConsignment.port_in_date >= f.date_from)
    if f.date_to:
        conds.append(LogisticsConsignment.port_in_date <= f.date_to)
    if f.search:
        p = _like(f.search)
        conds.append(or_(


            LogisticsOrderGroup.mo_no.ilike(p),
            LogisticsOrderGroup.customer_name.ilike(p),
            LogisticsConsignment.pod.ilike(p),
            LogisticsConsignment.shipping_line.ilike(p),
            LogisticsOrderGroup.origin_country.ilike(p),


            LogisticsJobItem.item_name.ilike(p),
            LogisticsJob.component_detail.ilike(p),
        ))
    return conds


_MODEL = {
    "purchases": PurchasesData,
    
    
    "imports": ConsignmentItem,
    "inventory": Stock,
    "logistics": LogisticsJobItem,
}

_CONDITIONS = {
    "purchases": _purchases_conditions,
    "imports": _imports_conditions,
    "inventory": _inventory_conditions,
    "logistics": _logistics_conditions,
}


_JOINS = {


    "imports": lambda stmt: (
        stmt.join(ConsignmentItem.consignment)
            .join(Consignment.batch_group)
            .join(ConsignmentItem.order_item)
    ),


    "logistics": lambda stmt: (
        stmt.join(LogisticsJobItem.job)
            .join(LogisticsJob.order_group)
            .join(LogisticsOrderGroup.batches)
    ),
}


_EXTRA_SELECT = {
    "logistics": [LogisticsConsignment],
}


_OPTIONS = {
    "purchases": lambda: (joinedload(PurchasesData.item),),
    "imports": lambda: (
        joinedload(ConsignmentItem.order_item).joinedload(ConsignmentOrderItem.item),


        joinedload(ConsignmentItem.consignment)
            .joinedload(Consignment.batch_group)
            .joinedload(ConsignmentBatchGroup.supplier),
        joinedload(ConsignmentItem.consignment)
            .joinedload(Consignment.batch_group)
            .joinedload(ConsignmentBatchGroup.works_branch),
        joinedload(ConsignmentItem.order_item),
        joinedload(ConsignmentItem.consignment).joinedload(Consignment.clearing_agent),
        joinedload(ConsignmentItem.consignment).joinedload(Consignment.loading_port),
        joinedload(ConsignmentItem.consignment).joinedload(Consignment.delivery_port),
    ),
    "inventory": lambda: (joinedload(Stock.item),),
    "logistics": lambda: (joinedload(LogisticsJobItem.job).joinedload(LogisticsJob.order_group),),
}


def conditions_for(report_type, filters):
    return _CONDITIONS[report_type](filters)


def _apply_join(stmt, report_type):
    join = _JOINS.get(report_type)
    return join(stmt) if join else stmt


def count_for(db, report_type, conds):
    model = _MODEL[report_type]


    stmt = _apply_join(select(func.count(model.id)).select_from(model), report_type)
    if conds:
        stmt = stmt.where(*conds)
    return db.execute(stmt).scalar() or 0


def _order_columns(report_type, model):


    return [model.id] + [extra.id for extra in _EXTRA_SELECT.get(report_type, [])]


def _run_typed_query(db, stmt, report_type):


    rows = db.execute(stmt).unique().all()
    if report_type in _EXTRA_SELECT:
        return rows
    return [row[0] for row in rows]


def fetch_slice(db, report_type, conds, offset, limit):
    model = _MODEL[report_type]
    extra = _EXTRA_SELECT.get(report_type, [])
    stmt = _apply_join(select(model, *extra), report_type).options(*_OPTIONS[report_type]())
    if conds:
        stmt = stmt.where(*conds)
    stmt = stmt.order_by(*_order_columns(report_type, model)).offset(offset).limit(limit)
    return _run_typed_query(db, stmt, report_type)


def fetch_all(db, report_type, conds, cap):
    
    
    model = _MODEL[report_type]
    extra = _EXTRA_SELECT.get(report_type, [])
    stmt = _apply_join(select(model, *extra), report_type).options(*_OPTIONS[report_type]())
    if conds:
        stmt = stmt.where(*conds)
    stmt = stmt.order_by(*_order_columns(report_type, model)).limit(cap)
    return _run_typed_query(db, stmt, report_type)


def plan_slices(counts_ordered, offset, limit):
    plan = []
    need = limit
    pos = 0  

    for report_type, count in counts_ordered:
        if need <= 0:
            break
        if count <= 0 or offset >= pos + count:
            pos += count
            continue
        sub_offset = max(0, offset - pos)
        take = min(count - sub_offset, need)
        if take > 0:
            plan.append((report_type, sub_offset, take))
            need -= take
        pos += count

    return plan


def reorder_levels_for(db, item_codes):
    codes = [c for c in item_codes if c]
    if not codes:
        return {}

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
        ).where(StoreRequisition.item_code.in_(codes))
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


def _distinct(db, column, extra=None):
    stmt = select(column).distinct()
    if extra is not None:
        stmt = stmt.where(extra)
    return [v for (v,) in db.execute(stmt).all() if v]


def build_options(db, types):
    items = set()
    suppliers = set()
    branches = set()
    categories = set()

    if "purchases" in types:
        items.update(_distinct(db, PurchasesData.item_name))
        suppliers.update(_distinct(db, PurchasesData.supplier))
        branches.update(_distinct(db, PurchasesData.branch))
    if "inventory" in types:
        items.update(_distinct(db, Stock.item_name))
        branches.update(_distinct(db, Stock.branch))
    if "imports" in types:
        suppliers.update(_distinct(
            db, Supplier.name, Supplier.consignment_groups.any(ConsignmentBatchGroup.is_deleted == False)  # noqa: E712
        ))
        branches.update(_distinct(
            db, Branch.name, Branch.consignment_groups.any(ConsignmentBatchGroup.is_deleted == False)  # noqa: E712
        ))

    
    if types:
        categories.update(_distinct(db, Item.category))


    shafts = shaft_names(db, imports="imports" in types,
                         catalogue=bool({"purchases", "inventory"} & set(types)))

    return {
        "items": sorted(items),
        "shafts": list(shafts),
        "suppliers": sorted(suppliers),
        "branches": sorted(branches),
        "categories": sorted(categories),
    }


def list_saved(db):
    stmt = (
        select(SavedReport)
        .where(SavedReport.is_deleted == False)  # noqa: E712
        .options(joinedload(SavedReport.created_by))
        .order_by(SavedReport.created_at.desc(), SavedReport.id.desc())
    )
    return db.execute(stmt).scalars().all()


def get_saved(db, report_id):
    stmt = (
        select(SavedReport)
        .where(SavedReport.id == report_id, SavedReport.is_deleted == False)  # noqa: E712
        .options(joinedload(SavedReport.created_by))
    )
    return db.execute(stmt).scalar_one_or_none()


def create_saved(db, data, user):
    saved = SavedReport(
        name=data.name,
        types=data.types,
        columns=data.columns,
        filters=data.filters,
        created_by_id=user.id,
    )
    db.add(saved)
    db.commit()
    db.refresh(saved)
    return saved


def update_saved(db, saved, data):
    saved.name = data.name
    saved.types = data.types
    saved.columns = data.columns
    saved.filters = data.filters
    db.commit()
    db.refresh(saved)
    return saved


def delete_saved(db, saved, user):
    saved.is_deleted = True
    saved.deleted_at = datetime.now(timezone.utc)
    saved.deleted_by_id = user.id
    db.commit()
