import uuid
from sqlalchemy import select, update, func, or_
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy.inspection import inspect
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timezone, date
from decimal import Decimal

from app.logistics.models import (
    LogisticsConsignment, LogisticsOrderGroup, LogisticsJob, LogisticsJobItem,
    LogisticsPackage, LogisticsContainer, LogisticsChangeHistory,
    LogisticsStatusHistory,
)
from app.logistics.serializers import serialize_many, serialize_jobs
from app.logistics import batching
from app.logistics import list_filters
from app.masters.models import Customer
from app.enums import LogisticsStatus, JobKind


def coerce_value(model, field, value):
    if value is None:
        return value
    col_type = model.__table__.columns[field].type.__class__.__name__
    if col_type == "Date" and isinstance(value, str):
        return date.fromisoformat(value)
    if col_type == "DateTime" and isinstance(value, str):
        return datetime.fromisoformat(value)
    if col_type == "Numeric" and not isinstance(value, Decimal):
        return Decimal(str(value))
    return value


def create_consignment_object(consignment_data, user, order_group_id):
    consignment_data_dict = consignment_data.model_dump(
        exclude_none=True,
        exclude={"consignment_id", "jobs", "packages", "containers"}
    )
    consignment_columns = {c.key for c in LogisticsConsignment.__mapper__.column_attrs}
    consignment_data_dict = {
        k: v for k, v in consignment_data_dict.items() if k in consignment_columns
    }

    consignment_data_dict["order_group_id"] = order_group_id
    consignment_data_dict["created_by_id"] = user.id


    if consignment_data_dict.get("sent_to_trucking"):
        consignment_data_dict["sent_to_trucking_at"] = datetime.now(timezone.utc)

    consignment = LogisticsConsignment(**consignment_data_dict)
    return consignment


def create_order_group_object(consignment_data, user):
    
    
    group_data_dict = consignment_data.model_dump(
        exclude_none=True,
        exclude={"consignment_id", "jobs", "packages", "containers"}
    )
    group_columns = {c.key for c in LogisticsOrderGroup.__mapper__.column_attrs}
    group_data_dict = {k: v for k, v in group_data_dict.items() if k in group_columns}

    group_data_dict["created_by_id"] = user.id

    return LogisticsOrderGroup(**group_data_dict)


def resolve_customer_id(order_group, db):
    name = (order_group.customer_name or "").strip()

    if not name:
        order_group.customer_id = None
        return

    match = db.execute(
        select(Customer).where(func.lower(Customer.name) == name.lower())
    ).scalars().first()

    order_group.customer_id = match.id if match else None


def create_child_objects(child_schemas, model):


    objects = []
    for child in (child_schemas or []):
        objects.append(model(**child.model_dump(exclude={"items"})))
    return objects


def recompute_job_derived(job):
    live_items = [i for i in job.job_items if not i.is_deleted]

    for item in live_items:
        if item.net_weight is not None and item.quantity:
            item.unit_weight = item.net_weight / item.quantity
        else:
            item.unit_weight = None

    job.quantity = len(live_items)

    weights = [i.net_weight for i in live_items if i.net_weight is not None]
    job.net_weight = sum(weights) if weights else None


def recompute_package_derived(package, consignment):
    items_by_id = {}
    for job in consignment.order_group.jobs:
        if job.is_deleted:
            continue
        for item in job.job_items:
            if item.is_deleted:
                continue
            items_by_id[f"jobitem-{item.id}"] = item
            items_by_id[str(item.id)] = item

    net_weight = Decimal("0")
    matched = False

    for allocation in package.allocations or []:
        item = items_by_id.get(allocation.get("itemId"))
        if item is None or item.unit_weight is None:
            continue
        quantity = allocation.get("quantity")
        if quantity is None:
            continue
        net_weight += item.unit_weight * Decimal(str(quantity))
        matched = True

    package.box_net_weight = net_weight if matched else None

    if package.box_net_weight is not None and package.box_weight is not None:
        package.box_gross_weight = package.box_net_weight + package.box_weight
    else:
        package.box_gross_weight = None


HUB_RATE_PER_KG = Decimal("1")


def batch_gross_weight(consignment):
    weights = [p.box_gross_weight for p in consignment.packages
               if not p.is_deleted and p.box_gross_weight is not None]
    return sum(weights, Decimal("0")) if weights else None


