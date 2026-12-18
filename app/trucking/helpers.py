from sqlalchemy import select, func, or_, and_, exists
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy.inspection import inspect
from datetime import datetime, timezone, date
from decimal import Decimal
from enum import Enum

from app.trucking.models import (
    TruckingConsignment, TruckingVehicle, TruckingVehicleJob, TruckingJobSource,
    TruckingChangeHistory,
    TruckingInvoice, TruckingInvoiceVehicle,
)
from app.trucking.serializers import serialize_many
from app.trucking.allocation import apportion, money
from app.masters.models import Transporter
from app.enums import VehicleTrackingStatus


SERVER_OWNED_JOB_FIELDS = {"taken_snapshot", "quoted_freight", "actual_freight"}


CHILD_COLLECTIONS = {"vehicles", "sources", "invoices"}

JOB_WRITE_EXCLUDES = SERVER_OWNED_JOB_FIELDS | CHILD_COLLECTIONS | {"consignment_id"}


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


def sync_consignment_lines(consignment):


    consignment.consignment_lines = max(1, len(consignment.items or []))


def create_consignment_object(consignment_data, user):


    consignment_data_dict = consignment_data.model_dump(
        exclude_none=True,
        exclude=JOB_WRITE_EXCLUDES,
    )

    consignment_data_dict["created_by_id"] = user.id

    consignment = TruckingConsignment(**consignment_data_dict)
    return consignment


def apply_job_sources(db, consignment, posted):


    from app.cross_module import source_label_for, snapshot_for_source


    wanted = list(dict.fromkeys(
        (p.source, str(p.source_ref))
        for p in (posted or [])
        if p.source and p.source_ref
    ))

    existing = {(s.source, s.source_ref): s for s in consignment.sources}

    for key in wanted:
        row = existing.get(key)
        if row is None:


            fresh = TruckingJobSource(
                source=key[0],
                source_ref=key[1],
                source_label=source_label_for(db, key[0], key[1]),
                taken_at=datetime.now(timezone.utc),
                taken_snapshot=snapshot_for_source(db, key[0], key[1]),
            )
            consignment.sources.append(fresh)
            db.add(fresh)
            db.flush()
        elif row.is_deleted:
            row.is_deleted = False
            row.deleted_at = None
            if not row.taken_snapshot:
                row.taken_snapshot = snapshot_for_source(db, key[0], key[1])

    keep = set(wanted)
    for key, row in existing.items():
        if key not in keep and not row.is_deleted:
            row.is_deleted = True
            row.deleted_at = datetime.now(timezone.utc)

    db.flush()
    db.expire(consignment, ["sources"])
    sync_job_sources(consignment)


def sync_job_sources(consignment):
    live = [s for s in consignment.sources if not s.is_deleted]

    first = live[0] if live else None
    consignment.source = first.source if first else consignment.source
    consignment.source_ref = first.source_ref if first else None
    consignment.taken_at = first.taken_at if first else consignment.taken_at


    merged = {}
    for source in live:
        for line in source.taken_snapshot or []:
            key = str(line.get("source_package_id")) if line.get("source_package_id") else id(line)
            merged.setdefault(key, line)

    consignment.taken_snapshot = list(merged.values())


def job_source_refs(consignment):

    return {(s.source, s.source_ref) for s in consignment.sources if not s.is_deleted}


def _clean_places(values):

    seen = {}
    for value in values or []:
        text = (value or "").strip()
        if text:
            seen.setdefault(text, None)
    return list(seen)


def sync_route_singulars(consignment):
    consignment.pickups = _clean_places(consignment.pickups)
    consignment.destinations = _clean_places(consignment.destinations)
    consignment.pickup = consignment.pickups[0] if consignment.pickups else None
    consignment.destination = consignment.destinations[0] if consignment.destinations else None


def sync_container_singulars(vehicle):


    cleaned = []
    for row in (vehicle.containers or []):
        number = (row.get("container_no") or "").strip() or None
        kind = (row.get("container_type") or "").strip() or None
        if number or kind:
            cleaned.append({"container_no": number, "container_type": kind})

    vehicle.containers = cleaned
    vehicle.container_no = cleaned[0]["container_no"] if cleaned else None
    vehicle.container_type = cleaned[0]["container_type"] if cleaned else None


def sync_vehicle_containers(consignment):


    db_expired = getattr(consignment, "vehicles", None) or []
    for vehicle in db_expired:
        if not vehicle.is_deleted:
            sync_container_singulars(vehicle)


