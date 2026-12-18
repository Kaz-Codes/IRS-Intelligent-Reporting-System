from app.trucking.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_TRUCKING
from app.trucking.helpers import fetch_consignment
from app.trucking.sheet_export import build_sheets
from app.export_utils import xlsx_workbook_response
import logging
import re

logger = logging.getLogger(__name__)


@router.get("/{consignment_id}/export")
def export_job(request: Request, consignment_id: int):
    db = SessionLocal()

    try:
        authorize(authenticate(request), CAN_VIEW_TRUCKING, db)

        job = fetch_consignment(db, consignment_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Trucking trip not found")

        name = job.reference_no or f"trip-{job.id}"
        filename = "trucking_" + re.sub(r"[^A-Za-z0-9._-]+", "_", name) + ".xlsx"
        return xlsx_workbook_response(filename, build_sheets([job]))

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        logger.exception("Unhandled error in app.trucking.routes.export_job")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()
