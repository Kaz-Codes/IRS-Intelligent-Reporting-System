import logging

from fastapi import HTTPException, Request
from sqlalchemy import select

from app.accounts.permissions import CAN_ADD_IMPORTS
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.database import SessionLocal
from app.imports.helpers import (
    AllocationError, OrderLineHasNoQuantity, UnknownOrderLine,
    add_batch, fetch_consignment, recompute_derived, reconcile_allocation,
    renumbering_note,
)
from app.imports.models import ConsignmentOrderItem
from app.imports.routes.router import router
from app.imports.schemas import CreateBatchSchema
from app.imports.serializers import serialize_consignment

logger = logging.getLogger(__name__)


def order_lines_by_id(group_id, ids):


    return (
        select(ConsignmentOrderItem)
        .where(ConsignmentOrderItem.batch_group_id == group_id)
        .where(ConsignmentOrderItem.id.in_(ids))
        .where(ConsignmentOrderItem.is_deleted == False)  # noqa: E712
    )


@router.post("/{consignment_id}/batches")
def create_batch(
        batch_data: CreateBatchSchema,
        request: Request,
        consignment_id: int,
    ):

    db = SessionLocal()

    try:
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_ADD_IMPORTS, db)

        consignment = fetch_consignment(db, consignment_id)

        if consignment is None or consignment.is_deleted:
            raise HTTPException(status_code=404, detail="Consignment not found")

        group = consignment.batch_group

        if group is None or group.is_deleted:
            raise HTTPException(
                status_code=404,
                detail="This consignment has no order to add a batch to.",
            )


        requested_ids = [a.order_item_id for a in batch_data.allocations]

        order_lines = {
            row.id: row
            for row in db.execute(
                order_lines_by_id(group.id, requested_ids)
            ).scalars().all()
        }

        unknown = [i for i in requested_ids if i not in order_lines]
        if unknown:
            raise UnknownOrderLine(unknown[0])


        no_quantity = [
            (row.id, row.item_name)
            for row in (order_lines[i] for i in requested_ids)
            if not row.ordered_quantity
        ]
        if no_quantity:
            raise OrderLineHasNoQuantity(no_quantity)


        if len(set(requested_ids)) != len(requested_ids):
            raise HTTPException(
                status_code=422,
                detail=("The same item appears twice in this batch. Combine "
                        "them into one line with the total quantity."),
            )

        batch = add_batch(
            db, group,
            [{"order_item_id": a.order_item_id, "quantity": a.quantity}
             for a in batch_data.allocations],
            user,
        )


        reconcile_allocation(db, group.id)


        recompute_derived(batch)

        db.commit()
        db.refresh(batch)
        db.refresh(group)

        return {
            "status_code": 201,
            "detail": "Batch created",
            "data": {
                "batch": serialize_consignment(batch, db),


                "numbering": renumbering_note(
                    group,
                    [b for b in group.batches if not b.is_deleted],
                ),
            },
        }

    except AllocationError as e:
        db.rollback()
        raise HTTPException(status_code=e.status_code, detail=str(e))

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        logger.exception("Unhandled error in app.imports.routes.create_batch")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
