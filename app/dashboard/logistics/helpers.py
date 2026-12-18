from sqlalchemy import select, or_, and_, func
from sqlalchemy.orm import joinedload, selectinload

from app.logistics.models import LogisticsConsignment, LogisticsOrderGroup, LogisticsPackage
from app.trucking.models import TruckingConsignment
from app.dashboard.period import coverage
from app.dashboard.logistics.countries import expand_country_filter
from app.dashboard.logistics.customers import expand_customer_filter
from app.enums import PackingStatus, UNDISPATCHED_STATUSES


NOT_STATED = "Not stated"


UNCLASSIFIED = "Unclassified"


SHIPMENT_DATE_FIELDS = {
    "etd": LogisticsConsignment.etd_sailing_date,
    "eta": LogisticsConsignment.actual_arrival_date,
}
SHIPMENT_DATE_DEFAULT = "etd"
SHIPMENT_DATE_OPTIONS = [
    {"value": "etd", "label": "ETD (sailing)"},
    {"value": "eta", "label": "ETA (arrival)"},
]


PACKING_DATE_FIELDS = {
    "packed": LogisticsConsignment.packing_date,
    "rfd": LogisticsConsignment.actual_rfd_date,
}
PACKING_DATE_DEFAULT = "packed"
PACKING_DATE_OPTIONS = [
    {"value": "packed", "label": "Packed date"},
    {"value": "rfd", "label": "Actual RFD date"},
]


TRANSPORT_DATE_FIELDS = {
    "etd": TruckingConsignment.execution_date,
    "eta": TruckingConsignment.eta_works,
}
TRANSPORT_DATE_DEFAULT = "etd"
TRANSPORT_DATE_OPTIONS = [
    {"value": "etd", "label": "ETD (execution)"},
    {"value": "eta", "label": "ETA (arrival at works)"},
]


def _column(fields, default, field):
    return fields.get(field or default, fields[default])


def shipment_date_column(field):
    return _column(SHIPMENT_DATE_FIELDS, SHIPMENT_DATE_DEFAULT, field)


def packing_date_column(field):
    return _column(PACKING_DATE_FIELDS, PACKING_DATE_DEFAULT, field)


def transport_date_column(field):
    return _column(TRANSPORT_DATE_FIELDS, TRANSPORT_DATE_DEFAULT, field)


def _coverage(db, model, column, date_from, date_to, label, extra=None):

    conditions = [model.is_deleted == False]
    if extra is not None:
        conditions.append(extra)

    earliest, latest, total = db.execute(
        select(func.min(column), func.max(column), func.count(model.id))
        .where(*conditions)
    ).one()
    dated = db.execute(
        select(func.count(model.id)).where(*conditions).where(column.isnot(None))
    ).scalar_one()
    if date_from is None or date_to is None:
        
        in_period = total
    else:
        in_period = db.execute(
            select(func.count(model.id)).where(*conditions)
            .where(column.between(date_from, date_to))
        ).scalar_one()


    return {**coverage(earliest, latest, in_period, total, label), "rows_dated": dated}


SCOPE_ALL = "all"
SCOPE_FOB = "fob"
SCOPE_OTHER = "other"

_FOB = func.upper(func.trim(func.coalesce(LogisticsOrderGroup.incoterm, ""))) == "FOB"


def shipment_scope_clause(scope):


    if scope == SCOPE_FOB:
        return _FOB
    if scope == SCOPE_OTHER:
        return ~_FOB
    return None


def shipments_coverage(db, date_from, date_to, date_field=None, scope=None):
    label = "ETD (sailing)" if (date_field or SHIPMENT_DATE_DEFAULT) == "etd" else "ETA (arrival)"


    on_plan = LogisticsConsignment.on_shipping_plan.is_(True)
    narrow = shipment_scope_clause(scope)
    if narrow is not None:
        
        
        on_plan = and_(on_plan, LogisticsConsignment.order_group.has(narrow))
    return _coverage(db, LogisticsConsignment, shipment_date_column(date_field),
                     date_from, date_to, label, extra=on_plan)


def packing_coverage(db, date_from, date_to, date_field=None):
    label = "packed date" if (date_field or PACKING_DATE_DEFAULT) == "packed" else "actual RFD date"
    
    
    has_packages = LogisticsConsignment.packages.any(LogisticsPackage.is_deleted == False)
    cover = _coverage(db, LogisticsConsignment, packing_date_column(date_field),
                      date_from, date_to, label, extra=has_packages)
    
    
    from app.dashboard.logistics.calculations import NOT_YET_PACKED_STATUSES
    cover["undated_not_packed"] = db.execute(
        select(func.count(LogisticsConsignment.id))
        .where(LogisticsConsignment.is_deleted == False, has_packages,
               LogisticsConsignment.packing_date.is_(None),
               LogisticsConsignment.current_status.in_(NOT_YET_PACKED_STATUSES))
    ).scalar_one()
    return cover


