from datetime import timedelta

from sqlalchemy import select, func, or_, and_, desc, tuple_

from app.imports.models import (
    Consignment, ConsignmentBatchGroup, ConsignmentItem, ConsignmentOrderItem,
)
from app.imports.demand_dates import EARLIEST_REQUIRED_DATE
from app.imports.order_view import reference_label_from
from app.logistics.models import LogisticsConsignment, LogisticsOrderGroup
from app.logistics.batching import mo_display, group_batch_counts
from app.trucking.models import TruckingConsignment
from app.loading.schemas.stores_schemas import Stock, Issuance, PurchasesData
from app.masters.models import Branch, Supplier

from app.dashboard.references import clamp, paginate, sql_search_clause


from app.dashboard.purchases.helpers import population_clause
from app.enums import Status
from app.dashboard.imports.helpers import LINE_EFFECTIVE_UNIT_PRICE
from app.dashboard.whole.helpers import (
    CONSIGNMENT_VALUE, TERMINAL_STATUSES, shaft_consignment_ids,
    purchases_date_column,
    TRUCKING_DATE_FIELDS, LOGISTICS_DATE_DEFAULT,
    _live_consignments, dead_item_ids,
    _imports_window_membership,
)


def _money(amount):
    value = float(amount or 0)
    if abs(value) >= 1_000_000_000:
        return f"Rs {value / 1_000_000_000:.2f}B"
    if abs(value) >= 1_000_000:
        return f"Rs {value / 1_000_000:.1f}M"
    if abs(value) >= 1_000:
        return f"Rs {value / 1_000:.0f}K"
    return f"Rs {value:,.0f}"


def _joined(*parts):
    return " · ".join(part for part in parts if part) or None


def _set(total, items, page, page_size, unit="record", groups=None, group_unit=None):


    return paginate(items, page, page_size, total=total or 0, unit=unit,
                    groups=groups, group_unit=group_unit)


def _consignment_query():


    return (
        select(
            Consignment.id,
            ConsignmentBatchGroup.instrument_number,


            ConsignmentBatchGroup.payment_instrument,


            ConsignmentBatchGroup.founding_consignment_id,
            ConsignmentBatchGroup.batches_ever,
            Consignment.batch_sequence,
            Consignment.current_status,
            Supplier.name,
            Branch.name,
            CONSIGNMENT_VALUE.label("value"),
        )
        .select_from(Consignment)
        .join(ConsignmentBatchGroup,
              ConsignmentBatchGroup.id == Consignment.batch_group_id)
        .outerjoin(Supplier, Supplier.id == ConsignmentBatchGroup.supplier_id)
        .outerjoin(Branch, Branch.id == ConsignmentBatchGroup.works_branch_id)
        .where(_live_consignments())
    )


def _consignment_rows(db, query, total, page, page_size, badge_value=True):
    page, size = clamp(page, page_size)
    rows = db.execute(
        query.order_by(desc("value"), Consignment.id)
        .offset((page - 1) * size).limit(size)
    ).all()

    return _set(total, [
        {
            "id": cid,
            "reference": reference_label_from(mode, instrument,
                                              founding, ever, sequence),
            "detail": status,
            "meta": _joined(supplier, branch),
            "badge": _money(value) if badge_value else status,
        }
        for (cid, instrument, mode, founding, ever, sequence,
             status, supplier, branch, value) in rows
    ], page, size)


def imports_value_references(db, date_from, date_to, date_field=None,
                             shafts_only=False, page=None, page_size=None,
                             search=None):


    conditions = [or_(
        Consignment.current_status.notin_(TERMINAL_STATUSES),
        and_(Consignment.current_status == Status.ARRIVED_AT_WORKS.value,
             _imports_window_membership(date_field, date_from, date_to)),
    )]
    if shafts_only:
        conditions.append(Consignment.id.in_(shaft_consignment_ids()))

    return consignment_line_rows(db, conditions, page, page_size, search)


