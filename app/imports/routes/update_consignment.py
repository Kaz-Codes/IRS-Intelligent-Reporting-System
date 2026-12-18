from app.imports.routes.router import router
from app.imports.schemas import ConsignmentSchema
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_EDIT_IMPORTS
from app.imports.helpers import assert_group_writable, GroupFrozenError, SERVER_RESOLVED_ITEM_FIELDS, legacy_payment_consignment_id, payments_belong_to_this_batch, updated_fields, updated_payments, updated_addenda, updated_items, new_items_to_add, new_payments_to_add, new_addenda_to_add, apply_updates, add_in_consignment_change_history,add_in_eta_revision_history, add_in_status_change_history, delete_missing, stamp_landed_cost_audit, recompute_derived, apply_item_master_values, sync_order_items, split_item_payload, apply_item_updates, apply_group_updates, reconcile_allocation, AllocationError

from app.imports.helpers import (
    fetch_consignment, is_closed, CLOSED_STATUS_VALUE,
    item_current_values,
)
from app.imports.models import ConsignmentItem, Payment, PaymentAddendum
from app.imports.serializers import serialize_consignment, serialize_many
from app.notifications.emit import emit
from app.notifications.lifecycle import notify_status_changed, notify_completed
from datetime import date
import logging
from app.imports.order_view import (
    order_branch_name, order_supplier_name, reference_label,
)

logger = logging.getLogger(__name__)


MAJOR_ETA_SLIP_DAYS = 7


def _as_date(value):

    if isinstance(value, date):
        return value

    if isinstance(value, str) and value.strip():
        return date.fromisoformat(value.strip()[:10])

    return None


def _notify_major_eta_slip(db, updation_dict, consignment):


    try:
        change = updation_dict.get("eta")

        if not change:
            return

        old_eta = _as_date(change.get("old_value"))
        new_eta = _as_date(change.get("new_value"))

        
        if old_eta is None or new_eta is None:
            return

        slip_days = (new_eta - old_eta).days

        if slip_days <= MAJOR_ETA_SLIP_DAYS:
            return

        emit(
            db,
            "imports.eta_slipped_major",
            payload={
                
                "consignment_no": reference_label(consignment),
                "supplier": order_supplier_name(consignment) or "unknown supplier",
                "old_eta": old_eta.isoformat(),
                "new_eta": new_eta.isoformat(),
                "slip_days": slip_days,
            },
            entity_type="consignment",
            entity_id=consignment.id,
            
            
            branch=order_branch_name(consignment),


            dedupe_key=f"imports.eta_slipped_major:{consignment.id}:{new_eta.isoformat()}",
        )

    except Exception:
        logger.exception(
            "Could not raise the ETA-slip notification for consignment %s — "
            "swallowed; the update itself is already committed",
            getattr(consignment, "id", None),
        )


def _notify_status_lifecycle(db, updation_dict, consignment):
    try:
        change = updation_dict.get("current_status")

        if not change:
            return

        old_status = change.get("old_value")
        new_status = change.get("new_value")

        if not new_status or old_status == new_status:
            return

        reference = reference_label(consignment)
        branch = order_branch_name(consignment)

        if new_status == CLOSED_STATUS_VALUE:
            notify_completed(
                db, "imports", consignment.id,
                reference=reference,
                party=order_supplier_name(consignment) or "unknown supplier",
                status=new_status,
                branch=branch,
            )
            return

        notify_status_changed(
            db, "imports", consignment.id,
            reference=reference,
            old_status=old_status,
            new_status=new_status,
            branch=branch,
        )

    except Exception:
        logger.exception(
            "Could not raise the lifecycle notification for consignment %s — "
            "swallowed; the update itself is already committed",
            getattr(consignment, "id", None),
        )


def posted_item_payloads(consignment, consignment_data):


    by_id = {item.id: item for item in consignment.items if item.id is not None}

    payloads = {}
    for schema in consignment_data.items:
        item = by_id.get(schema.id)
        if item is None:
            continue
        posted = schema.model_fields_set
        dumped = {
            key: value for key, value in schema.model_dump().items()
            if key not in SERVER_RESOLVED_ITEM_FIELDS or key in posted
        }
        _line_fields, order_item_fields = split_item_payload(dumped)
        payloads[item] = order_item_fields

    return payloads