def vehicle_route(vehicle):


    pickups, destinations = [], []

    for link in vehicle.job_links:
        if link.is_deleted or link.consignment is None:
            continue
        pickups += link.consignment.pickups or []
        destinations += link.consignment.destinations or []

    return _clean_places(pickups), _clean_places(destinations)


def sync_invoices(db, consignment, posted_invoices):


    if posted_invoices is None:
        return

    live_vehicles = {v.id: v for v in consignment.vehicles if not v.is_deleted}

    def vehicle_rows(wizard_ids):

        out = []
        for raw in wizard_ids or []:
            digits = str(raw).rsplit("-", 1)[-1]
            if not digits.isdigit():
                continue                      
            vehicle = live_vehicles.get(int(digits))
            if vehicle is not None:
                out.append(vehicle)
        return out

    by_id = {i.id: i for i in consignment.invoices if not i.is_deleted}
    seen = set()
    stamp = datetime.now(timezone.utc)

    for posted in posted_invoices:
        invoice = by_id.get(posted.id) if posted.id is not None else None
        if invoice is None:
            invoice = TruckingInvoice(consignment_id=consignment.id)
            consignment.invoices.append(invoice)
        else:
            seen.add(invoice.id)

        for field in ("invoice_no", "bill_generation_date", "bill_submission",
                      "payment_date", "payment_by", "amount", "payment_status"):
            value = getattr(posted, field)


            setattr(invoice, field, value.value if isinstance(value, Enum) else value)
        db.flush()

        wanted = {v.id for v in vehicle_rows(posted.vehicle_ids)}
        current = {l.vehicle_id: l for l in invoice.vehicle_links if not l.is_deleted}
        for vehicle_id in wanted - set(current):
            invoice.vehicle_links.append(
                TruckingInvoiceVehicle(invoice_id=invoice.id, vehicle_id=vehicle_id))
        for vehicle_id in set(current) - wanted:
            current[vehicle_id].is_deleted = True
            current[vehicle_id].deleted_at = stamp

    for invoice_id, invoice in by_id.items():
        if invoice_id in seen:
            continue
        invoice.is_deleted = True
        invoice.deleted_at = stamp
        for link in invoice.vehicle_links:
            if not link.is_deleted:
                link.is_deleted = True
                link.deleted_at = stamp

    db.flush()


def resolve_posted_vehicle(db, consignment, posted):


    if posted.id is not None:
        existing = db.get(TruckingVehicle, posted.id)
        if existing is not None:
            return existing, False

    fields = posted.model_dump(
        exclude_none=True,
        exclude={"id", "package_refs", "import_consignment_refs", "item_allocations"},
    )
    vehicle = TruckingVehicle(consignment_id=consignment.id, **fields)
    db.add(vehicle)
    return vehicle, True


def posted_refs(posted):

    return {
        "package_refs": [r.model_dump() for r in (posted.package_refs or [])],
        "import_consignment_refs":
            [r.model_dump() for r in (posted.import_consignment_refs or [])],
        "item_allocations": [a.model_dump() for a in (posted.item_allocations or [])],
    }


def find_link(db, consignment_id, vehicle_id, include_deleted=False):
    query = select(TruckingVehicleJob).where(
        TruckingVehicleJob.consignment_id == consignment_id
    ).where(
        TruckingVehicleJob.vehicle_id == vehicle_id
    )

    if not include_deleted:
        query = query.where(TruckingVehicleJob.is_deleted == False)

    return db.execute(query.order_by(TruckingVehicleJob.id.desc())).scalars().first()


def link_vehicle(db, consignment, vehicle, refs=None):


    existing = find_link(db, consignment.id, vehicle.id, include_deleted=True)

    if existing is not None:
        existing.is_deleted = False
        existing.deleted_at = None
        if refs is not None:
            existing.package_refs = refs.get("package_refs", existing.package_refs)
            existing.import_consignment_refs = refs.get(
                "import_consignment_refs", existing.import_consignment_refs)
            existing.item_allocations = refs.get(
                "item_allocations", existing.item_allocations)
        return existing

    link = TruckingVehicleJob(
        consignment_id=consignment.id,
        vehicle_id=vehicle.id,
        **(refs or {}),
    )
    db.add(link)
    return link


