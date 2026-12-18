from typing import Optional

from fastapi import HTTPException, Query, Request

from app.reports.routes.router import router
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.reports.helpers import selected_types, build_options
from app.accounts.permissions import CAN_MAKE_REPORTS
import logging

logger = logging.getLogger(__name__)


@router.get("/options")
def reports_options(
    request: Request,
    types: Optional[list[str]] = Query(None),
):
    db = SessionLocal()
    try:
        authorize(authenticate(request), CAN_MAKE_REPORTS, db)

        options = build_options(db, selected_types(types))

        return {
            "status_code": 200,
            "detail": "Report options fetched",
            "data": options,
        }

    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        logger.exception("Unhandled error in app.reports.routes.report_options")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()
