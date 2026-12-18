from fastapi import HTTPException, Request
from sqlalchemy import select, func

from app.logistics.routes.router import router
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_LOGISTICS
from app.logistics.models import LogisticsConsignment, LogisticsOrderGroup, LogisticsJob
from app.enums import LogisticsStatus, OrderType
import logging

logger = logging.getLogger(__name__)


def _stored(db, column):


    return {
        v for (v,) in db.execute(
            select(column)
            .where(LogisticsConsignment.is_deleted == False)  # noqa: E712
            .distinct()
        ).all() if v
    }


def _stored_group(db, column):


    return {
        v for (v,) in db.execute(
            select(column)
            .where(LogisticsOrderGroup.is_deleted == False)  # noqa: E712
            .distinct()
        ).all() if v
    }


def _stored_job(db, column):


    return {
        v for (v,) in db.execute(
            select(column)
            .join(
                LogisticsOrderGroup,
                LogisticsJob.order_group_id == LogisticsOrderGroup.id,
            )
            .where(LogisticsOrderGroup.is_deleted == False)  # noqa: E712
            .where(LogisticsJob.is_deleted == False)  # noqa: E712
            .distinct()
        ).all() if v
    }


def _with_canonical(stored, enum_cls):


    canonical = [e.value for e in enum_cls]
    canonical_set = set(canonical)
    ordered = canonical + sorted(stored - canonical_set)
    return [{"value": v, "canonical": v in canonical_set} for v in ordered]


@router.get("/filter-options")
def filter_options(request: Request):
    db = SessionLocal()

    try:
        authorize(authenticate(request), CAN_VIEW_LOGISTICS, db)

        statuses = _with_canonical(
            _stored(db, LogisticsConsignment.current_status), LogisticsStatus
        )
        order_types = _with_canonical(
            _stored_group(db, LogisticsOrderGroup.order_type), OrderType
        )

        customers = sorted(_stored_group(db, LogisticsOrderGroup.customer_name))
        departments = sorted(_stored_group(db, LogisticsOrderGroup.department))
        job_numbers = sorted(_stored_job(db, LogisticsJob.job_no))
        component_details = sorted(_stored_job(db, LogisticsJob.component_detail))
        
        shipment_modes = sorted(_stored_group(db, LogisticsOrderGroup.shipment_mode))
        mo_nos = sorted(_stored_group(db, LogisticsOrderGroup.mo_no))
        incoterms = sorted(_stored_group(db, LogisticsOrderGroup.incoterm))
        batch_nos = sorted(_stored(db, LogisticsConsignment.batch_no))
        works = sorted({
            w for (w,) in db.execute(
                select(func.unnest(LogisticsConsignment.packing_works))
                .where(LogisticsConsignment.is_deleted == False)  # noqa: E712
                .distinct()
            ).all() if w
        })

        return {
            "status_code": 200,
            "detail": "Filter options fetched",
            "data": {
                "statuses": statuses,
                "order_types": order_types,
                "customers": customers,
                "departments": departments,
                
                "job_numbers": job_numbers,
                "component_details": component_details,
                "shipment_modes": shipment_modes,
                "mo_nos": mo_nos,
                "incoterms": incoterms,
                "batch_nos": batch_nos,
                "works": works,
            },
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.logistics.routes.filter_options")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