def recompute_hub_charges(consignment):
    
    
    if consignment.order_group is not None and consignment.order_group.order_type == "Local":
        return
    weight = batch_gross_weight(consignment)
    consignment.hub_charges = (
        (weight * HUB_RATE_PER_KG).quantize(Decimal("0.01")) if weight is not None else None
    )


def package_count(package):
    return 1 if package.package_count is None else package.package_count


def total_package_count(packages):
    return sum(package_count(p) for p in packages)


def batch_packing_savings(consignment):
    quoted = consignment.quoted_packing_cost
    actual = consignment.packing_cost
    if quoted is None or actual is None:
        return None
    return quoted - actual


def packing_delay_days(consignment):

    if consignment.packing_date is None or consignment.first_rfd_date is None:
        return None
    return (consignment.packing_date - consignment.first_rfd_date).days


def packing_material_mfg_delay_days(consignment):

    actual = consignment.actual_packing_material_mfg_date
    target = consignment.target_packing_material_mfg_date
    if actual is None or target is None:
        return None
    return (actual - target).days


def rfd_lateness_days(consignment):


    if consignment.actual_rfd_date is None or consignment.first_rfd_date is None:
        return None
    return (consignment.actual_rfd_date - consignment.first_rfd_date).days


def on_time_packing_days(consignment):


    if consignment.packing_date is None or consignment.target_packing_date is None:
        return None
    return (consignment.packing_date - consignment.target_packing_date).days


def pack_to_gate_days(consignment):


    if consignment.gate_out_date is None or consignment.packing_date is None:
        return None
    return (consignment.gate_out_date - consignment.packing_date).days


def transit_time_days(consignment):


    actual = consignment.actual_arrival_date
    etd = consignment.etd_sailing_date
    if actual is None or etd is None or actual < etd:
        return None
    return (actual - etd).days


def arrival_delay_days(consignment):


    actual = consignment.actual_arrival_date
    cro = consignment.cro_arrival_date
    if actual is None or cro is None:
        return None
    return (actual - cro).days


def hub_dwell_days(consignment):


    if consignment.port_in_date is None or consignment.hub_arrival_date is None:
        return None
    return (consignment.port_in_date - consignment.hub_arrival_date).days


def cut_off_buffer_days(consignment):


    if consignment.cut_off_date is None or consignment.port_in_date is None:
        return None
    return (consignment.cut_off_date - consignment.port_in_date).days


def port_in_to_sail_days(consignment):


    if consignment.etd_sailing_date is None or consignment.port_in_date is None:
        return None
    return (consignment.etd_sailing_date - consignment.port_in_date).days


def docs_lead_days(consignment):


    if consignment.etd_sailing_date is None or consignment.cc_docs_date is None:
        return None
    return (consignment.etd_sailing_date - consignment.cc_docs_date).days


def export_cycle_days(consignment):


    actual = consignment.actual_arrival_date
    hub = consignment.hub_arrival_date
    if actual is None or hub is None:
        return None
    return (actual - hub).days


def _packing_list_summary(consignment, packages):
    total_weight = Decimal("0")
    weighed = 0
    for package in packages:
        if package.box_gross_weight is not None:
            total_weight += package.box_gross_weight
            weighed += 1

    return {
        
        
        "total_packages": total_package_count(packages),
        "package_rows": len(packages),
        "total_weight_kg": total_weight,
        "packages_with_weight": weighed,
        "colour_code": consignment.colour_code,
        "packing_works": list(consignment.packing_works or []),
        
        "first_rfd_date": consignment.first_rfd_date,
        "actual_rfd_date": consignment.actual_rfd_date,
        "target_packing_date": consignment.target_packing_date,
        "packing_date": consignment.packing_date,
        "packing_delay_days": packing_delay_days(consignment),
        "target_packing_material_mfg_date": consignment.target_packing_material_mfg_date,
        "actual_packing_material_mfg_date": consignment.actual_packing_material_mfg_date,
        "packing_material_mfg_delay_days": packing_material_mfg_delay_days(consignment),
        "packing_status": consignment.packing_status,
        "quoted_packing_cost": consignment.quoted_packing_cost,
        "actual_packing_cost": consignment.packing_cost,
        "savings": batch_packing_savings(consignment),
    }


