from app.logistics.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_LOGISTICS
from app.logistics.helpers import fetch_consignment
from app.logistics.batch_export import batch_workbook
from app.logistics import batching
from app.export_utils import xlsx_workbook_response
import logging
import re

logger = logging.getLogger(__name__)


@router.get("/{consignment_id}/export")
def export_batch(request: Request, consignment_id: int):
    db = SessionLocal()

    try:
        authorize(authenticate(request), CAN_VIEW_LOGISTICS, db)

        consignment = fetch_consignment(db, consignment_id)
        if consignment is None:
            raise HTTPException(status_code=404, detail="Order not found")

        
        batches_ever = batching.group_batch_counts(db, [consignment.order_group_id]).get(consignment.order_group_id)
        display_no = batching.mo_display(consignment.order_group.mo_no, batches_ever, consignment.batch_no) \
            or f"order-{consignment.id}"

        filename = "logistics_" + re.sub(r"[^A-Za-z0-9._-]+", "_", display_no) + ".xlsx"
        return xlsx_workbook_response(filename, batch_workbook(consignment))

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        logger.exception("Unhandled error in app.logistics.routes.export_batch")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()
