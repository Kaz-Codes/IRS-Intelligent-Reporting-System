from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_MASTER
from app.database import SessionLocal
from app.masters.helpers import search_items
from app.masters.routes.router import router
from app.masters.serializers import serialize_item_for_entry
from fastapi import Request, HTTPException
from typing import Optional
import logging

logger = logging.getLogger(__name__)


@router.get("/item-search")
def item_search(request: Request,
                q: Optional[str] = None,
                limit: int = 10):
    db = SessionLocal()

    try:
        request_user_data = authenticate(request)
        authorize(request_user_data, CAN_VIEW_MASTER, db)

        
        if limit < 1 or limit > 50:
            limit = 10

        items = search_items(db, q, limit)

        return {
            "status": 200,
            "message": "Items fetched",
            "data": [serialize_item_for_entry(item) for item in items]
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.masters.routes.item_search")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
