from sqlalchemy import select, func, or_, case
from sqlalchemy.orm import joinedload, selectinload

from app.imports.models import (
    Consignment, ConsignmentBatchGroup, ConsignmentItem, ConsignmentOrderItem,
    EtaRevisionHistory,
)
from app.imports.demand_dates import EARLIEST_REQUIRED_DATE, earliest_required_date
from app.imports.order_view import line_category
from app.masters.models import Supplier, Item, Branch
from app.enums import PriceBasis, Status
from app.dashboard.period import coverage
from app.dashboard.shafts import is_shaft_line, shaft_consignment_ids

from app.dashboard.imports.factories import FACTORY_CODES, factory_code  # noqa: F401


def fetch_consignments(db):


    query = select(Consignment).where(
        Consignment.is_deleted == False
    ).options(
        selectinload(Consignment.items).joinedload(ConsignmentItem.order_item)
            .joinedload(ConsignmentOrderItem.item),
        joinedload(Consignment.batch_group).joinedload(ConsignmentBatchGroup.supplier),
        joinedload(Consignment.batch_group).joinedload(ConsignmentBatchGroup.works_branch),
    )

    return db.execute(query).scalars().all()


DATE_FIELDS = {
    "eta_works": Consignment.eta_works,


    "required_date": EARLIEST_REQUIRED_DATE,
}
DATE_FIELD_DEFAULT = "eta_works"

DATE_FIELD_OPTIONS = [
    {"value": "eta_works", "label": "ETA Works"},
    {"value": "required_date", "label": "Required date"},
]


def date_column(field):
    return DATE_FIELDS.get(field or DATE_FIELD_DEFAULT, DATE_FIELDS[DATE_FIELD_DEFAULT])


def source_coverage(db, date_from, date_to, date_field=None):


    column = date_column(date_field)
    label = "ETA Works" if (date_field or DATE_FIELD_DEFAULT) == "eta_works" else "required date"

    earliest, latest, total = db.execute(
        select(func.min(column), func.max(column), func.count(Consignment.id))
        .where(Consignment.is_deleted == False)
    ).one()

    in_period = db.execute(
        select(func.count(Consignment.id))
        .where(Consignment.is_deleted == False)
        .where(column.between(date_from, date_to))
    ).scalar_one()

    return coverage(earliest, latest, in_period, total, label)


LINE_EFFECTIVE_UNIT_PRICE = case(
    (ConsignmentOrderItem.price_basis == PriceBasis.WEIGHT.value,
     ConsignmentOrderItem.unit_weight * ConsignmentOrderItem.weight_unit_price),
    else_=ConsignmentOrderItem.unit_price,
)


PERIOD_ETA = Consignment.eta_works


LINE_VALUE_PKR = (
    ConsignmentItem.quantity * LINE_EFFECTIVE_UNIT_PRICE
    * ConsignmentBatchGroup.exchange_rate
)


def line_date_column(date_field):


    if (date_field or DATE_FIELD_DEFAULT) == "required_date":
        return ConsignmentOrderItem.required_date
    return PERIOD_ETA


def _line_query(shafts_only=False):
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
            ConsignmentOrderItem.unit_price,
            ConsignmentBatchGroup.exchange_rate,
            PERIOD_ETA.label("period_eta"),
            Consignment.current_status,
            Supplier.name.label("supplier"),
            Branch.name.label("branch"),


            Item.category.label("category"),
            LINE_VALUE_PKR.label("value"),
        )
        .select_from(ConsignmentItem)
        .join(Consignment, Consignment.id == ConsignmentItem.consignment_id)


        .join(ConsignmentBatchGroup,
              ConsignmentBatchGroup.id == Consignment.batch_group_id)
        .join(ConsignmentOrderItem,
              ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
        .outerjoin(Supplier, Supplier.id == ConsignmentBatchGroup.supplier_id)
        .outerjoin(Branch, Branch.id == ConsignmentBatchGroup.works_branch_id)


        .outerjoin(Item, Item.id == ConsignmentOrderItem.item_id)
        .where(ConsignmentItem.is_deleted.is_(False))
        .where(Consignment.is_deleted.is_(False))
    )


def fetch_period_lines(db, date_from=None, date_to=None, date_field=None,
                       work=None, supplier=None, country=None, shafts_only=False):


    query = _line_query()

    if shafts_only:
        query = query.where(is_shaft_line())
    if date_from is not None and date_to is not None:
        query = query.where(line_date_column(date_field).between(date_from, date_to))
    if work:
        query = query.where(Branch.name == work)
    if supplier:
        query = query.where(Supplier.name == supplier)
    if country:
        query = query.where(ConsignmentBatchGroup.origin == country)

    return db.execute(query.order_by(LINE_VALUE_PKR.desc(), ConsignmentItem.id)).all()


