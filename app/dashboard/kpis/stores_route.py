import logging
from datetime import date
from typing import Optional

from fastapi import HTTPException, Request

from app.accounts.permissions import CAN_VIEW_INVENTORY_DASHBOARD
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.dashboard.kpis.router import router
from app.dashboard.kpis.stores import blocks
from app.dashboard.kpis.stores import helpers
from app.database import SessionLocal

logger = logging.getLogger(__name__)


@router.get("/stores")
def kpis_stores(request: Request,
                date_from: Optional[date] = None,
                date_to: Optional[date] = None):


    db = SessionLocal()
    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_INVENTORY_DASHBOARD, db)

        if date_from and date_to and date_from > date_to:
            raise HTTPException(status_code=400, detail="date_from cannot be after date_to")

        raw = helpers.gather(db, date_from, date_to)
        return {"status_code": 200, "detail": "KPIs stores fetched",
                "data": blocks.assemble(raw)}

    except HTTPException:
        db.rollback()
        raise
    except Exception:
        logger.exception("Unhandled error in kpis_stores")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()


@router.get("/stores/references")
def kpis_stores_references(request: Request, key: str, scope: str = "GROUP", page: int = 1,
                           page_size: Optional[int] = None, list_search: Optional[str] = None,
                           date_from: Optional[date] = None, date_to: Optional[date] = None):


    from app.dashboard.kpis.stores import card_lists, lists, metrics

    if key not in lists.KEYS and key not in lists.CARD_KEYS:
        raise HTTPException(status_code=400, detail=f"Unknown reference key {key!r}")
    db = SessionLocal()
    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_INVENTORY_DASHBOARD, db)
        if key in lists.CARD_KEYS:
            
            from app.dashboard.inventory import helpers as inv
            codes_by_scope = {"GROUP": [c for c, _n in inv.FACTORY_COLUMNS],
                              **{c: [c] for c, _n in inv.FACTORY_COLUMNS}}
            if scope not in codes_by_scope:
                raise HTTPException(status_code=400, detail=f"Unknown scope {scope!r}")
            _pf, p_to, _kind, q_from = helpers.resolve_window(db, date_from, date_to)
            return {"status_code": 200, "detail": "KPIs stores references fetched",
                    "data": card_lists.page(db, key, codes_by_scope[scope], q_from, p_to,
                                            page, page_size, list_search)}
        raw = helpers.gather(db, date_from, date_to)
        if scope not in metrics.scopes_of(raw):
            raise HTTPException(status_code=400, detail=f"Unknown scope {scope!r}")
        rows = lists.rows_for(raw, key, scope)
        return {"status_code": 200, "detail": "KPIs stores references fetched",
                "data": lists.reference_set(rows, key, page, page_size, list_search)}
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        logger.exception("Unhandled error in kpis_stores_references")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()
