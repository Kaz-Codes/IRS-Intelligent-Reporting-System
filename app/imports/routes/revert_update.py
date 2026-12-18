from app.imports.routes.router import router
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_EDIT_IMPORTS
from app.imports.helpers import fetch_consignment, fetch_consignment_history, fetch_latest_consignment_history, revert, recompute_derived, RETIRED_HISTORY_KEYS, reconcile_allocation, AllocationError
from app.imports.serializers import serialize_consignment
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)

@router.put("/revert-update/{consignment_id}/{change_history_id}")
def revert_update(
        consignment_id : int,
        change_history_id : int, 
        request : Request
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = authorize(user_payload, CAN_EDIT_IMPORTS, db)

        consignment = fetch_consignment(db, consignment_id)

        if not consignment:
            raise HTTPException(
                status_code=404,
                detail="Consignment not found"
            )

        consignment_history = fetch_consignment_history(db, consignment.id, change_history_id)
        latest_consignment_history = fetch_latest_consignment_history(db, consignment.id)

        if not consignment_history or not latest_consignment_history:
            raise HTTPException(
                status_code=404,
                detail="Consignment history not found"
            )


        if consignment_history.is_reverted:
            raise HTTPException(
                status_code=200,
                detail="Changes have already been reverted"
            )
        
        if consignment_history.id != latest_consignment_history.id:
            raise HTTPException(
                status_code=400,
                detail="Revert latest changes first"
            )                     

        
        consignment_history.is_reverted = True
        consignment_history.reverted_by_id = user.id
        consignment_history.reverted_at = datetime.now(timezone.utc)


        skipped = revert(consignment_history, consignment, db, user)


        reconcile_allocation(db, consignment.batch_group_id)


        recompute_derived(consignment)

        db.commit()
        db.refresh(consignment)


        detail = "Consignment reverted"
        if skipped:


            reasons = "; ".join(
                f"{key} ({reason})" for key, reason in sorted(skipped.items())
            )
            detail = (
                f"Consignment reverted, except: {reasons}. "
                f"Everything else was restored."
            )

        return {
            "status_code":200,
            "detail":detail,
            "data":serialize_consignment(consignment, db),


            "skipped_fields":sorted(skipped),
            "skipped_detail":skipped,
        }

    except AllocationError as e:


        db.rollback()
        raise HTTPException(
            status_code=e.status_code,
            detail=(f"This change cannot be undone: {e} Adjust the batches "
                    f"that hold this quantity first."),
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.imports.routes.revert_update")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
 
