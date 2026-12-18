import logging

from fastapi import HTTPException, Request
from sqlalchemy import String, cast, distinct, func, select

from app.database import SessionLocal
from app.notifications.helpers import current_user
from app.notifications.models import NotificationDelivery
from app.notifications.routes.router import router

logger = logging.getLogger(__name__)


@router.get("/unread-count")
async def unread_count(request: Request):
    db = SessionLocal()

    try:
        user = current_user(request, db)


        entry = func.coalesce(
            NotificationDelivery.group_key,
            cast(NotificationDelivery.id, String),
        )

        count = db.execute(
            select(func.count(distinct(entry)))
            .where(NotificationDelivery.user_id == user.id)
            .where(NotificationDelivery.read_at.is_(None))
        ).scalar() or 0

        return {
            "status_code": 200,
            "detail": "Unread count fetched",
            "data": {
                "unread": count
            }
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        logger.exception(
            "Unhandled error in app.notifications.routes.unread_count"
        )
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