def transport_coverage(db, date_from, date_to, date_field=None):
    label = "ETD (execution)" if (date_field or TRANSPORT_DATE_DEFAULT) == "etd" else "ETA (arrival at works)"
    return _coverage(db, TruckingConsignment, transport_date_column(date_field),
                     date_from, date_to, label)


def fetch_orders(db):


    query = select(LogisticsConsignment).where(
        LogisticsConsignment.is_deleted == False,


        LogisticsConsignment.on_shipping_plan.is_(True),


    ).options(
        selectinload(LogisticsConsignment.packages),
        selectinload(LogisticsConsignment.containers),
        joinedload(LogisticsConsignment.order_group),
    )
    return db.execute(query.order_by(LogisticsConsignment.id)).scalars().all()


def fetch_filtered_orders(db, status, shipping_line, country, customer,
                          etd_from, etd_to, search,
                          date_from=None, date_to=None, date_field=None,
                          scope=None):
    query = select(LogisticsConsignment).join(
        LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id
    ).where(
        LogisticsConsignment.is_deleted == False,


        LogisticsConsignment.on_shipping_plan.is_(True),


    ).options(
        selectinload(LogisticsConsignment.packages),
        selectinload(LogisticsConsignment.containers),
        joinedload(LogisticsConsignment.order_group),
    )


    narrow = shipment_scope_clause(scope)
    if narrow is not None:
        query = query.where(narrow)

    if status:
        query = query.where(LogisticsConsignment.current_status.in_(status))
    if shipping_line:
        query = query.where(LogisticsConsignment.shipping_line.in_(shipping_line))
    if country:


        query = query.where(
            func.upper(func.trim(LogisticsOrderGroup.origin_country))
            .in_(expand_country_filter(country)))
    if customer:
        query = query.where(LogisticsOrderGroup.customer_name.in_(customer))
    
    
    if date_from is not None and date_to is not None:
        query = query.where(shipment_date_column(date_field).between(date_from, date_to))
    if etd_from:
        query = query.where(LogisticsConsignment.port_in_date >= etd_from)
    if etd_to:
        query = query.where(LogisticsConsignment.port_in_date <= etd_to)
    if search:
        pattern = "%" + search.strip() + "%"
        query = query.where(
            or_(
                LogisticsOrderGroup.mo_no.ilike(pattern),
                LogisticsOrderGroup.customer_name.ilike(pattern),
                LogisticsOrderGroup.origin_country.ilike(pattern),
            )
        )

    return db.execute(query.order_by(LogisticsConsignment.id)).scalars().all()


def fetch_packages(db):


    query = select(LogisticsPackage).where(
        LogisticsPackage.is_deleted == False,
        LogisticsPackage.consignment.has(LogisticsConsignment.is_deleted == False),
    ).options(
        joinedload(LogisticsPackage.consignment).joinedload(LogisticsConsignment.order_group)
    )
    return db.execute(query.order_by(LogisticsPackage.id)).scalars().all()


def packing_customer_clause(customer):
    if not customer:
        return None
    return LogisticsPackage.consignment.has(
        LogisticsConsignment.order_group.has(
            func.upper(func.trim(LogisticsOrderGroup.customer_name)).in_(
                expand_customer_filter(customer)
            )
        )
    )


