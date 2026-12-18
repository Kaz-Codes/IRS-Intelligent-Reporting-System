import logging
from datetime import date
from typing import Optional

from fastapi import HTTPException, Query, Request

from app.accounts.permissions import CAN_VIEW_IMPORTS_DASHBOARD
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.dashboard.kpis.imports import helpers
from app.dashboard.kpis.router import router
from app.database import SessionLocal

logger = logging.getLogger(__name__)


@router.get("/imports")
def kpis_imports(request: Request,
                 date_from: Optional[date] = None,
                 date_to: Optional[date] = None,
                 country: Optional[list[str]] = Query(None),
                 supplier: Optional[list[str]] = Query(None)):


    db = SessionLocal()
    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_IMPORTS_DASHBOARD, db)

        if date_from and date_to and date_from > date_to:
            raise HTTPException(status_code=400, detail="date_from cannot be after date_to")

        data = helpers.gather(db, date_from, date_to, country, supplier)
        return {"status_code": 200, "detail": "KPIs imports fetched", "data": data}

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        logger.exception("Unhandled error in kpis_imports")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()


@router.get("/imports/references")
def kpis_imports_references(request: Request,
                            tab: str,
                            key: str,
                            page: int = 1,
                            page_size: Optional[int] = None,
                            list_search: Optional[str] = None,
                            date_from: Optional[date] = None,
                            date_to: Optional[date] = None,
                            country: Optional[list[str]] = Query(None),
                            supplier: Optional[list[str]] = Query(None)):


    from app.dashboard.kpis.imports import references as refs
    from app.dashboard.period import resolve_period

    if tab not in ("shafts", "all"):
        raise HTTPException(status_code=400, detail="tab must be 'shafts' or 'all'")
    if key not in refs.KEYS:
        raise HTTPException(status_code=400, detail=f"Unknown reference key {key!r}")

    db = SessionLocal()
    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_IMPORTS_DASHBOARD, db)
        p_from, p_to, _kind = resolve_period(date_from, date_to)
        lines = helpers.fetch_lines(db, country, supplier)
        rows = refs.rows_for(lines, tab, key, p_from, p_to, date.today())
        return {"status_code": 200, "detail": "KPIs imports references fetched",
                "data": refs.reference_set(rows, tab, page, page_size, list_search)}
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        logger.exception("Unhandled error in kpis_imports_references")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()
