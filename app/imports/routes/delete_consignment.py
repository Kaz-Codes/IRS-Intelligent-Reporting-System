from app.imports.routes.router import router
from app.notifications.lifecycle import notify_deleted, format_money
from app.imports.order_view import reference_label
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import require_admin
from app.imports.helpers import fetch_consignment, reconcile_allocation, AllocationError, sync_group_deleted_state
from app.imports.serializers import serialize_consignment
from datetime import datetime, timezone
import logging
from app.imports.order_view import order_branch_name, order_supplier_name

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
                detail="Consignment not found"
            )

        consignment.is_deleted = True
        consignment.deleted_by_id = user.id
        consignment.deleted_at = datetime.now(timezone.utc)


        reconcile_allocation(db, consignment.batch_group_id)


        sync_group_deleted_state(db, consignment.batch_group_id)

        db.commit()
        db.refresh(consignment)


        notify_deleted(
            db, "imports", consignment.id,
            reference=reference_label(consignment),
            party=order_supplier_name(consignment) or "unknown supplier",
            value=format_money(consignment.pkr_total),
            deleted_by=user.username,
            branch=order_branch_name(consignment),
        )

        return {
            "status_code":200,
            "detail":"Consignment deleted",
            "data":serialize_consignment(consignment, db)
        }

    except AllocationError as e:


        db.rollback()
        raise HTTPException(status_code=e.status_code, detail=str(e))

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.imports.routes.delete_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
 
