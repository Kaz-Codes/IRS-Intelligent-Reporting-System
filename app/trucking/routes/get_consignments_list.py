from app.trucking.routes.router import router
from fastapi import Depends
from app.trucking.list_filters import ColumnFilters, column_filters
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_TRUCKING
from app.trucking.helpers import fetch_consignments_page
from app.trucking.serializers import serialize_consignment
from typing import Optional
from fastapi import Query
import logging

logger = logging.getLogger(__name__)

@router.get("/")
def get_consignments_list(
    request : Request,
    page : int = 1,
    page_size : int = 20,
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


        user = authorize(user_payload, CAN_VIEW_TRUCKING, db)

        
        if page < 1:
            page = 1

        if page_size < 1 or page_size > 100:
            page_size = 20

        consignments, total = fetch_consignments_page(
            db, include_deleted, movement_type, source,
            open_only, pending_only, q, page, page_size,
            column_filters=columns,
        )


        serialized_consignments = [
            serialize_consignment(consignment, include_change_history=False)
            for consignment in consignments
        ]

        return {
            "status_code":200,
            "detail":"Trucking trips fetched",
            "data":serialized_consignments,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size if total else 0
            }
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.trucking.routes.get_consignments_list")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
