from app.imports.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import require_admin
from app.imports.helpers import fetch_consignment, reconcile_allocation, AllocationError, sync_group_deleted_state
from app.imports.serializers import serialize_consignment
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
                detail="Consignment not found"
            )

        consignment.is_deleted = False
        consignment.deleted_by_id = None
        consignment.deleted_at = None


        sync_group_deleted_state(db, consignment.batch_group_id)

        reconcile_allocation(db, consignment.batch_group_id)

        db.commit()
        db.refresh(consignment)

        return {
            "status_code":200,
            "detail":"Consignment reverted",
            "data":serialize_consignment(consignment, db)
        }

    except AllocationError as e:
        
        
        db.rollback()
        raise HTTPException(status_code=e.status_code, detail=str(e))

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.imports.routes.undo_delete")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
 
