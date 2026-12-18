import logging

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from app.accounts.permissions import CAN_VIEW_IMPORTS
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.database import SessionLocal
from app.imports.helpers import fetch_consignment
from app.imports.models import (
    Consignment, ConsignmentBatchGroup, ConsignmentItem,
)
from app.imports.routes.router import router
from app.imports.serializers import serialize_consignment

logger = logging.getLogger(__name__)


@router.get("/{consignment_id}/batches")
def get_batches(request: Request, consignment_id: int):
    db = SessionLocal()

    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_IMPORTS, db)

        consignment = fetch_consignment(db, consignment_id)
        if consignment is None:
            raise HTTPException(status_code=404, detail="Consignment not found")


        batches = db.execute(
            select(Consignment)
            .where(Consignment.batch_group_id == consignment.batch_group_id)
            .where(Consignment.is_deleted.is_(False))
            .options(
                joinedload(Consignment.batch_group)
                .joinedload(ConsignmentBatchGroup.supplier),
                joinedload(Consignment.batch_group)
                .joinedload(ConsignmentBatchGroup.works_branch),
                joinedload(Consignment.loading_port),
                joinedload(Consignment.delivery_port),
                joinedload(Consignment.clearing_agent),


                selectinload(Consignment.items)
                .selectinload(ConsignmentItem.order_item),
                joinedload(Consignment.batch_group)
                .selectinload(ConsignmentBatchGroup.payments),
                joinedload(Consignment.batch_group)
                .selectinload(ConsignmentBatchGroup.addenda),
                selectinload(Consignment.status_updates),
                selectinload(Consignment.eta_revisions),
                joinedload(Consignment.created_by),
                joinedload(Consignment.deleted_by),
            )
            .order_by(Consignment.batch_sequence, Consignment.id)
        ).unique().scalars().all()

        return {
            "status_code": 200,
            "detail": "Batches fetched",
            "data": [


                serialize_consignment(b, db, include_change_history=False)
                for b in batches
            ],
            "total": len(batches),
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Failed to fetch batches for consignment %s", consignment_id)
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