def _batch_label(c, batches_ever):


    return batching.mo_display(c.order_group.mo_no, batches_ever, c.batch_no) or f"LOG-{c.id}"


def build_packing_list_groups(consignments, batches_ever_by_group):


    groups = {}
    for c in consignments:
        items_by_id = {}
        for job in c.order_group.jobs:
            if job.is_deleted:
                continue
            for item in job.job_items:
                if item.is_deleted:
                    continue
                info = {
                    "job_no": job.job_no,
                    "component_detail": job.component_detail,
                    "item_name": item.item_name,
                }
                items_by_id[f"jobitem-{item.id}"] = info
                items_by_id[str(item.id)] = info

        batches_ever = batches_ever_by_group.get(c.order_group_id)


        mo_display = batching.mo_display(c.order_group.mo_no, batches_ever, c.batch_no)
        label = _batch_label(c, batches_ever)

        key = str(c.id)
        group = groups.setdefault(key, {
            "key": key,
            "mo_no": mo_display,
            "no_mo_label": None if mo_display else f"LOG-{c.id}",
            "consignment": c,
            "package_rows": [],
        })

        for pkg in c.packages:
            if pkg.is_deleted:
                continue
            item_rows = []
            for alloc in (pkg.allocations or []):
                qty = alloc.get("quantity")
                if qty is None or qty <= 0:
                    continue
                info = items_by_id.get(alloc.get("itemId"))
                item_rows.append({
                    "job_no": info["job_no"] if info else None,
                    "component_detail": info["component_detail"] if info else None,
                    "item_name": info["item_name"] if info else None,
                    "quantity": qty,
                })
            group["package_rows"].append({
                "package_id": pkg.id,
                "package_no": pkg.package_no,
                "order_id": c.id,
                "order_label": label,
                
                
                "box_weight": pkg.box_weight,
                
                "box_length": pkg.box_length,
                "box_width": pkg.box_width,
                "box_height": pkg.box_height,
                "net_weight": pkg.box_net_weight,
                "gross_weight": pkg.box_gross_weight,
                "items": item_rows,
            })

    result = []
    for group in groups.values():
        live_packages = [p for p in group["consignment"].packages if not p.is_deleted]
        summary = _packing_list_summary(group["consignment"], live_packages)
        result.append({
            "key": group["key"],
            "mo_no": group["mo_no"],
            "no_mo_label": group["no_mo_label"],
            **summary,
            "packages": sorted(group["package_rows"], key=lambda r: r["package_id"]),
        })

    result.sort(key=lambda g: g["mo_no"] or g["no_mo_label"] or "")
    return result


def filter_packing_list_groups(groups, q):


    if not q or not q.strip():
        return groups
    term = q.strip().lower()
    return [g for g in groups if term in (g["mo_no"] or g["no_mo_label"] or "").lower()]


def select_packing_list_group(groups, group_key):


    return [g for g in groups if g["key"] == group_key]


def recompute_package_numbers(consignment):
    live_packages = sorted(
        (p for p in consignment.packages if not p.is_deleted),
        key=lambda p: p.id,
    )
    total = len(live_packages)
    for index, package in enumerate(live_packages):
        package.package_no = f"{index + 1}/{total}"


def _normalize_container_no(value):
    if not value:
        return None
    normalized = "".join(value.split()).upper()
    return normalized or None


def find_or_create_container(db, container_no, container_type, consignment_id):
    normalized_no = _normalize_container_no(container_no)
    normalized_type = container_type.strip() if container_type else None

    if normalized_no is not None:
        existing = db.execute(
            select(LogisticsContainer).where(
                LogisticsContainer.container_no == normalized_no,
                LogisticsContainer.container_type == normalized_type,
                LogisticsContainer.is_deleted == False,
            )
        ).scalars().first()
        if existing is not None:
            return existing

    container = LogisticsContainer(
        consignment_id=consignment_id,
        container_no=normalized_no,
        container_type=normalized_type,
    )
    try:


        with db.begin_nested():
            db.add(container)
            db.flush()
    except IntegrityError:
        existing = db.execute(
            select(LogisticsContainer).where(
                LogisticsContainer.container_no == normalized_no,
                LogisticsContainer.container_type == normalized_type,
                LogisticsContainer.is_deleted == False,
            )
        ).scalars().first()
        if existing is not None:
            return existing
        raise
    return container


