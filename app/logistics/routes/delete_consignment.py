from app.logistics.routes.router import router
from app.logistics import packing_progress
from app.notifications.lifecycle import notify_deleted, format_money
from app.logistics.helpers import order_reference
from app.dashboard.logistics.calculations import total_logistics_cost
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import require_admin
from app.logistics.helpers import fetch_consignment
from app.logistics import batching
from app.logistics.serializers import serialize_consignment
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)

@router.delete("/{consignment_id}")
def delete_consignment(
        request : Request,
        consignment_id : int
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = require_admin(user_payload, db)

        consignment = fetch_consignment(db, consignment_id)

        if consignment is None:
            raise HTTPException(
                status_code=404,
                detail="Order not found"
            )


        consignment.is_deleted = True
        consignment.deleted_by_id = user.id
        consignment.deleted_at = datetime.now(timezone.utc)


        batching.sync_group_deleted_state(db, consignment.order_group_id)

        
        packing_progress.recompute(db, consignment.order_group_id)

        db.commit()
        db.refresh(consignment)


        notify_deleted(
            db, "logistics", consignment.id,
            reference=order_reference(consignment),
            party=consignment.order_group.customer_name or "unknown customer",
            value=format_money(total_logistics_cost(consignment)),
            deleted_by=user.username,
        )

        consignment = fetch_consignment(db, consignment.id)
        is_founding = batching.is_current_founding(db, consignment)
        batches_ever = batching.group_batch_count(db, consignment.order_group_id)

        return {
            "status_code":200,
            "detail":"Order deleted",
            "data":serialize_consignment(consignment, batches_ever=batches_ever, is_founding=is_founding)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.logistics.routes.delete_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
