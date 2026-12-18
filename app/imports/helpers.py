from app.imports.models import (
    Consignment, ConsignmentItem, Payment, PaymentAddendum,
    ConsignmentChangeHistory, ConsignmentBatchGroup, ConsignmentOrderItem,
)
from sqlalchemy import select, func, or_, and_, not_, update, literal
from sqlalchemy.orm import joinedload, selectinload
from app.imports.serializers import serialize_many
from app.imports.models import ConsignmentChangeHistory, EtaRevisionHistory, StatusUpdateHistory

from app.enums import Status
from app.masters.models import Branch, Item, Supplier
from sqlalchemy import select
from datetime import datetime, timezone, date
from sqlalchemy.inspection import inspect
from decimal import Decimal
from app.imports.order_view import (
    consignment_number, line_item_code, line_item_name, line_specification,
    line_effective_unit_price, order_exchange_rate, order_instrument_number,
)


from app.imports.allocation import (  # noqa: F401
    AllocationError, OrderLineHasNoQuantity, OverAllocation, UnknownOrderLine,
    allocation_totals, allocation_view, lock_order_lines, reconcile_allocation,
)


STAGE_GROUPS = {
    "Pre-shipment": [Status.PENDING_TO_BE_ORDER.value, Status.TT_LC_IN_PROCESS.value],
    "Production": [
        Status.UNDER_PRODUCTION.value,
        Status.UNDER_INSPECTION.value,
        Status.READY_AWAITING_SAILING.value,
    ],
    "In transit": [Status.IN_TRANSIT.value],
    "Clearance": [
        Status.ARRIVED_AT_PORT.value,
        Status.UNDER_CUSTOM_CLEARANCE.value,
        Status.UNDER_EXAMINATION.value,
        Status.UNDER_ASSESSMENT.value,
        Status.UNDER_DE_STUFFING.value,
        Status.ASSIGNED_TO_GATE_OUT.value,
    ],
    "Inbound": [Status.ARRIVED_AT_HUB.value, Status.ON_ROAD.value],
    
    
    "Closed": [Status.ARRIVED_AT_WORKS.value, Status.ORDER_CANCELLED.value],
}

CLOSED_STATUS_VALUE = Status.ARRIVED_AT_WORKS.value


def coerce_value(model, field, value):
    if value is None:
        return value
    col_type = model.__table__.columns[field].type.__class__.__name__
    if col_type == "Date" and isinstance(value, str):
        return date.fromisoformat(value)
    if col_type == "DateTime" and isinstance(value, str):
        return datetime.fromisoformat(value)
    if col_type == "Numeric" and not isinstance(value, Decimal):
        return Decimal(str(value))
    return value


def split_consignment_payload(payload):


    consignment_columns = {c.key for c in Consignment.__mapper__.column_attrs}

    consignment_fields, group_fields, order_item_fields = {}, {}, {}
    unknown = []

    for key, value in payload.items():


        routed = False

        if key in consignment_columns:
            consignment_fields[key] = value
            routed = True
        if key in PAYLOAD_TO_GROUP:
            group_fields[PAYLOAD_TO_GROUP[key]] = value
            routed = True
        if key in PAYLOAD_TO_ORDER_ITEM:
            order_item_fields[PAYLOAD_TO_ORDER_ITEM[key]] = value
            routed = True
        if key in RETIRED_PAYLOAD_FIELDS:
            routed = True

        if not routed:
            unknown.append(key)

    if unknown:
        raise ValueError(
            f"Consignment payload carries field(s) that belong to no table: "
            f"{', '.join(sorted(unknown))}. They were not saved. If a column "
            f"was retired, add it to RETIRED_PAYLOAD_FIELDS with the reason; if "
            f"it moved, add it to PAYLOAD_TO_GROUP or PAYLOAD_TO_ORDER_ITEM."
        )

    return consignment_fields, group_fields, order_item_fields


def create_consignment_object(consignment_data, user):


    payload = consignment_data.model_dump(
        exclude_none=True, exclude={"items", "payments", "addenda"}
    )

    consignment_fields, _group, _order_item = split_consignment_payload(payload)
    consignment_fields["created_by_id"] = user.id

    return Consignment(**consignment_fields)


def split_item_payload(payload):


    line_columns = {c.key for c in ConsignmentItem.__mapper__.column_attrs}
    order_item_columns = {c.key for c in ConsignmentOrderItem.__mapper__.column_attrs}

    line_fields, order_item_fields, unknown = {}, {}, []

    for key, value in payload.items():
        if key in line_columns:
            line_fields[key] = value
        elif key in order_item_columns:
            order_item_fields[key] = value
        else:
            unknown.append(key)

    if unknown:
        raise ValueError(
            f"Consignment item payload carries field(s) that belong to no "
            f"table: {', '.join(sorted(unknown))}. They were not saved."
        )

    return line_fields, order_item_fields


def create_consignment_item_object(consignment_data):


    pairs = []

    for item in consignment_data.items:
        line_fields, order_item_fields = split_item_payload(item.model_dump())
        pairs.append((ConsignmentItem(**line_fields), order_item_fields))

    return pairs


def create_payment_object(consignment_data):


    payments = consignment_data.payments

    objects = []

    for payment in payments:
        payment_dict = payment.model_dump()
        objects.append(
            Payment(**payment_dict)
        )

    return objects