def sync_package_container_assignments(consignment, container_id_to_package_ids):
    packages_by_id = {package.id: package for package in consignment.packages}

    for package in consignment.packages:
        package.container_id = None

    for container_id, package_ids in (container_id_to_package_ids or {}).items():
        for package_id in (package_ids or []):
            package = packages_by_id.get(package_id)
            if package is not None:
                package.container_id = container_id


def clear_deleted_container_assignments(db, deleted_containers):
    container_ids = [c.id for c in deleted_containers]
    if not container_ids:
        return
    db.execute(
        update(LogisticsPackage)
        .where(LogisticsPackage.container_id.in_(container_ids))
        .values(container_id=None)
    )


def fetch_consignment(db, consignment_id):
    query = select(LogisticsConsignment).where(
        LogisticsConsignment.id == consignment_id
    ).options(
        
        
        joinedload(LogisticsConsignment.order_group).selectinload(LogisticsOrderGroup.jobs).selectinload(LogisticsJob.job_items),
        joinedload(LogisticsConsignment.order_group).joinedload(LogisticsOrderGroup.customer),


        selectinload(LogisticsConsignment.packages).joinedload(LogisticsPackage.container),
        selectinload(LogisticsConsignment.containers),
        selectinload(LogisticsConsignment.status_updates),
        selectinload(LogisticsConsignment.change_history),
        joinedload(LogisticsConsignment.created_by),
        joinedload(LogisticsConsignment.deleted_by)
    )

    return db.execute(query).scalar_one_or_none()


def _has_matching_job(*predicates):
    return (
        select(LogisticsJob.id)
        .where(LogisticsJob.order_group_id == LogisticsConsignment.order_group_id)
        .where(LogisticsJob.is_deleted == False)  # noqa: E712
        .where(*predicates)
        .exists()
    )


def fetch_consignments_page(db, include_deleted, status, order_type,
                            customer, gate_out_from, gate_out_to, q,
                            page, page_size, job_kind=JobKind.STANDARD.value,
                            job_number=None, component_detail=None, column_filters=None):


    conditions = []

    if not include_deleted:
        conditions.append(LogisticsConsignment.is_deleted == False)


    if job_kind:
        conditions.append(LogisticsOrderGroup.job_kind == job_kind)

    if status:
        conditions.append(LogisticsConsignment.current_status.in_(status))

    if order_type:
        
        conditions.append(list_filters.in_with_blank(LogisticsOrderGroup.order_type, order_type))


    if customer:
        conditions.append(LogisticsOrderGroup.customer_name.in_(customer))


    if job_number:
        conditions.append(_has_matching_job(LogisticsJob.job_no.in_(job_number)))


    if component_detail:
        conditions.append(_has_matching_job(LogisticsJob.component_detail.in_(component_detail)))


    conditions.extend(list_filters.conditions(column_filters))

    if gate_out_from:
        conditions.append(LogisticsConsignment.gate_out_date >= gate_out_from)

    if gate_out_to:
        conditions.append(LogisticsConsignment.gate_out_date <= gate_out_to)

    if q:
        pattern = "%" + q.strip() + "%"
        conditions.append(
            or_(
                LogisticsOrderGroup.customer_name.ilike(pattern),
                LogisticsConsignment.pod.ilike(pattern),
                LogisticsOrderGroup.origin_country.ilike(pattern),
                LogisticsOrderGroup.mo_no.ilike(pattern),
                LogisticsConsignment.booking_no.ilike(pattern),
            )
        )

    
    total = db.execute(
        select(func.count(LogisticsConsignment.id))
        .join(LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id)
        .where(*conditions)
    ).scalar()


    query = select(LogisticsConsignment).join(
        LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id
    ).where(*conditions).options(
        joinedload(LogisticsConsignment.order_group).selectinload(LogisticsOrderGroup.jobs).selectinload(LogisticsJob.job_items),
        selectinload(LogisticsConsignment.packages),
        selectinload(LogisticsConsignment.containers),
        selectinload(LogisticsConsignment.status_updates),
        joinedload(LogisticsConsignment.created_by),
        joinedload(LogisticsConsignment.deleted_by)
    ).order_by(
        LogisticsConsignment.id.desc()
    ).limit(page_size).offset((page - 1) * page_size)

    rows = db.execute(query).scalars().all()

    return rows, total