def imports_in_process_references(db, date_from=None, date_to=None, date_field=None,
                                  shafts_only=False, page=None, page_size=None,
                                  search=None):


    conditions = [Consignment.current_status.notin_(TERMINAL_STATUSES)]
    if shafts_only:
        conditions.append(Consignment.id.in_(shaft_consignment_ids()))

    return consignment_line_rows(db, conditions, page, page_size, search)


def shaft_references(db, arrived, page=None, page_size=None, search=None):

    ids = shaft_consignment_ids()
    status = (Consignment.current_status.in_(TERMINAL_STATUSES) if arrived
              else Consignment.current_status.notin_(TERMINAL_STATUSES))

    return consignment_line_rows(
        db, [Consignment.id.in_(ids), status], page, page_size, search
    )


def _po_search_ids(search):


    clause = sql_search_clause(
        search, PurchasesData.po_number, PurchasesData.supplier,
        PurchasesData.branch, PurchasesData.item_name,
    )
    if clause is None:
        return None
    return (
        select(PurchasesData.po_number)
        .where(clause).where(population_clause())
        .distinct().scalar_subquery()
    )


def _po_rows(db, query, total, page, page_size):
    page, size = clamp(page, page_size)
    rows = db.execute(query.offset((page - 1) * size).limit(size)).all()

    return _set(total, [
        {
            "id": po or f"row-{index}",
            "reference": po or "(no PO)",
            "detail": items,
            "meta": _joined(supplier, branch),
            "badge": _money(amount),
        }
        for index, (po, supplier, branch, items, amount) in enumerate(rows)
    ], page, size)


def _po_select(date_column, date_from, date_to):
    return (
        select(
            PurchasesData.po_number,
            func.min(PurchasesData.supplier),
            func.min(PurchasesData.branch),
            func.string_agg(func.distinct(PurchasesData.item_name), ", "),
            func.coalesce(func.sum(PurchasesData.amount), 0).label("value"),
        )
        .where(date_column.between(date_from, date_to))
        .where(population_clause())
        .group_by(PurchasesData.po_number)
        .order_by(desc("value"))
    )


def procurement_value_references(db, date_from, date_to, date_field=None,
                                 page=None, page_size=None, search=None):
    column = purchases_date_column(date_field)
    conditions = [column.between(date_from, date_to), population_clause()]
    matched = _po_search_ids(search)
    if matched is not None:
        conditions.append(PurchasesData.po_number.in_(matched))

    total = db.execute(
        select(func.count(func.distinct(PurchasesData.po_number)))
        .where(*conditions)
    ).scalar()

    query = _po_select(column, date_from, date_to)
    if matched is not None:
        query = query.where(PurchasesData.po_number.in_(matched))
    return _po_rows(db, query, total, page, page_size)


def procurement_delay_references(db, date_from, date_to, date_field=None,
                                 page=None, page_size=None, search=None):

    column = purchases_date_column(date_field)
    late = PurchasesData.required_d < PurchasesData.purchase
    matched = _po_search_ids(search)

    total_conditions = [
        column.between(date_from, date_to),
        population_clause(),
        PurchasesData.required_d.isnot(None),
        late,
    ]
    if matched is not None:
        total_conditions.append(PurchasesData.po_number.in_(matched))

    total = db.execute(
        select(func.count(func.distinct(PurchasesData.po_number)))
        .where(*total_conditions)
    ).scalar()

    query = (
        _po_select(column, date_from, date_to)
        .where(PurchasesData.required_d.isnot(None))
        .where(late)
    )
    if matched is not None:
        query = query.where(PurchasesData.po_number.in_(matched))
    return _po_rows(db, query, total, page, page_size)