def fetch_filtered_packages(db, status, works, product_category,
                            business_type, customer, packing_from,
                            packing_to, search,
                            date_from=None, date_to=None, date_field=None):
    query = select(LogisticsPackage).where(
        LogisticsPackage.is_deleted == False,
        LogisticsPackage.consignment.has(LogisticsConsignment.is_deleted == False),
    ).options(
        joinedload(LogisticsPackage.consignment).joinedload(LogisticsConsignment.order_group)
    )


    if status:
        query = query.where(LogisticsPackage.consignment.has(LogisticsConsignment.packing_status.in_(status)))
    if works:
        query = query.where(LogisticsPackage.consignment.has(LogisticsConsignment.packing_works.overlap(list(works))))
    if packing_from:
        query = query.where(LogisticsPackage.consignment.has(LogisticsConsignment.packing_date >= packing_from))
    if packing_to:
        query = query.where(LogisticsPackage.consignment.has(LogisticsConsignment.packing_date <= packing_to))


    if product_category:
        query = query.where(
            LogisticsPackage.consignment.has(
                LogisticsConsignment.order_group.has(LogisticsOrderGroup.department.in_(product_category))
            )
        )
    if business_type:
        query = query.where(
            LogisticsPackage.consignment.has(
                LogisticsConsignment.order_group.has(LogisticsOrderGroup.order_type.in_(business_type))
            )
        )
    if customer:
        query = query.where(packing_customer_clause(customer))

    
    if date_from is not None and date_to is not None:
        query = query.where(LogisticsPackage.consignment.has(
            packing_date_column(date_field).between(date_from, date_to)
        ))

    if search:
        pattern = "%" + search.strip() + "%"
        query = query.where(
            or_(
                LogisticsPackage.consignment.has(LogisticsConsignment.colour_code.ilike(pattern)),
                LogisticsPackage.consignment.has(
                    LogisticsConsignment.order_group.has(
                        or_(
                            LogisticsOrderGroup.customer_name.ilike(pattern),
                            LogisticsOrderGroup.department.ilike(pattern),
                        )
                    )
                ),
            )
        )

    return db.execute(query.order_by(LogisticsPackage.id)).scalars().all()


def _packed_package_conditions(works, product_category, business_type, customer,
                               packing_from, packing_to, search,
                               date_from=None, date_to=None, date_field=None):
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

    if works:
        conditions.append(LogisticsPackage.consignment.has(LogisticsConsignment.packing_works.overlap(list(works))))
    if packing_from:
        conditions.append(LogisticsPackage.consignment.has(LogisticsConsignment.packing_date >= packing_from))
    if packing_to:
        conditions.append(LogisticsPackage.consignment.has(LogisticsConsignment.packing_date <= packing_to))
    if product_category:
        conditions.append(LogisticsPackage.consignment.has(
            LogisticsConsignment.order_group.has(LogisticsOrderGroup.department.in_(product_category))
        ))
    if business_type:
        conditions.append(LogisticsPackage.consignment.has(
            LogisticsConsignment.order_group.has(LogisticsOrderGroup.order_type.in_(business_type))
        ))
    if customer:
        conditions.append(packing_customer_clause(customer))
    if date_from is not None and date_to is not None:
        conditions.append(LogisticsPackage.consignment.has(
            packing_date_column(date_field).between(date_from, date_to)
        ))
    if search:
        pattern = "%" + search.strip() + "%"
        conditions.append(or_(
            LogisticsPackage.consignment.has(LogisticsConsignment.colour_code.ilike(pattern)),
            LogisticsPackage.consignment.has(
                LogisticsConsignment.order_group.has(
                    or_(
                        LogisticsOrderGroup.customer_name.ilike(pattern),
                        LogisticsOrderGroup.department.ilike(pattern),
                    )
                )
            ),
        ))
    return conditions


def packed_packages_count(db, works, product_category, business_type, customer,
                          packing_from, packing_to, search,
                          date_from=None, date_to=None, date_field=None):
    conditions = _packed_package_conditions(
        works, product_category, business_type, customer,
        packing_from, packing_to, search, date_from, date_to, date_field)
    return db.execute(
        select(func.coalesce(func.sum(func.coalesce(LogisticsPackage.package_count, 1)), 0))
        .where(*conditions)
    ).scalar_one()


def fetch_packed_packages(db, works, product_category, business_type, customer,
                          packing_from, packing_to, search,
                          date_from=None, date_to=None, date_field=None):


    conditions = _packed_package_conditions(
        works, product_category, business_type, customer,
        packing_from, packing_to, search, date_from, date_to, date_field)
    query = select(LogisticsPackage).where(*conditions).options(
        joinedload(LogisticsPackage.consignment).joinedload(LogisticsConsignment.order_group)
    )
    return db.execute(query.order_by(LogisticsPackage.id)).scalars().all()


def fetch_trucking(db):
    query = select(TruckingConsignment).where(
        TruckingConsignment.is_deleted == False
    ).options(
        selectinload(TruckingConsignment.vehicles),
        
        selectinload(TruckingConsignment.sources),
    )
    return db.execute(query.order_by(TruckingConsignment.id)).scalars().all()