def fetch_all_consignment_history(db, include_reverted, consignment_id, page=1, page_size=20):
    conditions = [LogisticsChangeHistory.consignment_id == consignment_id]

    if not include_reverted:
        conditions.append(LogisticsChangeHistory.is_reverted == False)

    total = db.execute(
        select(func.count(LogisticsChangeHistory.id)).where(*conditions)
    ).scalar()

    query = select(LogisticsChangeHistory).where(*conditions).options(
        joinedload(LogisticsChangeHistory.consignment),
        joinedload(LogisticsChangeHistory.changed_by),
        joinedload(LogisticsChangeHistory.reverted_by)
    ).order_by(
        LogisticsChangeHistory.created_at.desc(), LogisticsChangeHistory.id.desc()
    ).limit(page_size).offset((page - 1) * page_size)

    rows = db.execute(query).scalars().all()

    return rows, total


def fetch_latest_consignment_history(db, consignment_id):
    query = select(LogisticsChangeHistory).where(
        LogisticsChangeHistory.consignment_id == consignment_id
    ).options(
        joinedload(LogisticsChangeHistory.consignment),
        joinedload(LogisticsChangeHistory.changed_by),
        joinedload(LogisticsChangeHistory.reverted_by)
    ).order_by(LogisticsChangeHistory.created_at.desc())

    return db.execute(query).scalars().first()


def fetch_consignment_history(db, consignment_id, history_id):
    query = select(LogisticsChangeHistory).where(
        LogisticsChangeHistory.consignment_id == consignment_id
    ).where(
        LogisticsChangeHistory.id == history_id
    ).options(
        joinedload(LogisticsChangeHistory.consignment),
        joinedload(LogisticsChangeHistory.changed_by),
        joinedload(LogisticsChangeHistory.reverted_by)
    )

    return db.execute(query).scalar_one_or_none()


def updated_fields(consignment, update_consignment_data, db):
    updation_dict = {}  


    fields_to_update = update_consignment_data.model_dump(
        exclude_none=True,
        exclude={"consignment_id", "items", "packages", "containers", "job_kind"}
    )

    columns = {c.key for c in LogisticsConsignment.__mapper__.column_attrs}

    for field, new_value in fields_to_update.items():
        if field not in columns:
            continue

        old_value = getattr(consignment, field)

        if new_value == old_value:
            continue

        updation_dict[field] = {
            "old_value": old_value,
            "new_value": new_value
        }

    return updation_dict


def updated_group_fields(order_group, update_consignment_data):
    updation_dict = {}

    fields_to_update = update_consignment_data.model_dump(
        exclude_none=True,
        exclude={"consignment_id", "items", "packages", "containers", "job_kind"}
    )

    columns = {c.key for c in LogisticsOrderGroup.__mapper__.column_attrs}

    for field, new_value in fields_to_update.items():
        if field not in columns:
            continue

        old_value = getattr(order_group, field)

        if new_value == old_value:
            continue

        updation_dict[field] = {
            "old_value": old_value,
            "new_value": new_value
        }

    return updation_dict


def new_children_to_add(child_schemas):
    return [child for child in (child_schemas or []) if child.id is None]


def delete_missing(present_ids, model, owner_column, owner_id, id_column, db):
    query = select(model).where(
        owner_column == owner_id
    ).where(
        model.is_deleted == False
    )

    if present_ids:
        query = query.where(
            id_column.not_in(present_ids)
        )

    rows_to_delete = db.execute(query).scalars().all()

    for row in rows_to_delete:
        row.is_deleted = True
        row.deleted_at = datetime.now(timezone.utc)

    return rows_to_delete


def updated_children(existing_children, child_schemas, exclude=frozenset()):


    updated_list = []

    serialized = serialize_many(existing_children)
    serialized_dict = {row["id"]: row for row in serialized}

    for child in (child_schemas or []):
        child_dict = child.model_dump(exclude=exclude)

        if child_dict["id"] is None:
            continue

        old_child = serialized_dict.get(child_dict["id"])
        if old_child is None:
            continue

        updation_dict = {}
        for field in list(child_dict.keys()):
            if child_dict[field] != old_child.get(field):
                updation_dict[field] = {
                    "old_value": old_child.get(field),
                    "new_value": child_dict[field]
                }

        if updation_dict:
            updation_dict["id"] = child_dict["id"]
            updated_list.append(updation_dict)

    return updated_list


