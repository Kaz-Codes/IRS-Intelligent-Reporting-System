from app.imports.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_ADD_IMPORTS, CAN_EDIT_IMPORTS
from app.imports.helpers import fetch_consignment
from app.imports.serializers import serialize_consignment
from app.enums import Incoterm
from datetime import datetime, timezone
import logging
from app.imports.order_view import order_incoterm

logger = logging.getLogger(__name__)


def _send(request, consignment_id, field, label):
    db = SessionLocal()

    try:
        user_payload = authenticate(request)


        user = authorize(user_payload, [CAN_ADD_IMPORTS, CAN_EDIT_IMPORTS], db)

        consignment = fetch_consignment(db, consignment_id)

        if consignment is None:
            raise HTTPException(
                status_code=404,
                detail="Consignment not found"
            )


        if consignment.is_locked:
            raise HTTPException(
                status_code=423,
                detail="This consignment is closed. An admin must reopen it first."
            )


        if order_incoterm(consignment) != Incoterm.FOB.value:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Only FOB consignments can be sent onward — on other "
                    "incoterms the supplier arranges shipping and inland movement."
                )
            )

        setattr(consignment, field, datetime.now(timezone.utc))

        db.commit()
        db.refresh(consignment)

        consignment = fetch_consignment(db, consignment.id)

        return {
            "status_code": 200,
            "detail": f"Consignment sent to {label}",
            "data": serialize_consignment(consignment, db)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.imports.routes.send_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()


@router.post("/{consignment_id}/send-to-logistics")
def send_to_logistics(request: Request, consignment_id: int):
    return _send(request, consignment_id, "sent_to_logistics_at", "Logistics")


@router.post("/{consignment_id}/send-to-trucking")
def send_to_trucking(request: Request, consignment_id: int):
    return _send(request, consignment_id, "sent_to_trucking_at", "Trucking")
