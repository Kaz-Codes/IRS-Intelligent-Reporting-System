import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, exists, func, select, update
from starlette.concurrency import run_in_threadpool

from app.database import SessionLocal
from app.notifications.manager import manager
from app.notifications.models import NotificationDelivery, NotificationEvent
from app.notifications.routing import fan_out
from app.notifications.scanner import reconcile_state, run_all
from app.notifications.serializers import serialize_event

logger = logging.getLogger(__name__)


POLL_SECONDS = 10
BATCH_SIZE = 100


SCAN_EVERY_N_POLLS = 90  


READ_RETENTION_DAYS = 90
CLEANUP_INTERVAL = timedelta(days=1)


CLEANUP_BATCH_SIZE = 5000


_LIVENESS = {
    "started_at": None,
    "last_poll_at": None,
    "last_scan_at": None,
    "polls": 0,
}


def liveness() -> dict:

    return dict(_LIVENESS)


def _claim(db, limit):


    queued = (
        select(NotificationEvent.id)
        .where(NotificationEvent.fanned_out_at.is_(None))
        .order_by(NotificationEvent.id)
        .limit(limit)
        .scalar_subquery()
    )

    claimed_ids = db.execute(
        update(NotificationEvent)
        .where(NotificationEvent.fanned_out_at.is_(None))
        .where(NotificationEvent.id.in_(queued))
        .values(fanned_out_at=func.now())
        .returning(NotificationEvent.id)
    ).scalars().all()

    db.commit()

    if not claimed_ids:
        return []

    return db.execute(
        select(NotificationEvent).where(NotificationEvent.id.in_(claimed_ids))
    ).scalars().all()


def run_once():


    db = SessionLocal()

    try:
        events = _claim(db, BATCH_SIZE)
        delivered = 0
        pushes = []

        for event in events:
            try:
                message = serialize_event(event)
                delivered += fan_out(
                    db,
                    event,
                    on_delivered=lambda user_ids, m=message: pushes.append(
                        (user_ids, m)
                    ),
                )
            except Exception:
                
                
                db.rollback()
                logger.exception(
                    "Fan-out failed for notification event %s (%s)",
                    event.id, event.event_type,
                )

        if events:
            logger.info(
                "Notification fan-out: %s event(s), %s delivery row(s)",
                len(events), delivered,
            )

        return len(events), delivered, pushes

    finally:
        
        db.close()


def run_scan_once():

    db = SessionLocal()

    try:
        return run_all(db)

    finally:
        db.close()


def _delete_in_batches(db, id_query, model):

    removed = 0

    while True:
        ids = db.execute(id_query.limit(CLEANUP_BATCH_SIZE)).scalars().all()

        if not ids:
            break

        db.execute(delete(model).where(model.id.in_(ids)))
        db.commit()

        removed += len(ids)


        if len(ids) < CLEANUP_BATCH_SIZE:
            break

    return removed


def run_reconcile_once():

    db = SessionLocal()

    try:
        return reconcile_state(db, READ_RETENTION_DAYS)

    finally:
        db.close()


def run_cleanup_once():


    db = SessionLocal()

    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=READ_RETENTION_DAYS)


        deliveries = _delete_in_batches(
            db,
            select(NotificationDelivery.id)
            .where(NotificationDelivery.read_at.isnot(None))
            .where(NotificationDelivery.created_at < cutoff),
            NotificationDelivery,
        )


        events = _delete_in_batches(
            db,
            select(NotificationEvent.id)
            .where(NotificationEvent.fanned_out_at.isnot(None))
            .where(NotificationEvent.created_at < cutoff)
            .where(
                ~exists().where(
                    NotificationDelivery.event_id == NotificationEvent.id
                )
            ),
            NotificationEvent,
        )

        if deliveries or events:
            logger.info(
                "Notification retention: removed %s read delivery row(s) and "
                "%s orphaned event(s) older than %s days",
                deliveries, events, READ_RETENTION_DAYS,
            )

        return deliveries, events

    finally:
        db.close()


async def background_loop():


    logger.info(
        "Notification worker started (fan-out every %ss in batches of %s, "
        "threshold scan every %s polls, retention every %s)",
        POLL_SECONDS, BATCH_SIZE, SCAN_EVERY_N_POLLS, CLEANUP_INTERVAL,
    )


    try:
        await run_in_threadpool(run_reconcile_once)
    except Exception:


        logger.exception(
            "Notification state reconciliation failed at startup; continuing"
        )

    _LIVENESS["started_at"] = datetime.now(timezone.utc)

    polls = 0
    last_cleanup = None

    while True:
        try:
            await asyncio.sleep(POLL_SECONDS)
            polls += 1


            _, _, pushes = await run_in_threadpool(run_once)


            for user_ids, message in pushes:
                await manager.broadcast(user_ids, message)


            if polls == 1 or polls % SCAN_EVERY_N_POLLS == 0:
                await run_in_threadpool(run_scan_once)
                _LIVENESS["last_scan_at"] = datetime.now(timezone.utc)

            now = datetime.now(timezone.utc)

            if last_cleanup is None or now - last_cleanup >= CLEANUP_INTERVAL:
                await run_in_threadpool(run_cleanup_once)
                last_cleanup = now


            _LIVENESS["last_poll_at"] = now
            _LIVENESS["polls"] = polls

        except asyncio.CancelledError:
            
            logger.info("Notification worker stopped")
            raise

        except Exception:
            
            
            logger.exception(
                "Notification worker pass failed; continuing"
            )


fanout_loop = background_loop