def apply_updates(updation_dict, target):

    for field, change_data in updation_dict.items():


        if not isinstance(change_data, dict) or "new_value" not in change_data:
            continue

        setattr(target, field, change_data["new_value"])


def add_in_consignment_change_history(
        updation_dict,
        new_jobs, new_packages, new_containers,
        deleted_jobs, deleted_packages, deleted_containers,
        job_updates, package_updates, container_updates,
        consignment, user, db
):


    updates_history = {
        "fields": updation_dict,
        "jobs": job_updates,
        "packages": package_updates,
        "containers": container_updates,
        "new_jobs": new_jobs,
        "new_packages": new_packages,
        "new_containers": new_containers,
        "deleted_jobs": serialize_jobs(deleted_jobs),
        "deleted_packages": serialize_many(deleted_packages),
        "deleted_containers": serialize_many(deleted_containers),
    }

    change_history = LogisticsChangeHistory(
        consignment_id=consignment.id,
        change_type="update",
        history=updates_history,
        changed_by_id=user.id
    )

    db.add(change_history)
    return change_history


def add_in_status_change_history(updation_dict, consignment, user, db):
    if updation_dict.get("current_status"):


        effective_date = updation_dict.get("effective_date", {}).get("new_value") or date.today()

        status_change = LogisticsStatusHistory(
            consignment_id=consignment.id,
            previous_status=updation_dict.get("current_status", {}).get("old_value"),
            new_status=updation_dict.get("current_status", {}).get("new_value"),
            remarks=None,
            effective_date=effective_date,
            user_id=user.id
        )

        db.add(status_change)


def stamp_trucking_handoff(updation_dict, consignment):
    change = updation_dict.get("sent_to_trucking")
    if change and change.get("new_value"):
        consignment.sent_to_trucking_at = datetime.now(timezone.utc)


_RFD_AUDITED_FIELDS = {"actual_rfd_date": "actualRfdDate", "first_rfd_date": "firstRfdDate"}


def record_rfd_change(updation_dict, consignment, user):
    events = []
    for column, field in _RFD_AUDITED_FIELDS.items():
        change = updation_dict.get(column)
        if not change:
            continue
        old_value, new_value = change.get("old_value"), change.get("new_value")
        events.append({
            "id": f"rfd-{uuid.uuid4().hex[:12]}",
            "field": field,
            "previousValue": old_value.isoformat() if old_value else None,
            "newValue": new_value.isoformat() if new_value else None,
            "changedBy": user.username,
            "changedAt": datetime.now(timezone.utc).isoformat(),
        })
    if events:
        consignment.rfd_history = [*(consignment.rfd_history or []), *events]


def revert(consignment_history, consignment, db):
    history = consignment_history.history
    order_group_id = consignment.order_group_id


    revert_local_fields(consignment, history.get("fields", {}))


    add_or_delete(
        history.get("new_jobs", []), LogisticsJob,
        LogisticsJob.order_group_id, order_group_id, LogisticsJob.id, db, delete=True
    )
    add_or_delete(
        history.get("deleted_jobs", []), LogisticsJob,
        LogisticsJob.order_group_id, order_group_id, LogisticsJob.id, db, delete=False
    )
    revert_old_values(
        history.get("jobs", []), LogisticsJob,
        LogisticsJob.order_group_id, order_group_id, LogisticsJob.id, db
    )


    for job_diff in history.get("jobs", []):
        job_id = job_diff.get("id")
        if not job_id:
            continue
        if not any(k in job_diff for k in ("new_items", "deleted_items", "items")):
            continue

        add_or_delete(
            job_diff.get("new_items", []), LogisticsJobItem,
            LogisticsJobItem.job_id, job_id, LogisticsJobItem.id, db, delete=True
        )
        add_or_delete(
            job_diff.get("deleted_items", []), LogisticsJobItem,
            LogisticsJobItem.job_id, job_id, LogisticsJobItem.id, db, delete=False
        )
        revert_old_values(
            job_diff.get("items", []), LogisticsJobItem,
            LogisticsJobItem.job_id, job_id, LogisticsJobItem.id, db
        )

        
        job = db.execute(
            select(LogisticsJob).where(LogisticsJob.id == job_id)
            .options(selectinload(LogisticsJob.job_items))
        ).scalar_one_or_none()
        if job:
            recompute_job_derived(job)

    child_models = [
        ("packages", "new_packages", "deleted_packages", LogisticsPackage),
        ("containers", "new_containers", "deleted_containers", LogisticsContainer),
    ]

    for updates_key, new_key, deleted_key, model in child_models:
        
        add_or_delete(
            history.get(new_key, []), model,
            model.consignment_id, consignment.id, model.id, db, delete=True
        )
        
        add_or_delete(
            history.get(deleted_key, []), model,
            model.consignment_id, consignment.id, model.id, db, delete=False
        )
        
        revert_old_values(
            history.get(updates_key, []), model,
            model.consignment_id, consignment.id, model.id, db
        )


