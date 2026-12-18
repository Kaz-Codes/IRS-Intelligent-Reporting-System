from app.trucking.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_ADD_TRUCKING, CAN_EDIT_TRUCKING
from app.trucking.helpers import fetch_consignment, submission_errors, is_closed
from app.trucking.serializers import serialize_consignment
import logging

logger = logging.getLogger(__name__)


@router.post("/{consignment_id}/submit")
def submit_consignment(
        request : Request,
        consignment_id : int
    ):

    db = SessionLocal()

    try:

        user_payload = authenticate(request)

        user = authorize(user_payload, [CAN_ADD_TRUCKING, CAN_EDIT_TRUCKING], db)

        consignment = fetch_consignment(db, consignment_id)

        if consignment is None:
            raise HTTPException(
                status_code=404,
                detail="Trucking trip not found"
            )

        if consignment.is_locked:
            raise HTTPException(
                status_code=423,
                detail="This trucking trip is closed. An admin must reopen it first."
            )

        errors = submission_errors(consignment)

        if errors:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "This trucking trip cannot be submitted yet.",
                    "errors": errors
                }
            )

        consignment.record_state = "submitted"

        if is_closed(consignment):
            consignment.is_locked = True

        db.commit()
        db.refresh(consignment)

        consignment = fetch_consignment(db, consignment.id)

        return {
            "status_code":200,
            "detail":"Trucking trip submitted",
            "data":serialize_consignment(consignment)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.trucking.routes.submit_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