def create_addendum_object(consignment_data):


    objects = []

    for addendum in (consignment_data.addenda or []):
        objects.append(
            PaymentAddendum(**addendum.model_dump())
        )

    return objects


def fetch_consignment(db, consignment_id):
    query = select(Consignment).where(
        Consignment.id == consignment_id
    ).options(
        joinedload(Consignment.batch_group).joinedload(ConsignmentBatchGroup.supplier),
        joinedload(Consignment.batch_group).joinedload(ConsignmentBatchGroup.works_branch),


        joinedload(Consignment.batch_group)
            .selectinload(ConsignmentBatchGroup.order_items),
        joinedload(Consignment.loading_port),
        joinedload(Consignment.delivery_port),
        joinedload(Consignment.clearing_agent),


        selectinload(Consignment.items).selectinload(ConsignmentItem.order_item),


        joinedload(Consignment.batch_group).selectinload(ConsignmentBatchGroup.payments),
        joinedload(Consignment.batch_group).selectinload(ConsignmentBatchGroup.addenda),
        selectinload(Consignment.status_updates),
        selectinload(Consignment.eta_revisions),
        selectinload(Consignment.change_history),

        joinedload(Consignment.created_by),
        joinedload(Consignment.deleted_by)
    )
    

    return db.execute(query).scalar_one_or_none()


ORDER_CANCELLED_VALUE = Status.ORDER_CANCELLED.value


