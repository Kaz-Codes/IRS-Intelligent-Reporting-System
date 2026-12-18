from app.trucking.routes.router import router
from fastapi import Depends
from app.trucking.list_filters import ColumnFilters, column_filters
from fastapi import Request, HTTPException, Query
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_TRUCKING
from app.trucking.helpers import fetch_consignments_page
from app.export_utils import xlsx_workbook_response
from app.trucking.sheet_export import build_sheets
from typing import Optional
import logging

logger = logging.getLogger(__name__)


@router.get("/export")
def export_consignments(
    request : Request,
    include_deleted : Optional[bool] = False,
    movement_type : Optional[list[str]] = Query(None),
    source : Optional[list[str]] = Query(None),
    open_only : Optional[bool] = False,
    pending_only : Optional[bool] = False,
    q : Optional[str] = None,
    
    columns : ColumnFilters = Depends(column_filters),
    ):

    db = SessionLocal()

    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_TRUCKING, db)

        consignments, _ = fetch_consignments_page(
            db, include_deleted, movement_type, source,
            open_only, pending_only, q, page=1, page_size=1_000_000,
            column_filters=columns,
        )


        return xlsx_workbook_response("trucking_jobs.xlsx", build_sheets(consignments))

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.trucking.routes.export_consignments")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
