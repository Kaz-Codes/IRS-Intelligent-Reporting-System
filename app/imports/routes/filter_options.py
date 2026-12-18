from fastapi import HTTPException, Request
from sqlalchemy import select

from app.imports.routes.router import router
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_IMPORTS
from app.imports.models import (
    Consignment, ConsignmentBatchGroup, ConsignmentItem, ConsignmentOrderItem,
)
from app.masters.models import Branch, Supplier
from app.enums import Status
import logging

logger = logging.getLogger(__name__)


@router.get("/filter-options")
def filter_options(request: Request):
    db = SessionLocal()

    try:
        authorize(authenticate(request), CAN_VIEW_IMPORTS, db)

        
        stored_statuses = {
            s for (s,) in db.execute(
                select(Consignment.current_status)
                .where(Consignment.is_deleted == False)  # noqa: E712
                .distinct()
            ).all() if s
        }

        canonical = [s.value for s in Status]
        canonical_set = set(canonical)


        ordered = canonical + sorted(stored_statuses - canonical_set)

        statuses = [
            {"value": s, "canonical": s in canonical_set}
            for s in ordered
        ]

        branches = [
            {"id": bid, "name": name}
            for bid, name in db.execute(
                select(Branch.id, Branch.name)
                .where(Branch.consignment_groups.any(ConsignmentBatchGroup.is_deleted == False))  # noqa: E712
                .order_by(Branch.name)
            ).all()
        ]

        suppliers = [
            {"id": sid, "name": name}
            for sid, name in db.execute(
                select(Supplier.id, Supplier.name)
                .where(Supplier.consignment_groups.any(ConsignmentBatchGroup.is_deleted == False))  # noqa: E712
                .order_by(Supplier.name)
            ).all()
        ]


        requisition_types = sorted(
            r for (r,) in db.execute(
                select(ConsignmentOrderItem.requisition_type)
                .join(ConsignmentItem,
                      ConsignmentItem.order_item_id == ConsignmentOrderItem.id)
                .where(ConsignmentItem.is_deleted == False)  # noqa: E712
                .distinct()
            ).all() if r
        )

        return {
            "status_code": 200,
            "detail": "Filter options fetched",
            "data": {
                "statuses": statuses,
                "branches": branches,
                "suppliers": suppliers,
                "requisition_types": requisition_types,
            },
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.imports.routes.filter_options")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
