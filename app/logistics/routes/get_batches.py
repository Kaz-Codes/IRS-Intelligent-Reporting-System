import logging

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from app.accounts.permissions import CAN_VIEW_LOGISTICS
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.database import SessionLocal
from app.logistics import batching
from app.logistics.helpers import fetch_consignment
from app.logistics.models import (
    LogisticsConsignment, LogisticsOrderGroup, LogisticsJob,
)
from app.logistics.routes.router import router
from app.logistics.serializers import serialize_consignment

logger = logging.getLogger(__name__)


@router.get("/{consignment_id}/batches")
def get_batches(request: Request, consignment_id: int):
    db = SessionLocal()

    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_LOGISTICS, db)

        consignment = fetch_consignment(db, consignment_id)

        if consignment is None:
            raise HTTPException(status_code=404, detail="Order not found")

        order_group_id = consignment.order_group_id

        batches = db.execute(
            select(LogisticsConsignment)
            .where(LogisticsConsignment.order_group_id == order_group_id)
            .where(LogisticsConsignment.is_deleted == False)  # noqa: E712
            .options(
                joinedload(LogisticsConsignment.order_group)
                    .selectinload(LogisticsOrderGroup.jobs)
                    .selectinload(LogisticsJob.job_items),
                joinedload(LogisticsConsignment.order_group)
                    .joinedload(LogisticsOrderGroup.customer),
                selectinload(LogisticsConsignment.packages),
                selectinload(LogisticsConsignment.containers),
            )
            .order_by(LogisticsConsignment.batch_no)
        ).scalars().unique().all()

        batches_ever = batching.group_batch_count(db, order_group_id)
        lowest_batch_no = batching.lowest_live_batch_no(db, order_group_id)

        return {
            "status_code": 200,
            "detail": "Batches fetched",
            "data": [
                serialize_consignment(
                    b, include_change_history=False,
                    is_founding=(b.batch_no == lowest_batch_no),
                    batches_ever=batches_ever,
                )
                for b in batches
            ],
            "total": len(batches),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        logger.exception("Unhandled error in app.logistics.routes.get_batches")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
