from app.logistics.routes.router import router
from fastapi import Depends
from app.logistics.list_filters import ColumnFilters, column_filters
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_LOGISTICS
from app.logistics.helpers import fetch_consignments_page
from app.logistics import batching
from app.logistics.serializers import serialize_consignment
from typing import Optional
from datetime import date
from fastapi import Query
import logging

logger = logging.getLogger(__name__)

@router.get("/")
def get_consignments_list(
    request : Request,
    page : int = 1,
    page_size : int = 20,
    include_deleted : Optional[bool] = False,
    status : Optional[list[str]] = Query(None),
    order_type : Optional[list[str]] = Query(None),
    customer : Optional[list[str]] = Query(None),


    job_number : Optional[list[str]] = Query(None),
    
    component_detail : Optional[list[str]] = Query(None),
    
    columns : ColumnFilters = Depends(column_filters),
    gate_out_from : Optional[date] = None,
    gate_out_to : Optional[date] = None,
    q : Optional[str] = None,
    
    
    job_kind : Optional[str] = "standard"
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_VIEW_LOGISTICS, db)

        
        if page < 1:
            page = 1

        if page_size < 1 or page_size > 100:
            page_size = 20

        consignments, total = fetch_consignments_page(
            db, include_deleted, status, order_type, customer,
            gate_out_from, gate_out_to, q, page, page_size,
            None if job_kind == "all" else job_kind,
            job_number=job_number, component_detail=component_detail,
            column_filters=columns,
        )


        group_ids = [consignment.order_group_id for consignment in consignments]
        batches_ever_map = batching.group_batch_counts(db, group_ids)
        lowest_batch_no_map = batching.lowest_live_batch_nos(db, group_ids)

        serialized_consignments = [
            serialize_consignment(
                consignment, include_change_history=False,
                batches_ever=batches_ever_map.get(consignment.order_group_id),
                is_founding=(consignment.batch_no == lowest_batch_no_map.get(consignment.order_group_id)),
            )
            for consignment in consignments
        ]

        return {
            "status_code":200,
            "detail":"Orders fetched",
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
        logger.exception("Unhandled error in app.logistics.routes.get_consignments_list")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
