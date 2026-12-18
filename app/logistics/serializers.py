from datetime import date

from sqlalchemy.inspection import inspect

from app.logistics import batching


_RFD_FIELD_LABELS = {
    "plannedRfdDate": "Planned RFD",      
    "actualRfdDate": "Actual RFD",
    "firstRfdDate": "First RFD",
}


def build_system_remarks(consignment):
    parts = []

    
    if consignment.current_status:
        status_rows = sorted(
            consignment.status_updates,
            key=lambda u: (u.effective_date or date.min, u.id),
        )
        latest = status_rows[-1] if status_rows else None
        if latest and latest.effective_date:
            parts.append(f"Currently {consignment.current_status} since {latest.effective_date}.")
        else:
            parts.append(f"Currently {consignment.current_status}.")

    
    if consignment.sent_to_trucking:
        parts.append("Handed off to Trucking.")


    events = [
        event for event in (consignment.rfd_history or [])
        if isinstance(event, dict) and event.get("newValue")
    ]
    for event in sorted(events, key=lambda e: e.get("changedAt") or ""):
        field_label = _RFD_FIELD_LABELS.get(event.get("field"), event.get("field") or "RFD")
        previous = event.get("previousValue") or "not set"
        prefix = f"{event['jobLabel']}: " if event.get("jobLabel") else ""
        parts.append(f"{prefix}{field_label} changed from {previous} to {event['newValue']}.")

    return " ".join(parts)


def consignment_containers(consignment):
    by_id = {container.id: container for container in consignment.containers}
    for package in consignment.packages:
        if package.container is not None:
            by_id[package.container.id] = package.container
    return [by_id[key] for key in sorted(by_id)]


def serialize_consignment(consignment, include_change_history=True, batches_ever=None, is_founding=None):
    data = {
        column.key: getattr(consignment, column.key)
        for column in inspect(consignment).mapper.column_attrs
    }


    group = consignment.order_group
    GROUP_BOOKKEEPING_ONLY = {
        "id", "created_at", "updated_at", "created_by_id",
        "is_deleted", "deleted_at", "deleted_by_id",
    }
    data.update({
        column.key: getattr(group, column.key)
        for column in inspect(group).mapper.column_attrs
        if column.key not in GROUP_BOOKKEEPING_ONLY
    })

    data["jobs"] = serialize_jobs(group.jobs)
    data["packages"] = serialize_many(consignment.packages)
    data["containers"] = serialize_many(consignment_containers(consignment))
    data["status_updates"] = serialize_many(consignment.status_updates)
    data["system_remarks"] = build_system_remarks(consignment)


    from app.logistics.helpers import transit_time_days, arrival_delay_days
    data["transit_time_days"] = transit_time_days(consignment)
    data["arrival_delay_days"] = arrival_delay_days(consignment)


    if include_change_history:
        data["change_history"] = serialize_many(consignment.change_history)

    data["created_by"] = consignment.created_by.username if consignment.created_by else None
    data["deleted_by"] = consignment.deleted_by.username if consignment.deleted_by else None


    from app.logistics.helpers import submission_errors
    data["missing_fields"] = submission_errors(consignment)


    data["batch_info"] = {
        "order_group_id": consignment.order_group_id,
        "is_founding": is_founding,
        "batch_sequence": consignment.batch_no,
        "batches_ever": batches_ever,
        "mo_display": batching.mo_display(group.mo_no, batches_ever, consignment.batch_no),
    }

    return data


def serialize_many(models_list):
    serialized_models = []

    for model in models_list:
        serialized_models.append(
            {
                column.key: getattr(model, column.key)
                for column in inspect(model).mapper.column_attrs
            }
        )

    return serialized_models


def serialize_jobs(jobs):
    rows = serialize_many(jobs)
    for row, job in zip(rows, jobs):
        row["items"] = serialize_many(job.job_items)
    return rows


def serialize_consignment_history(consignment_history):
    return {
        "id": consignment_history.id,
        "consignment_id": consignment_history.consignment_id,
        "change_type": consignment_history.change_type,
        "history": consignment_history.history,
        "changed_by_id": consignment_history.changed_by_id,
        "changed_by": consignment_history.changed_by.username if consignment_history.changed_by else None,
        
        
        "changed_at": consignment_history.created_at,

        "is_reverted": consignment_history.is_reverted,
        "reverted_by_id": consignment_history.reverted_by_id,
        "reverted_by": consignment_history.reverted_by.username if consignment_history.reverted_by else None,

        "reverted_at": consignment_history.reverted_at,
        "is_revert": consignment_history.is_revert
    }
