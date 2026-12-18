import logging
from datetime import datetime, timezone

from fastapi import HTTPException, Request
from sqlalchemy import func, select, update

from app.database import SessionLocal
from app.notifications.helpers import current_user
from app.notifications.models import NotificationDelivery
from app.notifications.routes.router import router

logger = logging.getLogger(__name__)


@router.post("/{delivery_id}/read")
async def mark_read(request: Request, delivery_id: int):
    db = SessionLocal()

    try:
        user = current_user(request, db)

        updated = db.execute(
            update(NotificationDelivery)
            .where(NotificationDelivery.id == delivery_id)
            .where(NotificationDelivery.user_id == user.id)
            .where(NotificationDelivery.read_at.is_(None))
            .values(read_at=datetime.now(timezone.utc))
            .returning(NotificationDelivery.id)
        ).scalars().all()

        db.commit()

        if not updated:
            
            
            exists = db.execute(
                select(func.count(NotificationDelivery.id))
                .where(NotificationDelivery.id == delivery_id)
                .where(NotificationDelivery.user_id == user.id)
            ).scalar() or 0

            if not exists:
                raise HTTPException(
                    status_code=404,
                    detail="Notification not found"
                )

        return {
            "status_code": 200,
            "detail": "Notification marked read",
            "data": {
                "id": delivery_id
            }
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        logger.exception(
            "Unhandled error in app.notifications.routes.mark_read"
        )
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
