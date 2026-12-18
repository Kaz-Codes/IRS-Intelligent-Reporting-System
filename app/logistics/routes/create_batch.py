import logging

from fastapi import HTTPException, Request
from sqlalchemy import select

from app.accounts.permissions import CAN_ADD_LOGISTICS
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.database import SessionLocal
from app.logistics import batching
from app.logistics.helpers import fetch_consignment, order_reference
from app.logistics.models import LogisticsConsignment, LogisticsOrderGroup
from app.logistics.routes.router import router
from app.logistics.serializers import serialize_consignment
from app.notifications.lifecycle import notify_created

logger = logging.getLogger(__name__)


@router.post("/{consignment_id}/batches")
def create_batch(request: Request, consignment_id: int):
    db = SessionLocal()

    try:
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_ADD_LOGISTICS, db)

        consignment = fetch_consignment(db, consignment_id)

        if consignment is None or consignment.is_deleted:
            raise HTTPException(status_code=404, detail="Order not found")

        order_group_id = consignment.order_group_id


        db.execute(
            select(LogisticsOrderGroup.id)
            .where(LogisticsOrderGroup.id == order_group_id)
            .with_for_update()
        )
        next_sequence = batching.claim_next_batch_sequence(db, order_group_id)

        batch = LogisticsConsignment(
            order_group_id=order_group_id,
            batch_no=next_sequence,
            created_by_id=user.id,
        )
        db.add(batch)
        db.commit()

        batch = fetch_consignment(db, batch.id)

        notify_created(
            db, "logistics", batch.id,
            reference=order_reference(batch),
            party=batch.order_group.customer_name or "unknown customer",
        )

        return {
            "status_code": 201,
            "detail": "Batch created",
            "data": serialize_consignment(
                batch,
                is_founding=batching.is_current_founding(db, batch),
                batches_ever=batching.group_batch_count(db, order_group_id),
            ),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        logger.exception("Unhandled error in app.logistics.routes.create_batch")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
