from app.trucking.routes.router import router
from app.notifications.lifecycle import notify_deleted, format_money
from app.trucking.helpers import job_reference
from fastapi import Request, HTTPException
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import require_admin
from app.trucking.helpers import (fetch_consignment, unlink_all_vehicles,
                                  delete_all_invoices)
from app.trucking.serializers import serialize_consignment
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)

@router.delete("/{consignment_id}")
def delete_consignment(
        request : Request,
        consignment_id : int
    ):

    db = SessionLocal()

    try:

        
        user_payload = authenticate(request)


        user = require_admin(user_payload, db)

        consignment = fetch_consignment(db, consignment_id)

        if consignment is None:
            raise HTTPException(
                status_code=404,
                detail="Trucking trip not found"
            )

        
        when = datetime.now(timezone.utc)
        consignment.is_deleted = True
        consignment.deleted_by_id = user.id
        consignment.deleted_at = when


        unlink_all_vehicles(db, consignment, when)


        delete_all_invoices(db, consignment, when)

        db.commit()
        db.refresh(consignment)


        notify_deleted(
            db, "trucking", consignment.id,
            reference=job_reference(consignment),
            party=consignment.transporter_name or "no transporter named",
            value=format_money(
                consignment.actual_freight
                if consignment.actual_freight is not None
                else consignment.quoted_freight
            ),
            deleted_by=user.username,
        )

        consignment = fetch_consignment(db, consignment.id)

        return {
            "status_code":200,
            "detail":"Trucking trip deleted",
            "data":serialize_consignment(consignment)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.trucking.routes.delete_consignment")
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
