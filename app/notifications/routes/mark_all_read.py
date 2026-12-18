import logging
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from sqlalchemy import update

from app.database import SessionLocal
from app.notifications.helpers import current_user
from app.notifications.models import NotificationDelivery
from app.notifications.routes.router import router

logger = logging.getLogger(__name__)


@router.post("/read-all")
async def mark_all_read(request: Request):
    db = SessionLocal()

    try:
        user = current_user(request, db)

        result = db.execute(
            update(NotificationDelivery)
            .where(NotificationDelivery.user_id == user.id)
            .where(NotificationDelivery.read_at.is_(None))
            .values(read_at=datetime.now(timezone.utc))
        )

        db.commit()

        return {
            "status_code": 200,
            "detail": "All notifications marked read",
            "data": {
                "updated": result.rowcount or 0
            }
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        logger.exception(
            "Unhandled error in app.notifications.routes.mark_all_read"
        )
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