def revert_local_fields(consignment, fields):


    consignment_columns = {c.key for c in inspect(consignment).mapper.column_attrs}
    group_columns = {c.key for c in inspect(consignment.order_group).mapper.column_attrs}

    for field_name, change in fields.items():
        if not (isinstance(change, dict) and "old_value" in change):
            continue
        if field_name in consignment_columns:
            old_value = coerce_value(LogisticsConsignment, field_name, change["old_value"])
            setattr(consignment, field_name, old_value)
        elif field_name in group_columns:
            old_value = coerce_value(LogisticsOrderGroup, field_name, change["old_value"])
            setattr(consignment.order_group, field_name, old_value)


def add_or_delete(data_list, model, owner_column, owner_id, id_column, db, delete=False):
    for data in data_list:
        data_id = data.get("id")
        if data_id:
            row = db.execute(
                select(model).where(
                    owner_column == owner_id
                ).where(
                    id_column == data_id
                )
            ).scalar_one_or_none()
            if row:
                if delete:
                    row.is_deleted = True
                    row.deleted_at = datetime.now(timezone.utc)
                else:
                    row.is_deleted = False
                    row.deleted_at = None


def revert_old_values(updated_data, model, owner_column, owner_id, id_column, db):
    for data in updated_data:
        data_id = data.get("id")
        if data_id:
            row = db.execute(
                select(model).where(
                    owner_column == owner_id
                ).where(
                    id_column == data_id
                )
            ).scalar_one_or_none()
            if row:
                row_columns = inspect(row).mapper.column_attrs
                for column in row_columns:
                    change = data.get(column.key)
                    if isinstance(change, dict) and "old_value" in change:   
                        old_value = coerce_value(model, column.key, change["old_value"])
                        setattr(row, column.key, old_value)


def is_closed(consignment):
    return (
        consignment.current_status == LogisticsStatus.DELIVERED.value
        and consignment.record_state == "submitted"
    )


def order_reference(consignment):
    return consignment.order_group.mo_no or f"LOG-{consignment.order_group_id}"


def submission_errors(consignment):
    errors = []
    group = consignment.order_group

    if not group.customer_name:
        errors.append("Customer name is required")

    if group.order_type == "Export":
        if not group.origin_country:
            errors.append("Country of origin is required for exports")
    elif group.order_type == "Local":
        if not group.origin_city:
            errors.append("City is required for local orders")
        if not group.origin_province:
            errors.append("Province is required for local orders")


    active_jobs = [job for job in group.jobs if not job.is_deleted]

    if not active_jobs:
        errors.append("Add at least one job")

    for job_index, job in enumerate(active_jobs, start=1):
        if not job.component_detail:
            errors.append(f"Job {job_index}: component detail is required")

        active_items = [item for item in job.job_items if not item.is_deleted]

        if not active_items:
            errors.append(f"Job {job_index}: add at least one item")

        for item_index, item in enumerate(active_items, start=1):
            if not item.item_name:
                errors.append(f"Job {job_index}, item {item_index}: item name is required")
            if item.quantity is None or item.quantity <= 0:
                errors.append(f"Job {job_index}, item {item_index}: quantity must be greater than 0")

    return errors