def fetch_shaft_lines(db, date_from=None, date_to=None, date_field=None,
                      work=None, supplier=None, country=None):


    query = _line_query().where(is_shaft_line())

    if date_from is not None and date_to is not None:
        query = query.where(line_date_column(date_field).between(date_from, date_to))
    if work:
        query = query.where(Branch.name == work)
    if supplier:
        query = query.where(Supplier.name == supplier)
    if country:
        query = query.where(ConsignmentBatchGroup.origin == country)

    return db.execute(query.order_by(LINE_VALUE_PKR.desc(), ConsignmentItem.id)).all()


def fetch_filtered_consigments(
        db,
        work, status, item_category,
        supplier, country, from_date,
        to_date, mode_of_shipment,
        date_from=None, date_to=None,
        date_field=None, search=None, shafts_only=False,
        include_arrived=True,
    ):


    query = select(Consignment).where(
        Consignment.is_deleted == False
    ).options(


        selectinload(Consignment.items).joinedload(ConsignmentItem.order_item)
            .joinedload(ConsignmentOrderItem.item),
        selectinload(Consignment.items).joinedload(ConsignmentItem.order_item),
        
        
        joinedload(Consignment.batch_group).joinedload(ConsignmentBatchGroup.supplier),
        joinedload(Consignment.batch_group).joinedload(ConsignmentBatchGroup.works_branch),
    )


    if not include_arrived:
        query = query.where(Consignment.current_status != Status.ARRIVED_AT_WORKS.value)

    if shafts_only:
        
        
        query = query.where(Consignment.id.in_(shaft_consignment_ids()))

    if search:
        
        
        term = f"%{search.strip()}%"
        query = query.where(or_(
            Consignment.gd_number.ilike(term),
            
            Consignment.batch_group.has(or_(
                ConsignmentBatchGroup.instrument_number.ilike(term),
                ConsignmentBatchGroup.origin.ilike(term),
            )),


            Consignment.id.in_(
                select(ConsignmentItem.consignment_id)
                .join(ConsignmentOrderItem,
                      ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
                .where(ConsignmentItem.is_deleted.is_(False))
                .where(or_(ConsignmentOrderItem.item_name.ilike(term),
                           ConsignmentOrderItem.item_code.ilike(term)))
                .distinct()
                .scalar_subquery()
            ),


            Consignment.batch_group.has(
                ConsignmentBatchGroup.supplier.has(Supplier.name.ilike(term))
            ),
        ))

    if work:
        query = query.where(Consignment.batch_group.has(
            ConsignmentBatchGroup.works_branch.has(Branch.name == work)
        ))

    if status:
       query = query.where(
            Consignment.current_status == status
        )

    if item_category:
        query = (
            query.join(Consignment.items)
                 .join(ConsignmentItem.order_item)
                 .join(ConsignmentOrderItem.item)
                 .where(Item.category == item_category)
        )

    if supplier:
        query = query.where(Consignment.batch_group.has(
            ConsignmentBatchGroup.supplier.has(Supplier.name == supplier)
        ))

    if country:
        query = query.where(Consignment.batch_group.has(
            ConsignmentBatchGroup.origin == country
        ))
        
    if from_date:
        query = query.where(Consignment.eta_works >= from_date)
    if to_date:
        query = query.where(Consignment.eta_works <= to_date)

    if mode_of_shipment:
        query = query.where(
            Consignment.mode_of_shipment == mode_of_shipment
        )


    if date_from is not None and date_to is not None:
        query = query.where(Consignment.id.in_(
            select(ConsignmentItem.consignment_id)
            .join(Consignment, Consignment.id == ConsignmentItem.consignment_id)


            .join(ConsignmentOrderItem,
                  ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
            .where(ConsignmentItem.is_deleted.is_(False))
            .where(line_date_column(date_field).between(date_from, date_to))
            .distinct()
            .scalar_subquery()
        ))

    return db.execute(query).unique().scalars().all()


def fetch_all_consignments(db, shafts_only=False):


    return fetch_filtered_consigments(
        db,
        work=None, status=None, item_category=None, supplier=None, country=None,
        from_date=None, to_date=None, mode_of_shipment=None,
        shafts_only=shafts_only,
    )


LATEST_ETA_REVISION_PREVIOUS = (
    select(EtaRevisionHistory.previous_eta)
    .where(EtaRevisionHistory.consignment_id == Consignment.id)
    .where(EtaRevisionHistory.eta_type == "eta")
    .order_by(EtaRevisionHistory.created_at.desc(), EtaRevisionHistory.id.desc())
    .limit(1)
    .correlate(Consignment)
    .scalar_subquery()
)


def fetch_open_shaft_rows(db):


    return db.execute(
        _line_query()
        .add_columns(
            ConsignmentOrderItem.specification,
            ConsignmentOrderItem.required_date,
            
            Consignment.eta.label("latest_eta"),
            LATEST_ETA_REVISION_PREVIOUS.label("previous_eta"),


            Consignment.remarks,
        )
        .where(is_shaft_line())
        .where(Consignment.current_status.not_in(
            [Status.ARRIVED_AT_WORKS.value, Status.ORDER_CANCELLED.value]))
        .order_by(PERIOD_ETA, ConsignmentItem.id)
    ).all()
