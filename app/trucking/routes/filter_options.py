from fastapi import HTTPException, Request
from sqlalchemy import select

from app.trucking.routes.router import router
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_TRUCKING
from app.trucking.models import TruckingConsignment
from app.enums import MovementType
import logging

logger = logging.getLogger(__name__)


def _stored(db, column):

    return {
        v for (v,) in db.execute(
            select(column)
            .where(TruckingConsignment.is_deleted == False)  # noqa: E712
            .distinct()
        ).all() if v
    }


@router.get("/filter-options")
def filter_options(request: Request):
    db = SessionLocal()

    try:
        authorize(authenticate(request), CAN_VIEW_TRUCKING, db)

        canonical = [m.value for m in MovementType]
        canonical_set = set(canonical)
        stored_types = _stored(db, TruckingConsignment.movement_type)
        ordered = canonical + sorted(stored_types - canonical_set)

        movement_types = [
            {"value": v, "canonical": v in canonical_set} for v in ordered
        ]

        return {
            "status_code": 200,
            "detail": "Filter options fetched",
            "data": {
                "movement_types": movement_types,
                "sources": sorted(_stored(db, TruckingConsignment.source)),
                "transporters": sorted(_stored(db, TruckingConsignment.transporter_name)),
                
                "references": sorted(_stored(db, TruckingConsignment.reference_no)),
                "payment_statuses": sorted(_stored(db, TruckingConsignment.payment_term)),
                
                "route_places": sorted(_stored(db, TruckingConsignment.pickup)
                                       | _stored(db, TruckingConsignment.destination)),
            },
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.trucking.routes.filter_options")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
