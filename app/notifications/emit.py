import logging
import string

from sqlalchemy.exc import IntegrityError

from app.database import SessionLocal
from app.notifications.catalogue import get_event
from app.notifications.models import NotificationEvent

logger = logging.getLogger(__name__)


class _Blanks(dict):


    def __init__(self, values, missing):
        super().__init__(values or {})
        self._missing = missing

    def __missing__(self, key):
        self._missing.append(key)
        return "{" + key + "}"


def render(template, payload, event_type=""):


    missing = []

    try:
        rendered = string.Formatter().vformat(template, (), _Blanks(payload, missing))
    except Exception:
        
        
        logger.exception(
            "Notification template could not be rendered for %r: %r",
            event_type, template,
        )
        return template

    if missing:
        logger.warning(
            "Notification %r rendered with missing payload variables: %s",
            event_type, ", ".join(sorted(set(missing))),
        )

    return rendered


def _templates(entry, variant):


    if variant == "grouped":
        return (
            entry.get("grouped_title_template", "{count} {event_label} alerts"),
            entry.get(
                "grouped_body_template",
                "{count} {event_label} alerts were raised at once and have "
                "been grouped into this one.",
            ),
        )

    return entry["title_template"], entry["body_template"]


def emit(db, event_type, *, payload, entity_type=None, entity_id=None,
         branch=None, dedupe_key=None, variant=None):


    try:
        entry = get_event(event_type)

        if entry is None:
            
            
            logger.error(
                "Notification not emitted: %r is not in the event catalogue",
                event_type,
            )
            return None

        payload = payload or {}
        title_template, body_template = _templates(entry, variant)


        own_session = SessionLocal()

        try:
            own_session.add(NotificationEvent(
                event_type=event_type,


                severity=entry["severity"],
                tier=entry["tier"],
                module=entry["module"],
                title=render(title_template, payload, event_type),
                body=render(body_template, payload, event_type),
                entity_type=entity_type,
                entity_id=entity_id,
                branch=branch,
                payload=payload,
                dedupe_key=dedupe_key,
            ))
            own_session.commit()

        except IntegrityError:
            
            
            own_session.rollback()
            logger.debug(
                "Notification %r deduped on key %r", event_type, dedupe_key
            )

        finally:
            own_session.close()

    except Exception:
        
        logger.exception(
            "Notification %r could not be emitted — swallowed so the caller "
            "is unaffected", event_type,
        )

    return None