@router.put("/{consignment_id}")
def update_consignment(
        consignment_data : ConsignmentSchema, 
        request : Request,
        consignment_id : int
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_EDIT_IMPORTS, db)

        consignment = fetch_consignment(db, consignment_id)

        if consignment is None:
            raise HTTPException(
                status_code=404,
                detail="Consignment not found"
            )


        if consignment.is_locked:
            raise HTTPException(
                status_code=423,
                detail="This consignment is closed. An admin must reopen it before it can be edited."
            )


        updation_dict, group_updates, order_item_header = updated_fields(
            consignment, consignment_data, db
        )
        new_items = new_items_to_add(consignment, consignment_data)
        item_updates = updated_items(consignment, consignment_data, db)


        payments_editable = payments_belong_to_this_batch(consignment)

        new_payments = new_payments_to_add(consignment_data) if payments_editable else []
        payment_updates = (
            updated_payments(consignment, consignment_data, db) if payments_editable else []
        )


        new_addenda = new_addenda_to_add(consignment_data) if payments_editable else []
        addenda_updates = (
            updated_addenda(consignment, consignment_data, db) if payments_editable else []
        )


        present_item_ids = [
            item.id
            for item in consignment_data.items
            if item.id is not None
        ]


        posted_payments = list(consignment_data.payments) if payments_editable else []

        present_payment_ids = [
            payment.id
            for payment in posted_payments
            if payment.id is not None
        ]

        posted_addenda = list(consignment_data.addenda or []) if payments_editable else []

        present_addendum_ids = [
            addendum.id
            for addendum in posted_addenda
            if addendum.id is not None
        ]

        deleted_items = delete_missing(present_item_ids, ConsignmentItem,
                                       ConsignmentItem.consignment_id, consignment.id,
                                       ConsignmentItem.id, db)


        deleted_payments = (
            delete_missing(present_payment_ids, Payment,
                           Payment.batch_group_id, consignment.batch_group_id,
                           Payment.id, db)
            if payments_editable else []
        )
        
        
        deleted_addenda = (
            delete_missing(present_addendum_ids, PaymentAddendum,
                           PaymentAddendum.batch_group_id, consignment.batch_group_id,
                           PaymentAddendum.id, db)
            if payments_editable else []
        )


        created_items = []
        new_item_payloads = {}
        for item_schema in new_items:
            line_fields, order_item_fields = split_item_payload(item_schema.model_dump())
            item = ConsignmentItem(**line_fields)
            consignment.items.append(item)
            created_items.append(item)
            new_item_payloads[item] = order_item_fields
            
            stamp_landed_cost_audit(item, user, item.elc is not None, item.alc is not None)


        sync_order_items(consignment, db, payloads=new_item_payloads,
                         header_fields=order_item_header)

        created_payments = []
        for payment_schema in new_payments:
            payment_dict = payment_schema.model_dump()
            payment = Payment(**payment_dict)
            
            payment.consignment_id = (
                legacy_payment_consignment_id(consignment.batch_group)
                or consignment.id
            )
            consignment.batch_group.payments.append(payment)
            created_payments.append(payment)

        created_addenda = []
        for addendum_schema in new_addenda:
            addendum = PaymentAddendum(**addendum_schema.model_dump())
            
            
            consignment.batch_group.addenda.append(addendum)
            created_addenda.append(addendum)

        db.flush()


        add_in_consignment_change_history(
            updation_dict, [item_current_values(i) for i in created_items],
            serialize_many(created_payments), deleted_items, deleted_payments,
            item_updates, payment_updates, consignment, user, db,
            group_updates=group_updates,
            
            
            new_addenda_added=serialize_many(created_addenda),
            deleted_addenda=deleted_addenda,
            addenda_updates=addenda_updates,
        )

        add_in_eta_revision_history(updation_dict, consignment, user, db)
        add_in_status_change_history(updation_dict, consignment, user, db)


        apply_updates(updation_dict, consignment)
        if group_updates and consignment.batch_group is not None:
            apply_group_updates(group_updates, consignment.batch_group, user)


        if is_closed(consignment):
            consignment.is_locked = True

        consignment_items_map = {item.id : item for item in consignment.items}

        consignment_payments_map = {
            payment.id: payment
            for payment in (consignment.batch_group.payments if consignment.batch_group else [])
        }


        for updated_item in item_updates:
            item_id = updated_item.get("id")
            old_item = consignment_items_map.get(item_id)
            if old_item:
                apply_item_updates(updated_item, old_item)
                
                if "elc" in updated_item or "alc" in updated_item:
                    stamp_landed_cost_audit(old_item, user, "elc" in updated_item, "alc" in updated_item)

        for updated_payment in payment_updates:
            payment_id = updated_payment.get("id")
            old_payment = consignment_payments_map.get(payment_id)
            if old_payment:
                apply_updates(updated_payment, old_payment)

        consignment_addenda_map = {
            addendum.id: addendum
            for addendum in (consignment.batch_group.addenda if consignment.batch_group else [])
        }

        for updated_addendum in addenda_updates:
            old_addendum = consignment_addenda_map.get(updated_addendum.get("id"))
            if old_addendum:
                apply_updates(updated_addendum, old_addendum)


        apply_item_master_values(consignment, db)


        sync_order_items(consignment, db, payloads=posted_item_payloads(
            consignment, consignment_data), header_fields=order_item_header)


        reconcile_allocation(db, consignment.batch_group_id)


        recompute_derived(consignment)

        db.commit()
        db.refresh(consignment)


        _notify_major_eta_slip(db, updation_dict, consignment)
        _notify_status_lifecycle(db, updation_dict, consignment)

        return {
            "status_code":200,
            "detail":"Consignment updated",
            "data":serialize_consignment(consignment, db)
        }

    except GroupFrozenError as e:


        db.rollback()
        raise HTTPException(
            status_code=e.status_code,
            detail=str(e),
            headers=None,
        )

    except AllocationError as e:


        db.rollback()
        raise HTTPException(status_code=e.status_code, detail=str(e))

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.imports.routes.update_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
 
