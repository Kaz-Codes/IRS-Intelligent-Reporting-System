from app.imports.routes.router import router
from app.notifications.lifecycle import notify_created
from app.imports.order_view import reference_label
from app.imports.schemas import ConsignmentSchema
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_ADD_IMPORTS
from app.imports.helpers import legacy_payment_consignment_id, has_something_to_save, EMPTY_DRAFT_MESSAGE, create_consignment_item_object, create_consignment_object, create_payment_object, create_addendum_object, stamp_landed_cost_audit, recompute_derived, apply_item_master_values, new_batch_group, sync_order_items, split_consignment_payload, reconcile_allocation, AllocationError

from app.imports.serializers import serialize_consignment
import logging
from app.imports.order_view import order_branch_name, order_supplier_name

logger = logging.getLogger(__name__)

@router.post("/")
def create_consignment(
        consignment_data : ConsignmentSchema, 
        request : Request
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_ADD_IMPORTS, db)


        if not has_something_to_save(
            consignment_data.model_dump(exclude_none=True)
        ):
            raise HTTPException(status_code=422, detail=EMPTY_DRAFT_MESSAGE)


        header_payload = consignment_data.model_dump(
            exclude_none=True, exclude={"items", "payments", "addenda"}
        )
        _header, group_fields, order_item_header = split_consignment_payload(header_payload)

        consignment = create_consignment_object(consignment_data, user)
        consignment_payments = create_payment_object(consignment_data)
        consignment_addenda = create_addendum_object(consignment_data)


        item_pairs = create_consignment_item_object(consignment_data)
        consignment_items = [line for line, _ in item_pairs]
        order_item_payloads = {line: fields for line, fields in item_pairs}


        new_batch_group(consignment, user, db, group_fields=group_fields)


        with db.no_autoflush:
            consignment.items = consignment_items


            group = consignment.batch_group
            for payment in consignment_payments:
                
                payment.consignment_id = legacy_payment_consignment_id(group) or consignment.id
                group.payments.append(payment)


            for addendum in consignment_addenda:
                group.addenda.append(addendum)


            sync_order_items(consignment, db, payloads=order_item_payloads,
                             header_fields=order_item_header)

            
            for item in consignment_items:
                stamp_landed_cost_audit(item, user, item.elc is not None, item.alc is not None)


        apply_item_master_values(consignment, db)


        reconcile_allocation(db, consignment.batch_group_id)

        
        recompute_derived(consignment)


        db.commit()
        db.refresh(consignment)


        notify_created(
            db, "imports", consignment.id,
            reference=reference_label(consignment),
            party=order_supplier_name(consignment) or "unknown supplier",
            branch=order_branch_name(consignment),
        )

        return {
            "status_code":201,
            "detail":"Consignment created",
            "data":serialize_consignment(consignment, db)
        }

    except AllocationError as e:


        db.rollback()
        raise HTTPException(status_code=e.status_code, detail=str(e))

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.imports.routes.create_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
 