def fetch_filtered_trucking(db, movement_type, source, payment_status,
                            transporter, exec_from, exec_to, search,
                            date_from=None, date_to=None, date_field=None):
    query = select(TruckingConsignment).where(
        TruckingConsignment.is_deleted == False
    ).options(
        selectinload(TruckingConsignment.vehicles),
        
        selectinload(TruckingConsignment.sources),
    )


    if movement_type:
        wanted = [m for m in movement_type if m != UNCLASSIFIED]
        clauses = []
        if wanted:
            clauses.append(TruckingConsignment.movement_type.in_(wanted))
        if UNCLASSIFIED in movement_type:
            clauses.append(TruckingConsignment.movement_type.is_(None))
        if clauses:
            query = query.where(or_(*clauses))
    if source:
        query = query.where(TruckingConsignment.source.in_(source))
    if payment_status:
        query = query.where(TruckingConsignment.payment_term.in_(payment_status))
    if transporter:
        query = query.where(TruckingConsignment.transporter_name.in_(transporter))
    
    
    if date_from is not None and date_to is not None:
        query = query.where(transport_date_column(date_field).between(date_from, date_to))
    if exec_from:
        query = query.where(TruckingConsignment.execution_date >= exec_from)
    if exec_to:
        query = query.where(TruckingConsignment.execution_date <= exec_to)
    if search:
        pattern = "%" + search.strip() + "%"
        query = query.where(
            or_(
                TruckingConsignment.transporter_name.ilike(pattern),
                TruckingConsignment.destination.ilike(pattern),
                TruckingConsignment.item_details.ilike(pattern),
            )
        )

    return db.execute(query.order_by(TruckingConsignment.id)).scalars().all()


def logistics_links(db, jobs):


    ref_ids = {
        j.source_ref for j in jobs
        if j.source == "from-logistics" and j.source_ref
    }

    int_ids = []
    for ref in ref_ids:
        try:
            int_ids.append(int(ref))
        except (TypeError, ValueError):
            continue

    if not int_ids:
        return {}

    rows = db.execute(
        select(
            LogisticsConsignment.id,
            LogisticsOrderGroup.customer_name,
            LogisticsOrderGroup.origin_city,
            LogisticsOrderGroup.origin_province,
        )
        .join(LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id)
        .where(LogisticsConsignment.id.in_(int_ids))
    ).all()

    return {
        str(order_id): {"customer": customer, "city": city, "province": province}
        for order_id, customer, city, province in rows
    }


def order_type_counts(db, date_from=None, date_to=None, date_field=None):


    def split(conditions):
        rows = db.execute(
            select(
                LogisticsOrderGroup.order_type,
                func.count(func.distinct(LogisticsOrderGroup.id)),
            )
            .select_from(LogisticsConsignment)
            .join(LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id)
            .where(LogisticsConsignment.is_deleted == False)
            .where(*conditions)
            .group_by(LogisticsOrderGroup.order_type)
        ).all()

        counts = {(name or NOT_STATED): total for name, total in rows}
        export = counts.get("Export", 0)
        local = counts.get("Local", 0)
        not_stated = counts.get(NOT_STATED, 0)
        return {
            "export": export,
            "local": local,
            "not_stated": not_stated,
            "total": export + local + not_stated,
        }

    column = shipment_date_column(date_field)

    if date_from is None or date_to is None:
        windowed = split([])
        undated = {"export": 0, "local": 0, "not_stated": 0, "total": 0}
    else:
        windowed = split([column.between(date_from, date_to)])
        
        undated = split([column.is_(None)])

    return {
        **windowed,
        "windowed": date_from is not None and date_to is not None,
        "undated": undated,


        "all_time": split([]),
    }


def orders_of_type(orders, order_type):

    if order_type == NOT_STATED:
        return [o for o in orders if not o.order_group.order_type]
    return [o for o in orders if o.order_group.order_type == order_type]


def fetch_undated_orders(db, date_field=None, order_type=None,
                         on_shipping_plan=None, scope=None):


    query = (
        select(LogisticsConsignment)
        .join(LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id)
        .where(LogisticsConsignment.is_deleted == False)
        .where(shipment_date_column(date_field).is_(None))
        .options(joinedload(LogisticsConsignment.order_group))
    )
    if order_type == NOT_STATED:
        query = query.where(LogisticsOrderGroup.order_type.is_(None))
    elif order_type:
        query = query.where(LogisticsOrderGroup.order_type == order_type)
    
    
    if on_shipping_plan:
        query = query.where(LogisticsConsignment.on_shipping_plan.is_(True))
    
    
    narrow = shipment_scope_clause(scope)
    if narrow is not None:
        query = query.where(narrow)

    return db.execute(query.order_by(LogisticsConsignment.id)).scalars().all()
