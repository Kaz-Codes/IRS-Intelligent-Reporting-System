from decimal import Decimal

from sqlalchemy import select, func

from app.logistics.models import (
    LogisticsConsignment, LogisticsOrderGroup, LogisticsJob, LogisticsJobItem,
    LogisticsPackage,
)


class LogisticsBatchError(Exception):
    status_code = 422


class OverAllocation(LogisticsBatchError):
    pass


class GroupFieldsLocked(LogisticsBatchError):
    pass


def lowest_live_batch_no(db, order_group_id):
    return db.execute(
        select(func.min(LogisticsConsignment.batch_no))
        .where(LogisticsConsignment.order_group_id == order_group_id)
        .where(LogisticsConsignment.is_deleted == False)
    ).scalar()


def is_current_founding(db, consignment):
    return consignment.batch_no == lowest_live_batch_no(db, consignment.order_group_id)


def lowest_live_batch_nos(db, order_group_ids):


    if not order_group_ids:
        return {}
    rows = db.execute(
        select(LogisticsConsignment.order_group_id, func.min(LogisticsConsignment.batch_no))
        .where(LogisticsConsignment.order_group_id.in_(order_group_ids))
        .where(LogisticsConsignment.is_deleted == False)
        .group_by(LogisticsConsignment.order_group_id)
    ).all()
    return {group_id: lowest for group_id, lowest in rows}


def batch_suffix(batches_ever, batch_sequence):
    if (batches_ever or 1) > 1 and batch_sequence is not None:
        return f"-B{batch_sequence}"
    return None


def mo_display(mo_no, batches_ever, batch_sequence):
    if not mo_no:
        return None
    suffix = batch_suffix(batches_ever, batch_sequence)
    return f"{mo_no}{suffix}" if suffix else mo_no


def group_batch_count(db, order_group_id):
    return db.execute(
        select(func.count(LogisticsConsignment.id))
        .where(LogisticsConsignment.order_group_id == order_group_id)
    ).scalar()


def group_batch_counts(db, order_group_ids):


    if not order_group_ids:
        return {}
    rows = db.execute(
        select(LogisticsConsignment.order_group_id, func.count(LogisticsConsignment.id))
        .where(LogisticsConsignment.order_group_id.in_(order_group_ids))
        .group_by(LogisticsConsignment.order_group_id)
    ).all()
    return {group_id: count for group_id, count in rows}


def claim_next_batch_sequence(db, order_group_id):
    db.execute(
        select(LogisticsOrderGroup.id)
        .where(LogisticsOrderGroup.id == order_group_id)
        .with_for_update()
    )
    highest = db.execute(
        select(func.max(LogisticsConsignment.batch_no))
        .where(LogisticsConsignment.order_group_id == order_group_id)
    ).scalar()
    return (highest or 0) + 1


def sync_group_deleted_state(db, order_group_id):
    any_live = db.execute(
        select(LogisticsConsignment.id)
        .where(LogisticsConsignment.order_group_id == order_group_id)
        .where(LogisticsConsignment.is_deleted == False)
        .limit(1)
    ).scalar()
    group = db.get(LogisticsOrderGroup, order_group_id)
    if group is not None:
        group.is_deleted = any_live is None


GROUP_FIELD_NAMES = frozenset({
    "order_type", "department", "job_kind", "shipment_mode",
    "origin_country", "origin_city", "origin_province", "mill",
    "total_packages", "customer_name", "mo_no", "incoterm", "customer_note",
})


def assert_may_edit_group(db, consignment, group_updates, new_jobs, job_updates, deleted_jobs):
    if not (group_updates or new_jobs or job_updates or deleted_jobs):
        return
    if is_current_founding(db, consignment):
        return
    raise GroupFieldsLocked(
        "Order details, jobs and items belong to the whole order and can "
        "only be edited through the batch currently marked as founding "
        "(the one with the lowest batch number still live)."
    )


def cross_batch_over_allocation_errors(db, consignment):
    order_group_id = consignment.order_group_id


    items = db.execute(
        select(LogisticsJobItem)
        .join(LogisticsJob, LogisticsJob.id == LogisticsJobItem.job_id)
        .where(LogisticsJob.order_group_id == order_group_id)
        .where(LogisticsJob.is_deleted == False)
        .where(LogisticsJobItem.is_deleted == False)
        .order_by(LogisticsJobItem.id)
        .with_for_update()
    ).scalars().all()

    if not items:
        return []


    packages = db.execute(
        select(LogisticsPackage)
        .join(LogisticsConsignment, LogisticsConsignment.id == LogisticsPackage.consignment_id)
        .where(LogisticsConsignment.order_group_id == order_group_id)
        .where(LogisticsConsignment.is_deleted == False)
        .where(LogisticsPackage.is_deleted == False)
    ).scalars().all()

    allocated_by_item = {}
    for package in packages:
        for allocation in (package.allocations or []):
            item_id = allocation.get("itemId")
            qty = allocation.get("quantity")
            if item_id is None or qty is None:
                continue
            try:
                key = str(int(str(item_id).removeprefix("jobitem-")))
            except (TypeError, ValueError):
                key = str(item_id)
            allocated_by_item[key] = allocated_by_item.get(key, Decimal("0")) + Decimal(str(qty))

    errors = []
    for item in items:
        total = allocated_by_item.get(str(item.id), Decimal("0"))
        if item.quantity is not None and total > item.quantity:
            label = item.item_name or f"Item {item.id}"
            errors.append(
                f'"{label}" is allocated {total} across packages, more than its '
                f'ordered quantity of {item.quantity}'
            )
    return errors
