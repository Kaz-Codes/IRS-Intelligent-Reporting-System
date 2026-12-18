import logging
from datetime import date

from app.notifications.emit import emit

logger = logging.getLogger(__name__)


MODULE_ENTITY_TYPE = {
    "imports": "consignment",
    "logistics": "logistics_order",
    "trucking": "trucking_job",
}


def format_money(value):


    if value is None:
        return "no recorded value"

    try:
        return f"PKR {value:,.0f}"
    except (TypeError, ValueError):
        return str(value)


def _emit(db, module, action, record_id, payload, branch, dedupe_key):

    try:
        emit(
            db,
            f"{module}.{action}",
            payload=payload,
            entity_type=MODULE_ENTITY_TYPE.get(module),
            entity_id=record_id,
            branch=branch,
            dedupe_key=dedupe_key,
        )
    except Exception:
        logger.exception(
            "Could not raise the %s.%s notification for record %s — swallowed; "
            "the change itself is already committed",
            module, action, record_id,
        )


def notify_created(db, module, record_id, *, reference, party, branch=None):


    _emit(
        db, module, "created", record_id,
        payload={"reference": reference, "party": party},
        branch=branch,
        dedupe_key=f"{module}.created:{record_id}",
    )


def notify_status_changed(db, module, record_id, *, reference, old_status,
                          new_status, branch=None):


    _emit(
        db, module, "status_changed", record_id,
        payload={
            "reference": reference,
            "old_status": old_status or "no status",
            "new_status": new_status,
        },
        branch=branch,
        dedupe_key=(
            f"{module}.status_changed:{record_id}:"
            f"{old_status}->{new_status}:{date.today().isoformat()}"
        ),
    )


def notify_completed(db, module, record_id, *, reference, party, status,
                     branch=None):


    _emit(
        db, module, "completed", record_id,
        payload={"reference": reference, "party": party, "status": status},
        branch=branch,
        dedupe_key=f"{module}.completed:{record_id}",
    )


def notify_deleted(db, module, record_id, *, reference, party, value,
                   deleted_by, branch=None):


    _emit(
        db, module, "deleted", record_id,
        payload={
            "reference": reference,
            "party": party,
            "value": value,
            "deleted_by": deleted_by,
        },
        branch=branch,
        dedupe_key=f"{module}.deleted:{record_id}:{date.today().isoformat()}",
    )