def trucking_cost_references(db, date_from, date_to, date_field=None, movement=None,
                             page=None, page_size=None, search=None):


    column = TRUCKING_DATE_FIELDS.get(date_field or LOGISTICS_DATE_DEFAULT,
                                      TRUCKING_DATE_FIELDS[LOGISTICS_DATE_DEFAULT])
    freight = func.coalesce(TruckingConsignment.actual_freight,
                            TruckingConsignment.quoted_freight, 0)

    conditions = [TruckingConsignment.is_deleted.is_(False)]
    if date_from is not None and date_to is not None:
        conditions.append(column.between(date_from, date_to))
    if movement == "Unclassified":
        conditions.append(TruckingConsignment.movement_type.is_(None))
    elif movement:
        conditions.append(TruckingConsignment.movement_type == movement)

    clause = sql_search_clause(
        search, TruckingConsignment.reference_no, TruckingConsignment.source,
        TruckingConsignment.source_ref, TruckingConsignment.movement_type,
        TruckingConsignment.transporter_name,
    )
    if clause is not None:
        conditions.append(clause)

    total = db.execute(
        select(func.count(TruckingConsignment.id)).where(*conditions)
    ).scalar()

    page, size = clamp(page, page_size)
    rows = db.execute(
        select(
            TruckingConsignment.id,
            TruckingConsignment.reference_no,
            TruckingConsignment.source,
            TruckingConsignment.source_ref,
            TruckingConsignment.movement_type,
            TruckingConsignment.transporter_name,
            freight.label("value"),
        )
        .where(*conditions)
        .order_by(desc("value"), TruckingConsignment.id)
        .offset((page - 1) * size).limit(size)
    ).all()

    return _set(total, [
        {
            "id": jid,
            "reference": reference or f"TRK-{jid}",
            "detail": movement_type or "Unclassified",
            "meta": _joined(transporter, source, source_ref),
            "badge": _money(value),
        }
        for jid, reference, source, source_ref, movement_type, transporter, value in rows
    ], page, size)


def shipments_handled_references(db, date_from, date_to, date_field=None,
                                 page=None, page_size=None, search=None):


    from app.dashboard.whole.helpers import LOGISTICS_ORDER_DATE_FIELDS

    column = LOGISTICS_ORDER_DATE_FIELDS.get(
        date_field or LOGISTICS_DATE_DEFAULT,
        LOGISTICS_ORDER_DATE_FIELDS[LOGISTICS_DATE_DEFAULT],
    )


    conditions = [
        LogisticsConsignment.is_deleted.is_(False),
        LogisticsConsignment.on_shipping_plan.is_(True),
    ]
    if date_from is not None and date_to is not None:     
        conditions.append(column.between(date_from, date_to))

    clause = sql_search_clause(
        search, LogisticsOrderGroup.mo_no, LogisticsOrderGroup.customer_name,
        LogisticsOrderGroup.order_type, LogisticsConsignment.current_status,
    )
    if clause is not None:
        conditions.append(clause)

    total = db.execute(
        select(func.count(LogisticsConsignment.id))
        .select_from(LogisticsConsignment)
        .join(LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id)
        .where(*conditions)
    ).scalar()

    page, size = clamp(page, page_size)
    rows = db.execute(
        select(
            LogisticsConsignment.id,
            LogisticsOrderGroup.mo_no,
            LogisticsOrderGroup.customer_name,
            LogisticsOrderGroup.order_type,
            LogisticsConsignment.current_status,
            LogisticsConsignment.order_group_id,
            LogisticsConsignment.batch_no,
        )
        .select_from(LogisticsConsignment)
        .join(LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id)
        .where(*conditions)
        .order_by(LogisticsConsignment.id.desc())
        .offset((page - 1) * size).limit(size)
    ).all()


    ever = group_batch_counts(db, {r[5] for r in rows})

    return _set(total, [
        {
            "id": oid,
            "reference": mo_display(mo, ever.get(group_id), batch_no) or f"LOG-{oid}",
            "detail": customer,
            "meta": _joined(order_type, status),
            "badge": status,
        }
        for oid, mo, customer, order_type, status, group_id, batch_no in rows
    ], page, size)


