import logging
from typing import Optional

from fastapi import HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from app.database import SessionLocal
from app.notifications.helpers import current_user
from app.notifications.models import NotificationDelivery, NotificationEvent
from app.notifications.routes.router import router
from app.notifications.serializers import serialize_delivery

logger = logging.getLogger(__name__)


@router.get("/")
async def list_notifications(request: Request,
                             page: int = 1,
                             page_size: int = 20,
                             unread_only: bool = False,
                             module: Optional[str] = None):
    db = SessionLocal()

    try:
        user = current_user(request, db)

        if page < 1:
            page = 1

        if page_size < 1 or page_size > 100:
            page_size = 20

        filters = [NotificationDelivery.user_id == user.id]

        if unread_only:
            filters.append(NotificationDelivery.read_at.is_(None))

        if module:
            filters.append(NotificationEvent.module == module)


        total = db.execute(
            select(func.count(NotificationDelivery.id))
            .select_from(NotificationDelivery)
            .join(NotificationEvent,
                  NotificationEvent.id == NotificationDelivery.event_id)
            .where(*filters)
        ).scalar() or 0

        deliveries = db.execute(
            select(NotificationDelivery)
            .join(NotificationEvent,
                  NotificationEvent.id == NotificationDelivery.event_id)
            .where(*filters)


            .options(joinedload(NotificationDelivery.event))
            .order_by(NotificationDelivery.created_at.desc(),
                      NotificationDelivery.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).scalars().all()

        return {
            "status_code": 200,
            "detail": "Notifications fetched",
            "data": [serialize_delivery(d) for d in deliveries],
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size if total else 0
            }
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        logger.exception(
            "Unhandled error in app.notifications.routes.list_notifications"
        )
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )

    finally:
        db.close()