def unlink_vehicle(db, consignment, vehicle, when=None):


    when = when or datetime.now(timezone.utc)
    link = find_link(db, consignment.id, vehicle.id)

    if link is not None:
        link.is_deleted = True
        link.deleted_at = when

    db.flush()

    remaining = db.execute(
        select(func.count()).select_from(TruckingVehicleJob)
        .where(TruckingVehicleJob.vehicle_id == vehicle.id)
        .where(TruckingVehicleJob.is_deleted == False)
    ).scalar()

    if not remaining and not vehicle.is_deleted:
        vehicle.is_deleted = True
        vehicle.deleted_at = when

    return vehicle


def unlink_all_vehicles(db, consignment, when):


    for vehicle in list(consignment.vehicles):
        unlink_vehicle(db, consignment, vehicle, when=when)


def relink_all_vehicles(db, consignment, when):


    links = db.execute(
        select(TruckingVehicleJob)
        .where(TruckingVehicleJob.consignment_id == consignment.id)
        .where(TruckingVehicleJob.is_deleted == True)
        .where(TruckingVehicleJob.deleted_at == when)
    ).scalars().all()

    for link in links:
        link.is_deleted = False
        link.deleted_at = None
        vehicle = db.get(TruckingVehicle, link.vehicle_id)
        
        
        if vehicle is not None and vehicle.is_deleted and vehicle.deleted_at == when:
            vehicle.is_deleted = False
            vehicle.deleted_at = None

    db.flush()


def delete_all_invoices(db, consignment, when):


    invoices = db.execute(
        select(TruckingInvoice)
        .where(TruckingInvoice.consignment_id == consignment.id)
        .where(TruckingInvoice.is_deleted == False)
    ).scalars().all()

    for invoice in invoices:
        invoice.is_deleted = True
        invoice.deleted_at = when
        for link in db.execute(
            select(TruckingInvoiceVehicle)
            .where(TruckingInvoiceVehicle.invoice_id == invoice.id)
            .where(TruckingInvoiceVehicle.is_deleted == False)
        ).scalars().all():
            link.is_deleted = True
            link.deleted_at = when

    db.flush()


def restore_all_invoices(db, consignment, when):


    invoices = db.execute(
        select(TruckingInvoice)
        .where(TruckingInvoice.consignment_id == consignment.id)
        .where(TruckingInvoice.is_deleted == True)
        .where(TruckingInvoice.deleted_at == when)
    ).scalars().all()

    for invoice in invoices:
        invoice.is_deleted = False
        invoice.deleted_at = None
        for link in db.execute(
            select(TruckingInvoiceVehicle)
            .where(TruckingInvoiceVehicle.invoice_id == invoice.id)
            .where(TruckingInvoiceVehicle.is_deleted == True)
            .where(TruckingInvoiceVehicle.deleted_at == when)
        ).scalars().all():
            link.is_deleted = False
            link.deleted_at = None

    db.flush()


def unlink_missing_vehicles(consignment, present_ids, db):


    query = select(TruckingVehicleJob).where(
        TruckingVehicleJob.consignment_id == consignment.id
    ).where(
        TruckingVehicleJob.is_deleted == False
    )

    if present_ids:
        query = query.where(TruckingVehicleJob.vehicle_id.not_in(present_ids))

    removed = []
    for link in db.execute(query).scalars().all():
        removed.append(unlink_vehicle(db, consignment, link.vehicle))

    return removed


def _sum_or_none(lines, key):


    values = [line.get(key) for line in lines if line.get(key) is not None]

    if not values:
        return None

    total = sum((Decimal(str(v)) for v in values), Decimal("0"))
    return total.quantize(Decimal("0.001"))


def _snapshot_packages(consignment):
    return {
        str(line.get("source_package_id")): line
        for line in (consignment.taken_snapshot or [])
        if line.get("source_package_id")
    }


def load_from_links(links):


    count = 0
    picked = []

    for link in links:
        packages = _snapshot_packages(link.consignment)
        refs = link.package_refs or []
        count += len(refs)
        picked += [
            packages[str(ref.get("package_id"))]
            for ref in refs
            if str(ref.get("package_id")) in packages
        ]


    items = [
        {"gross_weight": row.get("weight")}
        for link in links
        for row in (link.item_allocations or [])
        if row.get("weight") is not None
    ]

    return count, _sum_or_none(picked + items, "gross_weight")


def load_excluding_job(vehicle, consignment_id):

    return load_from_links([
        link for link in vehicle.job_links
        if not link.is_deleted and link.consignment_id != consignment_id
    ])