def _stock_rows(db, conditions, total, page, page_size, search=None,
                value_column=None):


    value_column = (Stock.stock_qty_amount if value_column is None
                    else value_column)
    page, size = clamp(page, page_size)

    clause = sql_search_clause(search, Stock.item_code, Stock.item_name)
    if clause is not None:
        conditions = list(conditions) + [clause]


        total = db.execute(
            select(func.count(func.distinct(Stock.item_code))).where(*conditions)
        ).scalar()

    rows = db.execute(
        select(
            Stock.item_code,
            func.min(Stock.item_name),
            func.count(func.distinct(Stock.branch)),
            func.coalesce(func.sum(value_column), 0).label("value"),
        )
        .where(*conditions)
        .group_by(Stock.item_code)
        .order_by(desc("value"), Stock.item_code)
        .offset((page - 1) * size).limit(size)
    ).all()

    return _set(total, [
        {
            "id": code,
            "reference": code or "(no code)",
            "detail": name,
            "meta": f"{branches} store{'' if branches == 1 else 's'}",
            "badge": _money(value),
        }
        for code, name, branches, value in rows
    ], page, size)


def stock_value_references(db, page=None, page_size=None, search=None):
    conditions = [Stock.item_code.isnot(None)]
    total = db.execute(
        select(func.count(func.distinct(Stock.item_code))).where(*conditions)
    ).scalar()
    return _stock_rows(db, conditions, total, page, page_size, search)


def dead_stock_references(db, threshold_days, page=None, page_size=None, search=None):


    latest = db.execute(select(func.max(Issuance.from_date))).scalar()
    if latest is None:
        return paginate([], page, page_size)

    cutoff = latest - timedelta(days=threshold_days)
    dead = dead_item_ids(db, cutoff)


    conditions = [tuple_(Stock.item_code, Stock.branch).in_(
        select(dead.c.item_code, dead.c.branch))]
    total = db.execute(
        select(func.count()).select_from(Stock).where(*conditions)
    ).scalar()
    return _stock_rows(db, conditions, total, page, page_size, search,
                       value_column=Stock.available_amount)


def imports_status_references(db, bucket, date_from=None, date_to=None,
                              date_field=None, shafts_only=False,
                              page=None, page_size=None, search=None):


    status = (Status.ARRIVED_AT_WORKS.value if bucket == "arrived"
              else Status.ORDER_CANCELLED.value)

    conditions = [Consignment.current_status == status]
    if date_from is not None and date_to is not None:
        conditions.append(_imports_window_membership(date_field, date_from, date_to))
    if shafts_only:
        conditions.append(Consignment.id.in_(shaft_consignment_ids()))

    return consignment_line_rows(db, conditions, page, page_size, search)


def imports_delayed_references(db, date_from=None, date_to=None, date_field=None,
                               shafts_only=False, page=None, page_size=None,
                               search=None):


    from app.dashboard.imports.calculations import DELAY_GRACE_DAYS


    required = EARLIEST_REQUIRED_DATE
    days_late = (Consignment.eta_works - required)
    conditions = [
        required.isnot(None),
        Consignment.eta_works.isnot(None),
        days_late > DELAY_GRACE_DAYS,
    ]
    if date_from is not None and date_to is not None:
        conditions.append(_imports_window_membership(date_field, date_from, date_to))
    if shafts_only:
        conditions.append(Consignment.id.in_(shaft_consignment_ids()))

    clause = sql_search_clause(search, ConsignmentBatchGroup.instrument_number,
                               Supplier.name, Branch.name)
    if clause is not None:
        conditions.append(clause)

    total = db.execute(
        select(func.count(Consignment.id))
        .select_from(Consignment)
        .join(ConsignmentBatchGroup,
              ConsignmentBatchGroup.id == Consignment.batch_group_id)
        .outerjoin(Supplier, Supplier.id == ConsignmentBatchGroup.supplier_id)
        .outerjoin(Branch, Branch.id == ConsignmentBatchGroup.works_branch_id)
        .where(_live_consignments()).where(*conditions)
    ).scalar()

    page, size = clamp(page, page_size)
    rows = db.execute(
        select(
            Consignment.id, ConsignmentBatchGroup.instrument_number,
            ConsignmentBatchGroup.payment_instrument,


            ConsignmentBatchGroup.founding_consignment_id,
            ConsignmentBatchGroup.batches_ever,
            Consignment.batch_sequence,
            Supplier.name, Branch.name, days_late.label("days"),
        )
        .select_from(Consignment)
        .join(ConsignmentBatchGroup,
              ConsignmentBatchGroup.id == Consignment.batch_group_id)
        .outerjoin(Supplier, Supplier.id == ConsignmentBatchGroup.supplier_id)
        .outerjoin(Branch, Branch.id == ConsignmentBatchGroup.works_branch_id)
        .where(_live_consignments()).where(*conditions)
        .order_by(desc("days"), Consignment.id)
        .offset((page - 1) * size).limit(size)
    ).all()

    return _set(total, [
        {
            "id": cid,
            "reference": reference_label_from(mode, instrument,
                                              founding, ever, sequence),
            "detail": f"{days} days late",
            "meta": _joined(supplier, branch),
            "badge": f"{days} days late",
        }
        for (cid, instrument, mode, founding, ever, sequence,
             supplier, branch, days) in rows
    ], page, size, unit="consignment")


