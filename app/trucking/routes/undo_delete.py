from app.trucking.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import require_admin
from app.trucking.helpers import fetch_consignment
from app.trucking.helpers import relink_all_vehicles, restore_all_invoices
from app.trucking.serializers import serialize_consignment
import logging

logger = logging.getLogger(__name__)

@router.post("/undo-delete/{consignment_id}")
def undo_delete(
        consignment_id : int,
        request : Request
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = require_admin(user_payload, db)

        consignment = fetch_consignment(db, consignment_id)

        if not consignment:
            raise HTTPException(
                status_code=404,
                detail="Trucking trip not found"
            )

        if not consignment.is_deleted:
            raise HTTPException(
                status_code=400,
                detail="Trucking trip is not deleted"
            )


        deleted_at = consignment.deleted_at

        consignment.is_deleted = False
        consignment.deleted_by_id = None
        consignment.deleted_at = None

        if deleted_at is not None:
            relink_all_vehicles(db, consignment, deleted_at)


            restore_all_invoices(db, consignment, deleted_at)

        db.commit()
        db.refresh(consignment)

        consignment = fetch_consignment(db, consignment.id)

        return {
            "status_code":200,
            "detail":"Trucking trip restored",
            "data":serialize_consignment(consignment)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.trucking.routes.undo_delete")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