def recompute_vehicle_loads(consignment, db):


    db.expire(consignment, ["vehicles"])

    for vehicle in consignment.vehicles:


        db.expire(vehicle, ["job_links"])

    for vehicle in consignment.vehicles:
        if vehicle.is_deleted:
            continue

        links = [l for l in vehicle.job_links if not l.is_deleted]


        if not any(_snapshot_packages(l.consignment) for l in links) and not any(
            row.get("weight") is not None
            for l in links
            for row in (l.item_allocations or [])
        ):
            continue

        count, gross = load_from_links(links)
        vehicle.no_of_packages = count
        vehicle.gross_weight = gross


def recompute_job_freight(consignment, db):
    vehicles = [v for v in consignment.vehicles if not v.is_deleted]

    if not any(v.quoted_freight is not None or v.actual_freight is not None
               for v in vehicles):
        return

    for field in ("quoted_freight", "actual_freight"):
        total = None

        for vehicle in vehicles:
            figure = getattr(vehicle, field)
            if figure is None:
                continue

            share = _vehicle_share(db, vehicle, consignment, figure)
            total = share if total is None else total + share

        setattr(consignment, field, total)


def _vehicle_share(db, vehicle, consignment, figure):

    links = [l for l in vehicle.job_links if not l.is_deleted]

    if len(links) <= 1:
        return money(figure)

    packages = {}
    weights = []
    for link in links:
        packages = _snapshot_packages(link.consignment)
        weights.append(_sum_or_none(
            [packages[str(ref.get("package_id"))]
             for ref in (link.package_refs or [])
             if str(ref.get("package_id")) in packages],
            "gross_weight",
        ) or 0)

    shares = apportion(figure, weights)
    index = next(i for i, l in enumerate(links) if l.consignment_id == consignment.id)
    return shares[index]


def resolve_transporter_id(consignment, db):
    name = (consignment.transporter_name or "").strip()

    if not name:
        consignment.transporter_id = None
        return

    match = db.execute(
        select(Transporter).where(func.lower(Transporter.name) == name.lower())
    ).scalars().first()

    consignment.transporter_id = match.id if match else None


def fetch_consignment(db, consignment_id):
    query = select(TruckingConsignment).where(
        TruckingConsignment.id == consignment_id
    ).options(
        selectinload(TruckingConsignment.vehicles),
        selectinload(TruckingConsignment.invoices).selectinload(
            TruckingInvoice.vehicle_links),
        selectinload(TruckingConsignment.change_history),
        joinedload(TruckingConsignment.created_by),
        joinedload(TruckingConsignment.deleted_by)
    )

    return db.execute(query).scalar_one_or_none()


def fetch_consignments_page(db, include_deleted, movement_type, source,
                            open_only, pending_only, q, page, page_size,
                            column_filters=None):
    
    
    conditions = []

    if not include_deleted:
        conditions.append(TruckingConsignment.is_deleted == False)

    if movement_type:
        conditions.append(TruckingConsignment.movement_type.in_(movement_type))

    if source:
        conditions.append(TruckingConsignment.source.in_(source))


    if open_only:
        delivered = VehicleTrackingStatus.DELIVERED.value
        has_vehicle = exists().where(
            and_(
                TruckingVehicle.consignment_id == TruckingConsignment.id,
                TruckingVehicle.is_deleted == False,
            )
        )
        has_undelivered = exists().where(
            and_(
                TruckingVehicle.consignment_id == TruckingConsignment.id,
                TruckingVehicle.is_deleted == False,
                TruckingVehicle.tracking_status != delivered,
            )
        )
        conditions.append(or_(~has_vehicle, has_undelivered))


    if pending_only:
        conditions.append(TruckingConsignment.record_state == "draft")

    
    from app.trucking import list_filters
    conditions.extend(list_filters.conditions(column_filters))

    if q:
        pattern = "%" + q.strip() + "%"
        conditions.append(
            or_(
                TruckingConsignment.transporter_name.ilike(pattern),
                TruckingConsignment.reference_no.ilike(pattern),
                TruckingConsignment.item_details.ilike(pattern)
            )
        )

    
    total = db.execute(
        select(func.count(TruckingConsignment.id)).where(*conditions)
    ).scalar()


    query = select(TruckingConsignment).where(*conditions).options(
        selectinload(TruckingConsignment.vehicles),
        
        
        selectinload(TruckingConsignment.invoices).selectinload(
            TruckingInvoice.vehicle_links),
        joinedload(TruckingConsignment.created_by),
        joinedload(TruckingConsignment.deleted_by)
    ).order_by(
        TruckingConsignment.id.desc()
    ).limit(page_size).offset((page - 1) * page_size)

    rows = db.execute(query).scalars().all()

    return rows, total