def issuance_references(db, date_from, date_to, page=None, page_size=None, search=None):


    conditions = [Issuance.from_date.between(date_from, date_to),
                  Issuance.item_code.isnot(None)]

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

    return _set(total, [
        {
            "id": code,
            "reference": code,
            "detail": name,
            "meta": f"{_qty(quantity)} issued over {lines} line{'' if lines == 1 else 's'}",
            "badge": _money(value),
        }
        for code, name, quantity, lines, value in rows
    ], page, size)


def _qty(value):

    number = float(value or 0)
    return f"{number:,.0f}" if number.is_integer() else f"{number:,.3f}".rstrip("0").rstrip(".")


def _line_query(conditions):
    return (
        select(
            ConsignmentItem.id,
            Consignment.id.label("consignment_id"),
            ConsignmentBatchGroup.instrument_number,
            ConsignmentBatchGroup.payment_instrument,


            ConsignmentBatchGroup.founding_consignment_id,
            ConsignmentBatchGroup.batches_ever,
            Consignment.batch_sequence,
            ConsignmentOrderItem.item_name,
            ConsignmentItem.quantity,
            ConsignmentOrderItem.unit_of_measurement,
            Consignment.eta_works.label("period_eta"),
            Supplier.name,
            Branch.name,
            (ConsignmentItem.quantity * LINE_EFFECTIVE_UNIT_PRICE
             * ConsignmentBatchGroup.exchange_rate).label("value"),
        )
        .select_from(ConsignmentItem)
        .join(Consignment, Consignment.id == ConsignmentItem.consignment_id)
        .join(ConsignmentBatchGroup,
              ConsignmentBatchGroup.id == Consignment.batch_group_id)


        .join(ConsignmentOrderItem,
              ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
        .outerjoin(Supplier, Supplier.id == ConsignmentBatchGroup.supplier_id)
        .outerjoin(Branch, Branch.id == ConsignmentBatchGroup.works_branch_id)
        .where(ConsignmentItem.is_deleted.is_(False))
        .where(_live_consignments())
        .where(*conditions)
    )


def consignment_line_rows(db, conditions, page, page_size, search=None):


    page, size = clamp(page, page_size)

    clause = sql_search_clause(
        search, ConsignmentBatchGroup.instrument_number, Supplier.name, Branch.name,
        ConsignmentOrderItem.item_name, Consignment.current_status,
    )
    search_conditions = list(conditions) + ([clause] if clause is not None else [])

    total, groups = db.execute(
        select(func.count(ConsignmentItem.id),
               func.count(func.distinct(ConsignmentItem.consignment_id)))
        .select_from(ConsignmentItem)
        .join(Consignment, Consignment.id == ConsignmentItem.consignment_id)
        .join(ConsignmentBatchGroup,
              ConsignmentBatchGroup.id == Consignment.batch_group_id)


        .join(ConsignmentOrderItem,
              ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
        .outerjoin(Supplier, Supplier.id == ConsignmentBatchGroup.supplier_id)
        .outerjoin(Branch, Branch.id == ConsignmentBatchGroup.works_branch_id)
        .where(ConsignmentItem.is_deleted.is_(False))
        .where(_live_consignments())
        .where(*search_conditions)
    ).one()

    rows = db.execute(
        _line_query(search_conditions)
        .order_by(desc("value"), ConsignmentItem.id)
        .offset((page - 1) * size).limit(size)
    ).all()

    def measure(quantity, unit):
        if quantity is None:
            return None
        number = f"{float(quantity):,.3f}".rstrip("0").rstrip(".")
        return f"{number} {unit or ''}".strip()

    items = [
        {
            "id": f"line-{line_id}",
            "reference": reference_label_from(mode, instrument,
                                              founding, ever, sequence),
            "detail": name,
            "meta": " · ".join(part for part in (
                measure(quantity, unit),
                f"ETA {eta}" if eta else "no ETA",
                supplier,
            ) if part),
            "badge": _money(value),
        }
        for (line_id, cid, instrument, mode, founding, ever, sequence,
             name, quantity, unit, eta, supplier, branch, value) in rows
    ]

    return paginate(items, page, size, total=total or 0,
                    unit="line", groups=groups or 0, group_unit="consignment")


def order_type_references(db, order_type, date_from, date_to, date_field=None,
                          undated=False, all_time=False, page=None, page_size=None,
                          search=None):


    from app.dashboard.whole.helpers import LOGISTICS_ORDER_DATE_FIELDS

    column = LOGISTICS_ORDER_DATE_FIELDS.get(
        date_field or LOGISTICS_DATE_DEFAULT,
        LOGISTICS_ORDER_DATE_FIELDS[LOGISTICS_DATE_DEFAULT],
    )


    conditions = [LogisticsConsignment.is_deleted.is_(False)]
    if undated:
        conditions.append(column.is_(None))
    elif all_time:
        
        
        conditions.append(LogisticsOrderGroup.order_type == order_type)
    else:
        if date_from is not None and date_to is not None:     
            conditions.append(column.between(date_from, date_to))
        conditions.append(LogisticsOrderGroup.order_type == order_type)

    clause = sql_search_clause(
        search, LogisticsOrderGroup.mo_no, LogisticsOrderGroup.customer_name,
        LogisticsOrderGroup.order_type, LogisticsConsignment.current_status,
    )
    if clause is not None:
        conditions.append(clause)

    total = db.execute(
        select(func.count(LogisticsConsignment.id))
        .select_from(LogisticsConsignment)
        .join(LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id)
        .where(*conditions)
    ).scalar()


    groups = db.execute(
        select(func.count(func.distinct(LogisticsOrderGroup.id)))
        .select_from(LogisticsConsignment)
        .join(LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id)
        .where(*conditions)
    ).scalar()

    page, size = clamp(page, page_size)
    rows = db.execute(
        select(
            LogisticsConsignment.id,
            LogisticsOrderGroup.mo_no,
            LogisticsOrderGroup.customer_name,
            LogisticsOrderGroup.order_type,
            LogisticsConsignment.current_status,
            LogisticsConsignment.order_group_id,
            LogisticsConsignment.batch_no,
        )
        .select_from(LogisticsConsignment)
        .join(LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id)
        .where(*conditions)
        .order_by(LogisticsConsignment.id.desc())
        .offset((page - 1) * size).limit(size)
    ).all()


    ever = group_batch_counts(db, {r[5] for r in rows})

    return _set(total, [
        {
            "id": oid,
            "reference": mo_display(mo, ever.get(group_id), batch_no) or f"LOG-{oid}",
            "detail": customer,
            "meta": _joined(kind or "type not stated", status),
            "badge": kind or "not stated",
        }
        for oid, mo, customer, kind, status, group_id, batch_no in rows
    
    
    ], page, size, unit="batch", groups=groups, group_unit="order")
