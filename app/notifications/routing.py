import logging
from datetime import datetime, timezone

from sqlalchemy import func, insert, select
from sqlalchemy.orm import selectinload

from app.accounts.models import User
from app.enums import (
    NotificationChannel, NotificationDeliveryStatus, NotificationSeverity,
    NotificationTier,
)
from app.notifications.catalogue import get_event
from app.notifications.models import NotificationDelivery, NotificationEvent

logger = logging.getLogger(__name__)


_TIER_ORDER = [
    NotificationTier.OPERATIONAL.value,
    NotificationTier.MANAGERIAL.value,
    NotificationTier.EXECUTIVE.value,
]


def tier_receives(user_tier, event_tier):

    try:
        return _TIER_ORDER.index(event_tier) >= _TIER_ORDER.index(user_tier)
    except ValueError:


        logger.warning(
            "Unrecognised notification tier (user=%r, event=%r) — delivering",
            user_tier, event_tier,
        )
        return True


def user_receives(user, entry):


    if not user.is_active:
        return False


    if entry.get("admin_only") and not user.is_admin:
        return False

    if not tier_receives(user.notification_tier, entry["tier"]):
        return False


    permission = entry.get("permission")

    if permission and not user.is_admin:
        if permission not in {p.name for p in user.permissions}:
            return False


    return True


def recipients_for(db, event_type):

    entry = get_event(event_type)

    if entry is None:
        logger.error(
            "Cannot route %r — not in the event catalogue", event_type
        )
        return []

    users = db.execute(
        select(User)
        .where(User.is_active == True)  # noqa: E712
        
        
        .options(selectinload(User.permissions))
    ).scalars().all()

    return [user for user in users if user_receives(user, entry)]


GROUPING_THRESHOLD = 10

GROUPED_SEVERITIES = {NotificationSeverity.INFO.value}


def _hour_floor(moment):
    return moment.replace(minute=0, second=0, microsecond=0)


def assign_group_keys(db, event, user_ids, now=None):


    if not user_ids or event.severity not in GROUPED_SEVERITIES:
        return {}

    now = now or datetime.now(timezone.utc)
    hour_start = _hour_floor(now)


    counts = db.execute(
        select(NotificationDelivery.user_id, func.count(NotificationDelivery.id))
        .join(
            NotificationEvent,
            NotificationEvent.id == NotificationDelivery.event_id,
        )
        .where(NotificationDelivery.user_id.in_(user_ids))
        .where(NotificationDelivery.created_at >= hour_start)
        .where(NotificationEvent.module == event.module)
        .where(NotificationEvent.severity == event.severity)
        .group_by(NotificationDelivery.user_id)
    ).all()

    stamp = hour_start.strftime("%Y%m%d%H")

    return {
        user_id: f"{user_id}:{event.module}:{event.severity}:{stamp}"
        for user_id, count in counts
        if count >= GROUPING_THRESHOLD
    }


def fan_out(db, event, on_delivered=None):


    recipients = recipients_for(db, event.event_type)

    if not recipients:


        logger.info(
            "Notification event %s (%s) matched no recipients",
            event.id, event.event_type,
        )
        return 0


    group_keys = assign_group_keys(db, event, [u.id for u in recipients])

    db.execute(
        insert(NotificationDelivery),
        [
            {
                "event_id": event.id,
                "user_id": user.id,
                "channel": NotificationChannel.IN_APP.value,
                "status": NotificationDeliveryStatus.PENDING.value,
                
                
                "group_key": group_keys.get(user.id),
            }
            for user in recipients
        ],
    )
    db.commit()

    if group_keys:
        logger.info(
            "Notification event %s (%s) grouped for %s of %s recipient(s)",
            event.id, event.event_type, len(group_keys), len(recipients),
        )

    if on_delivered is not None:
        try:
            on_delivered([user.id for user in recipients])
        except Exception:


            logger.exception(
                "Live push failed for notification event %s (%s); the "
                "delivery rows are written and unaffected",
                event.id, event.event_type,
            )

    return len(recipients)