def fetch_all_consignment_history(db, include_reverted, consignment_id, page=1, page_size=20):
    conditions = [TruckingChangeHistory.consignment_id == consignment_id]

    if not include_reverted:
        conditions.append(TruckingChangeHistory.is_reverted == False)

    total = db.execute(
        select(func.count(TruckingChangeHistory.id)).where(*conditions)
    ).scalar()

    query = select(TruckingChangeHistory).where(*conditions).options(
        joinedload(TruckingChangeHistory.consignment),
        joinedload(TruckingChangeHistory.changed_by),
        joinedload(TruckingChangeHistory.reverted_by)
    ).order_by(
        TruckingChangeHistory.created_at.desc(), TruckingChangeHistory.id.desc()
    ).limit(page_size).offset((page - 1) * page_size)

    rows = db.execute(query).scalars().all()

    return rows, total


def fetch_latest_consignment_history(db, consignment_id):
    query = select(TruckingChangeHistory).where(
        TruckingChangeHistory.consignment_id == consignment_id
    ).options(
        joinedload(TruckingChangeHistory.consignment),
        joinedload(TruckingChangeHistory.changed_by),
        joinedload(TruckingChangeHistory.reverted_by)
    ).order_by(TruckingChangeHistory.created_at.desc())

    return db.execute(query).scalars().first()


def fetch_consignment_history(db, consignment_id, history_id):
    query = select(TruckingChangeHistory).where(
        TruckingChangeHistory.consignment_id == consignment_id
    ).where(
        TruckingChangeHistory.id == history_id
    ).options(
        joinedload(TruckingChangeHistory.consignment),
        joinedload(TruckingChangeHistory.changed_by),
        joinedload(TruckingChangeHistory.reverted_by)
    )

    return db.execute(query).scalar_one_or_none()


def updated_fields(consignment, update_consignment_data, db):
    updation_dict = {}  


    fields_to_update = update_consignment_data.model_dump(
        exclude_none=True,
        exclude=JOB_WRITE_EXCLUDES,
    )

    columns = {c.key for c in TruckingConsignment.__mapper__.column_attrs}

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


def new_vehicles_to_add(consignment, update_consignment_data):
    new_vehicles = []
    vehicles_in_updated_data = update_consignment_data.vehicles
    vehicles_in_consignment = consignment.vehicles

    consignment_vehicle_ids = [vehicle.id for vehicle in vehicles_in_consignment]

    for vehicle in vehicles_in_updated_data:
        if vehicle.id not in consignment_vehicle_ids:
            new_vehicles.append(vehicle)

    return new_vehicles


def updated_vehicles(consignment, update_consignment_data, db):
    updated_vehicles_list = []
    vehicles_in_updated_data = update_consignment_data.vehicles
    vehicles_in_consignment = consignment.vehicles

    serialized_consignment_vehicles = serialize_many(vehicles_in_consignment)

    serialized_dict = {vehicle["id"]: vehicle for vehicle in serialized_consignment_vehicles}

    for vehicle in vehicles_in_updated_data:
        updation_dict = {}
        vehicle_dict = vehicle.model_dump()
        consignment_vehicle = serialized_dict.get(vehicle_dict["id"])

        if consignment_vehicle is not None:

            for field in list(vehicle_dict.keys()):
                if vehicle_dict[field] != consignment_vehicle[field]:

                    updation_dict[field] = {
                        "old_value": consignment_vehicle[field],
                        "new_value": vehicle_dict[field]
                    }

        if updation_dict:
            updation_dict["id"] = vehicle_dict["id"]
            updated_vehicles_list.append(updation_dict)

    return updated_vehicles_list


def apply_updates(updation_dict, consignment):

    for field, change_data in updation_dict.items():


        if not isinstance(change_data, dict) or "new_value" not in change_data:
            continue

        setattr(consignment, field, change_data["new_value"])