def fetch_consignments_page(db, include_deleted, include_closed, status, stage,
                            branch_id, supplier_id, requisition_type,
                            drafts_only, etd_from, etd_to, q, page, page_size,
                            sent_only=False):
    
    
    conditions = []

    if not include_deleted:
        conditions.append(Consignment.is_deleted == False)


    closed_statuses = (CLOSED_STATUS_VALUE, ORDER_CANCELLED_VALUE)
    is_truly_closed = Consignment.current_status.in_(closed_statuses)


    if stage and stage != "all":
        if stage == "Closed":
            conditions.append(is_truly_closed)
        else:
            stage_statuses = STAGE_GROUPS.get(stage)
            if stage_statuses:
                conditions.append(Consignment.current_status.in_(stage_statuses))

    if status:
        conditions.append(Consignment.current_status.in_(status))


    if (
        not include_closed and stage != "Closed"
        and not (status and (CLOSED_STATUS_VALUE in status or ORDER_CANCELLED_VALUE in status))
    ):
        conditions.append(not_(is_truly_closed))

    if branch_id:
        
        conditions.append(Consignment.batch_group.has(
            ConsignmentBatchGroup.works_branch_id.in_(branch_id)
        ))

    if supplier_id:
        conditions.append(Consignment.batch_group.has(
            ConsignmentBatchGroup.supplier_id.in_(supplier_id)
        ))

    if requisition_type:


        conditions.append(
            Consignment.id.in_(
                select(ConsignmentItem.consignment_id)
                .join(ConsignmentOrderItem,
                      ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
                .where(ConsignmentItem.is_deleted == False)  # noqa: E712
                .where(ConsignmentOrderItem.requisition_type.in_(requisition_type))
            )
        )


    if drafts_only:
        conditions.append(Consignment.record_state == "draft")


    if sent_only:
        conditions.append(
            or_(
                Consignment.sent_to_logistics_at.is_not(None),
                Consignment.sent_to_trucking_at.is_not(None),
            )
        )

    if etd_from:
        conditions.append(Consignment.etd >= etd_from)

    if etd_to:
        conditions.append(Consignment.etd <= etd_to)


    if q:
        needle = q.strip()
        pattern = "%" + needle + "%"

        searches = [
            Consignment.gd_number.ilike(pattern),


            Consignment.batch_group.has(or_(
                ConsignmentBatchGroup.instrument_number.ilike(pattern),
                ConsignmentBatchGroup.origin.ilike(pattern),
                ConsignmentBatchGroup.supplier.has(Supplier.name.ilike(pattern)),
                ConsignmentBatchGroup.works_branch.has(Branch.name.ilike(pattern)),
            )),


            Consignment.items.any(
                (ConsignmentItem.is_deleted == False) &  # noqa: E712
                ConsignmentItem.order_item.has(
                    or_(
                        ConsignmentOrderItem.item_name.ilike(pattern),
                        ConsignmentOrderItem.item_code.ilike(pattern),
                        ConsignmentOrderItem.reference_number.ilike(pattern),
                    )
                )
            ),
        ]

        
        if needle.isdigit():
            searches.append(Consignment.id == int(needle))

        conditions.append(or_(*searches))

    
    total = db.execute(
        select(func.count(Consignment.id)).where(*conditions)
    ).scalar()

    
    query = select(Consignment).where(*conditions).options(
        joinedload(Consignment.batch_group).joinedload(ConsignmentBatchGroup.supplier),
        joinedload(Consignment.batch_group).joinedload(ConsignmentBatchGroup.works_branch),
        joinedload(Consignment.loading_port),
        joinedload(Consignment.delivery_port),
        joinedload(Consignment.clearing_agent),


        selectinload(Consignment.items).selectinload(ConsignmentItem.order_item),


        joinedload(Consignment.batch_group).selectinload(ConsignmentBatchGroup.payments),
        joinedload(Consignment.batch_group).selectinload(ConsignmentBatchGroup.addenda),
        selectinload(Consignment.status_updates),
        selectinload(Consignment.eta_revisions),

        joinedload(Consignment.created_by),
        joinedload(Consignment.deleted_by)
    ).order_by(
        Consignment.id.desc()
    ).limit(page_size).offset((page - 1) * page_size)

    rows = db.execute(query).scalars().all()

    return rows, total


HAS_PENDING_ALLOCATION = (
    select(literal(1))
    .select_from(ConsignmentOrderItem)
    .where(ConsignmentOrderItem.batch_group_id == Consignment.batch_group_id)
    .where(ConsignmentOrderItem.is_deleted.is_(False))


    .where(ConsignmentOrderItem.allocated_quantity
           < ConsignmentOrderItem.ordered_quantity)
    .correlate(Consignment)
    .exists()
)


def pending_allocation_ids(db, consignments):


    if not consignments:
        return set()

    ids = [c.id for c in consignments]
    rows = db.execute(
        select(Consignment.id)
        .where(Consignment.id.in_(ids))
        .where(HAS_PENDING_ALLOCATION)
    ).scalars().all()

    return set(rows)


def fetch_all_consignment_history(db, include_reverted, consignment_id, page=1, page_size=20):
    conditions = [ConsignmentChangeHistory.consignment_id == consignment_id]

    if not include_reverted:
        conditions.append(ConsignmentChangeHistory.is_reverted == False)

    total = db.execute(
        select(func.count(ConsignmentChangeHistory.id)).where(*conditions)
    ).scalar()

    query = select(ConsignmentChangeHistory).where(*conditions).options(
        joinedload(ConsignmentChangeHistory.consignment),
        joinedload(ConsignmentChangeHistory.changed_by),
        joinedload(ConsignmentChangeHistory.reverted_by)
    ).order_by(
        ConsignmentChangeHistory.id.desc()
    ).limit(page_size).offset((page - 1) * page_size)

    rows = db.execute(query).scalars().all()

    return rows, total

def fetch_latest_consignment_history(db, consignment_id):
    query = select(ConsignmentChangeHistory).where(
            ConsignmentChangeHistory.is_reverted == False
    )
        
    query = query.where(
        ConsignmentChangeHistory.consignment_id == consignment_id
    ).options(
        joinedload(ConsignmentChangeHistory.consignment),
        joinedload(ConsignmentChangeHistory.changed_by),
        joinedload(ConsignmentChangeHistory.reverted_by)
    ).order_by(ConsignmentChangeHistory.created_at.desc())
    

    return db.execute(query).scalars().first()


def fetch_consignment_history(db, consignment_id, history_id):
    query = select(ConsignmentChangeHistory).where(
        ConsignmentChangeHistory.consignment_id == consignment_id
    ).where(
        ConsignmentChangeHistory.id == history_id
    ).options(
        joinedload(ConsignmentChangeHistory.consignment),
        joinedload(ConsignmentChangeHistory.changed_by),
        joinedload(ConsignmentChangeHistory.reverted_by)
    ) 

    return db.execute(query).scalar_one_or_none()


def updated_fields(consignment, update_consignment_data, db):


    payload = update_consignment_data.model_dump(
        exclude_none=True,
        exclude={"items", "payments", "addenda", "consignment_id"},
    )

    consignment_fields, group_fields, order_item_fields = \
        split_consignment_payload(payload)

    group = consignment.batch_group

    def diff(target, fields, key_for=None):


        out = {}
        if target is None:
            return out
        for field, new_value in fields.items():
            old_value = getattr(target, field, None)
            if new_value == old_value:
                continue
            out[(key_for or {}).get(field, field)] = {
                "old_value": old_value, "new_value": new_value
            }
        return out

    
    group_key_for = {dest: key for key, dest in PAYLOAD_TO_GROUP.items()}


    return (diff(consignment, consignment_fields),
            diff(group, group_fields, key_for=group_key_for),
            order_item_fields)


def new_items_to_add(consignment, update_consignment_data):
    new_items = []
    items_in_updated_data = update_consignment_data.items
    items_in_consignment = consignment.items

    consignment_items_ids = [item.id for item in items_in_consignment]

    for item in items_in_updated_data:
        if item.id not in consignment_items_ids:
            new_items.append(item)

    return new_items

def new_payments_to_add(update_consignment_data):
    new_payments = []
    payments_in_updated_data = update_consignment_data.payments

    for payment in payments_in_updated_data:
        if payment.id is None: 
            new_payments.append(payment)

    return new_payments


def new_addenda_to_add(update_consignment_data):
    return [
        addendum
        for addendum in (update_consignment_data.addenda or [])
        if addendum.id is None
    ]


def payments_belong_to_this_batch(consignment):


    group = getattr(consignment, "batch_group", None)
    if group is None:
        return True

    live = [b for b in group.batches if not b.is_deleted]
    if not live:
        return False


    def rank(sequence):
        return (sequence is None, sequence if sequence is not None else 0)

    lowest = min(rank(batch.batch_sequence) for batch in live)
    return rank(consignment.batch_sequence) == lowest


def delete_missing(present_ids, model, owner_column, owner_id, id_column, db):


    query = select(model).where(
            owner_column == owner_id
    ).where(
        model.is_deleted == False
    )

    if present_ids:
        query = query.where(
            id_column.not_in(present_ids)
        )

    rows_to_delete = db.execute(query).scalars().all()

    for row in rows_to_delete:
        row.is_deleted = True
        row.deleted_at = datetime.now(timezone.utc)

    return rows_to_delete


def item_current_values(item):


    values = dict(serialize_many([item])[0])

    order_item = item.order_item
    if order_item is not None:
        for column in inspect(order_item).mapper.column_attrs:
            
            
            values.setdefault(column.key, getattr(order_item, column.key))


    for internal in ("allocated_quantity", "batch_group_id"):
        values.pop(internal, None)

    return values


SERVER_RESOLVED_ITEM_FIELDS = (
    "ordered_quantity",
    "order_item_id",


    "price_basis",
)


def updated_items(consignment, update_consignment_data, db):
    updated_items_list = []
    items_in_updated_data = update_consignment_data.items
    items_in_consignment = consignment.items

    serialized_dict = {
        item.id: item_current_values(item) for item in items_in_consignment
    }

    for item in items_in_updated_data:
        updation_dict = {}
        consignment_item = None
        item_dict = item.model_dump()
        consignment_item = serialized_dict.get(item_dict["id"])

        
        posted = item.model_fields_set

        if consignment_item is not None:

            for field in list(item_dict.keys()):
                
                
                if field in SERVER_RESOLVED_ITEM_FIELDS and field not in posted:
                    continue


                if field not in consignment_item:
                    continue
                if item_dict[field] != consignment_item[field]:
                
                    updation_dict[field] = {
                        "old_value" : consignment_item[field],
                        "new_value" : item_dict[field]
                    }

        if updation_dict:
            updation_dict["id"] = item_dict["id"]
            updated_items_list.append(updation_dict)

    return updated_items_list


def updated_payments(consignment, update_consignment_data, db):
    updated_payments_list = []
    payments_in_updated_data = update_consignment_data.payments


    payments_in_consignment = (
        consignment.batch_group.payments if consignment.batch_group else []
    )

    serialized_consignment_payments = serialize_many(payments_in_consignment)

    serialized_dict = {payment["id"]: payment for payment in serialized_consignment_payments}

    for payment in payments_in_updated_data:
        updation_dict = {}
        consignment_payment = None

        payment_dict = payment.model_dump()

        if payment_dict["id"] is None:
            continue

        consignment_payment = serialized_dict.get(payment_dict["id"])      

        if consignment_payment is not None:

            for field in list(payment_dict.keys()):
                if payment_dict[field] != consignment_payment[field]:
                
                    updation_dict[field] = {
                        "old_value" : consignment_payment[field],
                        "new_value" : payment_dict[field]
                    }

        if updation_dict:
            updation_dict["id"] = payment_dict["id"]
            updated_payments_list.append(updation_dict)

    return updated_payments_list


def updated_addenda(consignment, update_consignment_data, db):


    updated_addenda_list = []

    stored = serialize_many(
        consignment.batch_group.addenda if consignment.batch_group else []
    )
    stored_by_id = {addendum["id"]: addendum for addendum in stored}

    for addendum in (update_consignment_data.addenda or []):
        posted = addendum.model_dump()

        if posted["id"] is None:
            continue

        current = stored_by_id.get(posted["id"])
        if current is None:
            continue

        updation_dict = {
            field: {"old_value": current[field], "new_value": posted[field]}
            for field in posted
            if posted[field] != current[field]
        }

        if updation_dict:
            updation_dict["id"] = posted["id"]
            updated_addenda_list.append(updation_dict)

    return updated_addenda_list


def apply_group_updates(updation_dict, group, user):


    if group is None:
        return

    assert_group_writable(group, user, [
        key for key, change in updation_dict.items()
        if isinstance(change, dict) and "new_value" in change
    ])

    for key, change in updation_dict.items():
        if not (isinstance(change, dict) and "new_value" in change):
            continue
        target = PAYLOAD_TO_GROUP.get(key, key)
        setattr(group, target, change["new_value"])


def apply_item_updates(updation_dict, item):


    changes = {
        field: change["new_value"]
        for field, change in updation_dict.items()
        if isinstance(change, dict) and "new_value" in change
    }

    line_fields, order_item_fields = split_item_payload(changes)

    for field, value in line_fields.items():
        setattr(item, field, value)

    if order_item_fields:
        order_item = item.order_item
        if order_item is not None:
            for field, value in order_item_fields.items():
                setattr(order_item, field, value)


def apply_updates(updation_dict, consignment):

    for field, change_data in updation_dict.items():


        if not isinstance(change_data, dict) or "new_value" not in change_data:
            continue

        setattr(consignment, field, change_data["new_value"])


def add_in_consignment_change_history(
        updation_dict, 
        new_items_added,
        new_payments_added,
        deleted_items,
        deleted_payments,
        item_updates,
        payment_updates,
        consignment,
        user,
        db,
        group_updates=None,


        new_addenda_added=None,
        deleted_addenda=None,
        addenda_updates=None,
):


    serialized_deleted_items = [item_current_values(item) for item in deleted_items]

    serialized_deleted_payments = serialize_many(deleted_payments)

    updates_history = {
        "fields" : {**(updation_dict or {}), **(group_updates or {})}, 
        "items" : item_updates, 
        "payments" : payment_updates,
        "new_items": new_items_added,
        "new_payments" : new_payments_added,
        "deleted_items" : serialized_deleted_items,
        "deleted_payments" : serialized_deleted_payments,


        "addenda" : addenda_updates or [],
        "new_addenda" : new_addenda_added or [],
        "deleted_addenda" : serialize_many(deleted_addenda or []),
    }

    change_history = ConsignmentChangeHistory(
        consignment_id = consignment.id,
        change_type = "update",
        history = updates_history,
        changed_by_id = user.id,

    )

    db.add(change_history)
    return change_history


def create_eta_object(updation_dict, consignment, user, eta_type):
    eta_revision = EtaRevisionHistory(
        consignment_id = consignment.id,
        eta_type = eta_type,
        previous_eta = updation_dict.get(eta_type, {}).get("old_value"),
        new_eta = updation_dict.get(eta_type, {}).get("new_value"),
        cause_of_revision = updation_dict.get("cause_of_revision", {}).get("new_value"),
        user_id = user.id
    )

    return eta_revision
    
def add_in_eta_revision_history(updation_dict, consignment, user, db):
    if updation_dict.get("eta"):
        eta_revision = create_eta_object(updation_dict, consignment, user, "eta")
        db.add(eta_revision)

    if updation_dict.get("eta_works"):
        eta_revision = create_eta_object(updation_dict, consignment, user, "eta_works")
        db.add(eta_revision)


def add_in_status_change_history(updation_dict, consignment, user, db):
    if updation_dict.get("current_status"):


        effective_date = updation_dict.get("effective_date", {}).get("new_value") or date.today()

        status_change = StatusUpdateHistory(
            consignment_id = consignment.id,
            previous_status = updation_dict.get("current_status", {}).get("old_value"),
            new_status = updation_dict.get("current_status", {}).get("new_value"),
            remarks = updation_dict.get("remarks", {}).get("new_value"),
            effective_date = effective_date,
            user_id = user.id
        )

        db.add(status_change)


def revert(consignment_history, consignment, db, user=None):
    history = consignment_history.history
    fields = history["fields"]
    items_updates = history["items"]
    payments_updates = history["payments"]
    new_items = history["new_items"]
    new_payments = history["new_payments"]
    deleted_items = history["deleted_items"]
    deleted_payments = history["deleted_payments"]


    addenda_updates = history.get("addenda", [])
    new_addenda = history.get("new_addenda", [])
    deleted_addenda = history.get("deleted_addenda", [])


    skipped = dict(revert_local_fields(consignment, fields, user))

    
    add_or_delete(new_items, ConsignmentItem, ConsignmentItem.consignment_id,
                  consignment.id, ConsignmentItem.id, db, delete=True)

    
    add_or_delete(new_payments, Payment, Payment.batch_group_id,
                  consignment.batch_group_id, Payment.id, db, delete=True)

    
    add_or_delete(deleted_items, ConsignmentItem, ConsignmentItem.consignment_id,
                  consignment.id, ConsignmentItem.id, db, delete=False)

    
    add_or_delete(deleted_payments, Payment, Payment.batch_group_id,
                  consignment.batch_group_id, Payment.id, db, delete=False)

    
    add_or_delete(new_addenda, PaymentAddendum, PaymentAddendum.batch_group_id,
                  consignment.batch_group_id, PaymentAddendum.id, db, delete=True)

    add_or_delete(deleted_addenda, PaymentAddendum, PaymentAddendum.batch_group_id,
                  consignment.batch_group_id, PaymentAddendum.id, db, delete=False)

    
    skipped.update(revert_old_values(items_updates, ConsignmentItem,
                                     ConsignmentItem.consignment_id, consignment.id,
                                     ConsignmentItem.id, db))

    
    skipped.update(revert_old_values(payments_updates, Payment,
                                     Payment.batch_group_id, consignment.batch_group_id,
                                     Payment.id, db))

    
    skipped.update(revert_old_values(addenda_updates, PaymentAddendum,
                                     PaymentAddendum.batch_group_id,
                                     consignment.batch_group_id,
                                     PaymentAddendum.id, db))


    return skipped


RETIRED_HISTORY_KEYS = {


    "works": "retired in part 4 - the order's works_branch_id replaced it",
}


def revert_local_fields(consignment, fields, user=None):


    consignment_columns = {c.key for c in inspect(consignment).mapper.column_attrs}
    group = getattr(consignment, "batch_group", None)

    skipped = {}
    unknown = []

    for key, change in fields.items():
        if not (isinstance(change, dict) and "old_value" in change):
            continue

        old_value = change["old_value"]


        if key in PAYLOAD_TO_GROUP and group is not None:
            if frozen_violations(group, user, [key]):
                skipped[key] = frozen_reason(group, user, key)
                continue

        routed = False

        if key in consignment_columns:
            setattr(consignment, key,
                    coerce_value(Consignment, key, old_value))
            routed = True


        if key in PAYLOAD_TO_GROUP and group is not None:
            target = PAYLOAD_TO_GROUP[key]
            setattr(group, target,
                    coerce_value(ConsignmentBatchGroup, target, old_value))
            routed = True

        if key in PAYLOAD_TO_ORDER_ITEM:
            target = PAYLOAD_TO_ORDER_ITEM[key]


            for line in consignment.items:
                if line.is_deleted or line.order_item is None:
                    continue
                setattr(line.order_item, target,
                        coerce_value(ConsignmentOrderItem, target, old_value))
            routed = True

        if key in RETIRED_HISTORY_KEYS:
            skipped[key] = RETIRED_HISTORY_KEYS[key]
            routed = True

        if not routed:
            unknown.append(key)

    if unknown:
        raise ValueError(
            f"Change history for consignment {getattr(consignment, 'id', '?')} "
            f"holds field(s) that belong to no table: {', '.join(sorted(unknown))}. "
            f"Nothing was reverted. If a column was retired, add it to "
            f"RETIRED_HISTORY_KEYS with the reason."
        )

    return skipped


def legacy_payment_consignment_id(group):


    return getattr(group, "founding_consignment_id", None)


def add_or_delete(data, model, owner_column, owner_id, id_column, db, delete = False):


    for data in data:
        data_id = data.get("id")
        if data_id:
            consignment_data = db.execute(
                    select(model).where(
                        owner_column == owner_id
                    ).where(
                        id_column == data_id
                )
            ).scalar_one_or_none()
            if consignment_data:
                if delete:
                    consignment_data.is_deleted = True
                    consignment_data.deleted_at = datetime.now(timezone.utc)
                else:  
                    consignment_data.is_deleted = False
                    consignment_data.deleted_at = None


def revert_old_values(updated_data, model, owner_column, owner_id, id_column, db):


    skipped = {}

    for data in updated_data:
        data_id = data.get("id")
        if not data_id:
            continue


        row = db.execute(
            select(model)
            .where(owner_column == owner_id)
            .where(id_column == data_id)
        ).scalar_one_or_none()

        if row is None:
            continue

        changes = {
            key: change["old_value"]
            for key, change in data.items()
            if isinstance(change, dict) and "old_value" in change  
        }


        if model is not ConsignmentItem:
            for key, old_value in changes.items():
                if key in {c.key for c in inspect(row).mapper.column_attrs}:
                    setattr(row, key, coerce_value(model, key, old_value))
            continue

        retired = {k: v for k, v in changes.items() if k in RETIRED_HISTORY_KEYS}
        routable = {k: v for k, v in changes.items() if k not in retired}


        skipped.update({k: RETIRED_HISTORY_KEYS[k] for k in retired})

        
        line_fields, order_item_fields = split_item_payload(routable)

        for key, old_value in line_fields.items():
            setattr(row, key, coerce_value(ConsignmentItem, key, old_value))

        if order_item_fields:
            order_item = row.order_item
            if order_item is not None:
                for key, old_value in order_item_fields.items():
                    setattr(order_item, key,
                            coerce_value(ConsignmentOrderItem, key, old_value))

    return skipped


def is_closed(consignment):
    return consignment.current_status == Status.ARRIVED_AT_WORKS.value


HARD_FROZEN = frozenset({
    "exchange_rate", "rate_booked_on", "rate_source", "currency",
})


ADMIN_FROZEN = frozenset({
    "supplier_id", "origin", "consignment_type", "incoterm",
    "instrument_number", "payment_instrument", "works_branch_id",
})


FREEZE_EXEMPT_GROUP_COLUMNS = frozenset({"insurance_amount"})


class GroupFrozenError(Exception):


    status_code = 423

    def __init__(self, fields, tier, group=None, batch=None):
        self.fields = sorted(fields)
        self.tier = tier                      
        self.group_id = getattr(group, "id", None)
        self.batch = batch

        named = ", ".join(FROZEN_FIELD_LABELS.get(f, f) for f in self.fields)

        where = ""
        if batch is not None:
            number = consignment_number(batch) or batch.id
            where = f" Batch {number} has arrived at works."

        if tier == "hard":
            why = ("Rates and currency that money has already moved against "
                   "cannot be changed by anyone, including an admin.")
        else:
            why = ("The order's commercial terms are settled once a batch has "
                   "arrived. An admin can still correct them.")

        super().__init__(f"Cannot change {named} on this order.{where} {why}")


FROZEN_FIELD_LABELS = {
    "exchange_rate": "the exchange rate",
    "rate_booked_on": "the rate date",
    "rate_source": "the rate source",
    "currency": "the currency",
    "supplier_id": "the supplier",
    "branch_id": "the works / branch",
    "origin": "the country of origin",
    "consignment_type": "the consignment type",
    "incoterm": "the incoterm",
    "instrument_number": "the instrument number",
    "payment_instrument": "the payment instrument",
}


def freezing_batch(group):


    if group is None:
        return None

    for batch in sorted(group.batches, key=lambda b: b.batch_sequence or 0):
        if not batch.is_deleted and is_closed(batch):
            return batch
    return None


def group_is_frozen(group):


    return freezing_batch(group) is not None


def frozen_columns_for(group, user):


    if not group_is_frozen(group):
        return frozenset()

    if user is not None and getattr(user, "is_admin", False):
        return HARD_FROZEN

    return HARD_FROZEN | ADMIN_FROZEN


def frozen_violations(group, user, payload_keys):


    frozen = frozen_columns_for(group, user)
    if not frozen:
        return []

    return sorted(
        key for key in payload_keys
        if PAYLOAD_TO_GROUP.get(key) in frozen
    )


def frozen_reason(group, user, key):


    column = PAYLOAD_TO_GROUP.get(key)
    label = FROZEN_FIELD_LABELS.get(key, key)
    batch = freezing_batch(group)
    where = ""
    if batch is not None:
        where = f" (batch {consignment_number(batch) or batch.id} has arrived at works)"

    if column in HARD_FROZEN:
        return (f"{label} is settled{where} - money has moved against it and "
                f"nobody, including an admin, can restate it")
    return (f"{label} is settled{where} - an admin can still change it, "
            f"but this revert cannot")


def assert_group_writable(group, user, payload_keys):


    offending = frozen_violations(group, user, payload_keys)
    if not offending:
        return


    hard = [k for k in offending if PAYLOAD_TO_GROUP.get(k) in HARD_FROZEN]
    raise GroupFrozenError(
        hard or offending,
        "hard" if hard else "admin",
        group,
        freezing_batch(group),
    )


def apply_item_master_values(consignment, db):
    codes = {
        line_item_code(item).strip().lower()
        for item in consignment.items
        if not item.is_deleted and line_item_code(item) and line_item_code(item).strip()
    }

    if not codes:
        return

    
    rows = db.execute(
        select(Item)
        .where(Item.is_active == True)
        .where(func.lower(Item.item_code).in_(codes))
    ).scalars().all()

    by_code = {row.item_code.strip().lower(): row for row in rows}

    for item in consignment.items:
        if item.is_deleted or not line_item_code(item) or not line_item_code(item).strip():
            continue

        master = by_code.get(line_item_code(item).strip().lower())

        if master is None:
            continue


        order_item = item.order_item
        if order_item is None:
            continue

        order_item.item_name = master.name

        if master.default_specification:
            order_item.specification = master.default_specification


def recompute_derived(consignment):
    active_items = [item for item in consignment.items if not item.is_deleted]

    foreign_total = Decimal("0")
    for item in active_items:


        rate_per_unit = line_effective_unit_price(item)
        if item.quantity is not None and rate_per_unit is not None:
            foreign_total += item.quantity * rate_per_unit

    consignment.foreign_total = foreign_total


    rate = order_exchange_rate(consignment)
    consignment.pkr_total = (foreign_total * rate) if rate is not None else None

    for item in active_items:
        if item.elc is not None and item.alc is not None:
            variance = item.alc - item.elc
            item.variance_absolute = variance
            item.variance_percentage = (variance / item.elc * 100) if item.elc else None
        else:
            item.variance_absolute = None
            item.variance_percentage = None


def stamp_landed_cost_audit(item, user, stamp_elc, stamp_alc):
    now = datetime.now(timezone.utc)
    if stamp_elc:
        item.elc_updated_by_id = user.id
        item.elc_updated_at = now
    if stamp_alc:
        item.alc_updated_by_id = user.id
        item.alc_updated_at = now


EMPTY_DRAFT_MESSAGE = (
    "Nothing to save yet. Enter at least a supplier, a payment instrument "
    "number, or one item with a name or code."
)


def _has_text(value):
    return value is not None and str(value).strip() != ""


def has_something_to_save(payload):


    if _has_text(payload.get("supplier_id")) or _has_text(payload.get("instrument_number")):
        return True

    for item in (payload.get("items") or []):


        if (_has_text(item.get("item_name"))
                or _has_text(item.get("item_code"))
                or _has_text(item.get("placeholder_name"))
                or _has_text(item.get("item_id"))):
            return True

    return False


GROUP_SHARED_FIELDS = [
    "supplier_id",
    "origin",
    "currency",
    "consignment_type",
    "incoterm",
    "payment_instrument",
    "instrument_number",
    "exchange_rate",
    "rate_booked_on",
    "rate_source",


    "insurance_amount",
]


PAYLOAD_TO_GROUP = {field: field for field in GROUP_SHARED_FIELDS}
PAYLOAD_TO_GROUP["branch_id"] = "works_branch_id"


PAYLOAD_TO_ORDER_ITEM = {
    "requisition_date": "requisition_date",
    "required_date": "required_date",
    "branch_id": "branch_id",
}


RETIRED_PAYLOAD_FIELDS = {


    "works",
}


def new_batch_group(consignment, user, db, group_fields=None):


    group_id = db.execute(
        select(func.nextval("consignment_batch_groups_id_seq"))
    ).scalar()

    consignment.batch_group_id = group_id
    consignment.batch_sequence = 1


    db.add(consignment)
    db.flush()

    group = ConsignmentBatchGroup(
        id=group_id,
        founding_consignment_id=consignment.id,
        batches_ever=1,
        created_by_id=user.id if user is not None else None,
        **(group_fields or {}),
    )

    db.add(group)
    db.flush()

    return group


def claim_batch_sequence(db, group_id):


    new_sequence = db.execute(
        update(ConsignmentBatchGroup)
        .where(ConsignmentBatchGroup.id == group_id)
        .values(batches_ever=ConsignmentBatchGroup.batches_ever + 1)
        .returning(ConsignmentBatchGroup.batches_ever)
    ).scalar_one()


    group = db.get(ConsignmentBatchGroup, group_id)
    if group is not None:
        db.expire(group, ["batches_ever"])

    return new_sequence


def add_batch(db, group, allocations, user):


    sequence = claim_batch_sequence(db, group.id)

    batch = Consignment(
        batch_group_id=group.id,
        batch_sequence=sequence,
        created_by_id=user.id,


        current_status=Status.TT_LC_IN_PROCESS.value,
        record_state="draft",
        is_locked=False,
        is_deleted=False,
    )

    db.add(batch)
    db.flush()

    for allocation in allocations:
        line = ConsignmentItem(
            consignment_id=batch.id,
            order_item_id=allocation["order_item_id"],
            quantity=allocation["quantity"],
        )
        db.add(line)

    db.flush()

    return batch


def sync_group_deleted_state(db, group_id):


    live_batches = db.execute(
        select(func.count(Consignment.id))
        .where(Consignment.batch_group_id == group_id)
        .where(Consignment.is_deleted == False)  # noqa: E712
    ).scalar()

    group = db.get(ConsignmentBatchGroup, group_id)
    if group is None:
        return

    should_be_deleted = not live_batches
    if should_be_deleted != group.is_deleted:
        group.is_deleted = should_be_deleted
        group.deleted_at = datetime.now(timezone.utc) if should_be_deleted else None
        if not should_be_deleted:
            group.deleted_by_id = None


def renumbering_note(group, batches):


    from app.imports.order_view import consignment_number_from

    return {
        "order_number": str(group.founding_consignment_id),
        "batches_ever": group.batches_ever,
        
        
        "siblings_renumbered": group.batches_ever == 2,
        "batches": [
            {
                "consignment_id": b.id,
                "batch_sequence": b.batch_sequence,
                "consignment_number": consignment_number_from(
                    group.founding_consignment_id, group.batches_ever,
                    b.batch_sequence,
                ),


                "previous_consignment_number": (
                    None if b.batch_sequence == group.batches_ever
                    else consignment_number_from(
                        group.founding_consignment_id, group.batches_ever - 1,
                        b.batch_sequence,
                    )
                ),
            }
            for b in sorted(batches, key=lambda x: x.batch_sequence)
        ],
    }


ORDER_ITEM_LINE_FIELDS = [
    "item_id",
    "item_code",
    "item_name",
    "placeholder_name",
    "specification",
    "hs_code",
    "unit_of_measurement",
    "unit_price",


    "price_basis",
    "weight_unit_price",
    "unit_weight",
    "requisition_type",
    "reference_number",
    "job_number",
    "mo_number",
    "description",
]


ORDER_ITEM_HEADER_FIELDS = {
    "branch_id": "branch_id",
    "requisition_date": "requisition_date",
    "required_date": "required_date",
}


def resolve_ordered_quantity(order_item, line, line_payload, group):


    if line_payload is not None and line_payload.get("ordered_quantity") is not None:
        return line_payload["ordered_quantity"]


    line_quantity = line.quantity if line.quantity is not None else Decimal("0")

    if order_item.ordered_quantity is None:
        return line_quantity

    if (getattr(group, "batches_ever", 1) or 1) <= 1:
        return line_quantity

    return None


class NewItemOnLaterBatch(AllocationError):


    status_code = 422

    def __init__(self, item_name, batch_sequence):
        self.item_name = item_name
        self.batch_sequence = batch_sequence
        named = f'"{item_name}"' if item_name else "An unnamed item"
        where = f" (batch {batch_sequence})" if batch_sequence else ""
        super().__init__(
            f"{named} is not one of the items this order bought, and this is "
            f"not the order's first batch{where}. Allocate against an existing "
            f"order line by sending its `order_item_id`, or add the item to the "
            f"order explicitly - posting it here would raise what the order is "
            f"recorded as having bought."
        )


def resolve_order_line(db, item, consignment, line_payload):


    named_id = (line_payload or {}).get("order_item_id") or item.order_item_id

    if named_id is not None:
        order_item = db.get(ConsignmentOrderItem, named_id)
        if order_item is None or order_item.batch_group_id != consignment.batch_group_id:
            raise UnknownOrderLine(named_id)
        return order_item

    if item.order_item is not None:
        return item.order_item


    if (getattr(consignment.batch_group, "batches_ever", 1) or 1) > 1:
        raise NewItemOnLaterBatch(
            line_payload.get("item_name") if line_payload else None,
            getattr(consignment, "batch_sequence", None),
        )

    return ConsignmentOrderItem(batch_group_id=consignment.batch_group_id)


def sync_order_item_from_line(order_item, item, line_payload=None,
                              header_fields=None, group=None):


    for field in ORDER_ITEM_LINE_FIELDS:
        if line_payload is not None and field in line_payload:
            setattr(order_item, field, line_payload[field])

    for target in ORDER_ITEM_HEADER_FIELDS.values():
        if header_fields is not None and target in header_fields:
            setattr(order_item, target, header_fields[target])

    ordered = resolve_ordered_quantity(order_item, item, line_payload, group)
    if ordered is not None:
        order_item.ordered_quantity = ordered

    return order_item


def sync_order_items(consignment, db, payloads=None, header_fields=None):


    group = consignment.batch_group

    with db.no_autoflush:
        for item in consignment.items:
            line_payload = (payloads or {}).get(item)

            order_item = resolve_order_line(db, item, consignment, line_payload)
            if item.order_item is not order_item:
                item.order_item = order_item

            sync_order_item_from_line(
                order_item, item,
                line_payload=line_payload,
                header_fields=header_fields,
                group=group,
            )