def add_in_consignment_change_history(
        updation_dict,
        new_vehicles_added,
        deleted_vehicles,
        vehicle_updates,
        consignment,
        user,
        db
):

    serialized_deleted_vehicles = serialize_many(deleted_vehicles)

    updates_history = {
        "fields": updation_dict,
        "vehicles": vehicle_updates,
        "new_vehicles": new_vehicles_added,
        "deleted_vehicles": serialized_deleted_vehicles
    }

    change_history = TruckingChangeHistory(
        consignment_id=consignment.id,
        change_type="update",
        history=updates_history,
        changed_by_id=user.id
    )

    db.add(change_history)
    return change_history


def revert(consignment_history, consignment, db):
    history = consignment_history.history
    fields = history["fields"]
    vehicle_updates = history["vehicles"]
    new_vehicles = history["new_vehicles"]
    deleted_vehicles = history["deleted_vehicles"]

    
    revert_local_fields(consignment, fields)


    for row in new_vehicles:
        vehicle = db.get(TruckingVehicle, row.get("id"))
        if vehicle is not None:
            unlink_vehicle(db, consignment, vehicle)

    for row in deleted_vehicles:
        vehicle = db.get(TruckingVehicle, row.get("id"))
        if vehicle is not None:
            vehicle.is_deleted = False
            vehicle.deleted_at = None
            link_vehicle(db, consignment, vehicle)

    
    revert_old_values(vehicle_updates, TruckingVehicle, consignment.id, TruckingVehicle.id, db)


def revert_local_fields(consignment, fields):
    consignment_columns = inspect(consignment).mapper.column_attrs
    for column in consignment_columns:
        change = fields.get(column.key)
        if isinstance(change, dict) and "old_value" in change:
            old_value = coerce_value(TruckingConsignment, column.key, change["old_value"])
            setattr(consignment, column.key, old_value)


def add_or_delete(data, model, consignment_id, id_column, db, delete=False):
    for row_data in data:
        data_id = row_data.get("id")
        if data_id:
            consignment_data = db.execute(
                select(model).where(
                    model.consignment_id == consignment_id
                ).where(
                    id_column == data_id
                )
            ).scalar_one_or_none()
            if consignment_data:
                if delete:
                    consignment_data.is_deleted = True
                    consignment_data.deleted_at = datetime.now(timezone.utc)
                else:
                    consignment_data.is_deleted = False
                    consignment_data.deleted_at = None


def revert_old_values(updated_data, model, consignment_id, id_column, db):
    for data in updated_data:
        data_id = data.get("id")
        if data_id:
            consignment_data = db.execute(
                select(model).where(
                    model.consignment_id == consignment_id
                ).where(
                    id_column == data_id
                )
            ).scalar_one_or_none()
            if consignment_data:
                consignment_data_columns = inspect(consignment_data).mapper.column_attrs
                for column in consignment_data_columns:
                    change = data.get(column.key)
                    if isinstance(change, dict) and "old_value" in change:
                        old_value = coerce_value(model, column.key, change["old_value"])
                        setattr(consignment_data, column.key, old_value)


def job_tracking_status(consignment):
    active_vehicles = [v for v in consignment.vehicles if not v.is_deleted]

    if not active_vehicles:
        return None

    order = [s.value for s in VehicleTrackingStatus]


    def rank(vehicle):
        try:
            return order.index(vehicle.tracking_status)
        except ValueError:
            return -1

    least = min(active_vehicles, key=rank)

    return least.tracking_status


def is_closed(consignment):
    if consignment.record_state != "submitted":
        return False

    active_vehicles = [v for v in consignment.vehicles if not v.is_deleted]
    if not active_vehicles:
        return False
    return all(
        vehicle.tracking_status == VehicleTrackingStatus.DELIVERED.value
        for vehicle in active_vehicles
    )


def job_reference(consignment):
    return consignment.reference_no or f"TRK-{consignment.id}"


def submission_errors(consignment):
    errors = []


    if consignment.movement_type and consignment.movement_type != "Intrafactory":
        if not consignment.reference_no:
            errors.append("Shipment reference / IDM is required for outbound and inbound movements")

    active_vehicles = [v for v in consignment.vehicles if not v.is_deleted]

    if not active_vehicles:
        errors.append("At least one vehicle is required")


    if consignment.movement_type == "Inbound":
        for index, vehicle in enumerate(active_vehicles, start=1):
            if not any((c or {}).get("container_no") for c in (vehicle.containers or [])):
                errors.append(f"Vehicle {index}: container no. is required for import FOB")

    return errors
