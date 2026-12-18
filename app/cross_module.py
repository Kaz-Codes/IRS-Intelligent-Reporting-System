from datetime import datetime, timezone

from sqlalchemy import select, cast, String, func, and_
from sqlalchemy.orm import selectinload, joinedload

from app.logistics.models import LogisticsConsignment, LogisticsOrderGroup, LogisticsJob
from app.imports.models import Consignment, ConsignmentBatchGroup, ConsignmentItem
from app.trucking.models import (
    TruckingConsignment, TruckingJobSource, TruckingVehicleJob,
)
from app.imports.order_view import (
    consignment_number, line_item_name, line_specification, line_uom,
    order_instrument_number, order_origin, order_supplier_name,
    payment_reference,
)


def _num(v):
    return float(v) if v is not None else None


def _days_open(sent_at):


    if sent_at is None:
        return None
    return (datetime.now(timezone.utc) - sent_at).days


def package_allocation_by_order(db):


    rows = db.execute(
        select(
            TruckingJobSource.source_ref,
            TruckingConsignment.id,
            TruckingConsignment.reference_no,
            TruckingVehicleJob.package_refs,
        )
        .select_from(TruckingJobSource)
        .join(TruckingConsignment,
              and_(TruckingConsignment.id == TruckingJobSource.consignment_id,
                   TruckingConsignment.is_deleted == False))
        .outerjoin(TruckingVehicleJob,
                   and_(TruckingVehicleJob.consignment_id == TruckingConsignment.id,
                        TruckingVehicleJob.is_deleted == False))
        .where(TruckingJobSource.is_deleted == False)
        .where(TruckingJobSource.source == "from-logistics")
    ).all()

    taken = {}
    for source_ref, job_id, reference_no, refs in rows:
        loaded, jobs = taken.setdefault(source_ref, (set(), set()))
        jobs.add(reference_no or f"Trip {job_id}")
        for ref in refs or []:
            package_id = ref.get("package_id")
            if package_id:
                loaded.add(str(package_id))

    return taken


def _allocation_note(order, loaded, jobs):


    packages = [p for p in order.packages if not p.is_deleted]
    unweighed = [p for p in packages if p.box_gross_weight is None]
    outstanding = [p for p in packages if str(p.id) not in loaded]
    blocked = [p for p in outstanding if p.box_gross_weight is None]

    return {
        "packages": len(packages),
        "loaded": len(packages) - len(outstanding),
        "outstanding": len(outstanding),
        "blocked": len(blocked),
        "unweighed": len(unweighed),
        "taken_by": sorted(jobs),
    }


def _not_taken(source, ref_column):


    return ~(
        select(TruckingConsignment.id)
        .where(TruckingConsignment.is_deleted == False)
        .where(TruckingConsignment.source == source)
        .where(TruckingConsignment.source_ref == cast(ref_column, String))
        .exists()
    )


def _job_item_names(order):


    group = order.order_group
    if group is None:
        return {}

    return {
        f"jobitem-{item.id}": item.item_name
        for job in group.jobs if not job.is_deleted
        for item in job.job_items if not item.is_deleted
    }


def _package_lines(package, names):


    lines = []

    for allocation in package.allocations or []:
        label = names.get(allocation.get("itemId")) or allocation.get("itemId")
        if not label:
            continue
        lines.append({"item_name": label, "quantity": allocation.get("quantity")})

    return lines


def _package_contents(package, names):


    parts = []

    for allocation in package.allocations or []:
        label = names.get(allocation.get("itemId")) or allocation.get("itemId")
        if not label:
            continue

        quantity = allocation.get("quantity")
        
        
        parts.append(f"{label} x{quantity:g}" if quantity is not None else label)

    return ", ".join(parts) or None


def _logistics_snapshot(order):
    snapshot = []
    names = _job_item_names(order)
    for package in order.packages:
        if package.is_deleted:
            continue
        snapshot.append({
            "source_package_id": str(package.id),
            "label": package.package_no or f"Package {package.id}",
            "item_details": _package_contents(package, names),
            
            
            "contents": _package_lines(package, names),
            "quantity": None,
            
            
            "weight": _num(package.box_gross_weight),
            "net_weight": _num(package.box_net_weight),
            "gross_weight": _num(package.box_gross_weight),


            "length": _num(package.box_length),
            "width": _num(package.box_width),
            "height": _num(package.box_height),
        })
    if not snapshot:


        for job in order.order_group.jobs:
            if job.is_deleted:
                continue
            for item in job.job_items:
                if item.is_deleted:
                    continue
                snapshot.append({
                    "source_package_id": None,
                    "label": item.item_name or f"Item {item.id}",
                    "item_details": item.item_name,
                    "quantity": _num(item.quantity),
                    "weight": None,
                })
    return snapshot


def _import_snapshot(consignment):


    snapshot = []
    for item in consignment.items:
        if item.is_deleted:
            continue
        snapshot.append({


            "source_package_id": None,


            "source_item_id": str(item.id),
            "label": line_item_name(item) or f"Item {item.id}",
            "item_details": line_specification(item),
            "quantity": _num(item.quantity),


            "uom": line_uom(item),
            "weight": None,
            "net_weight": _num(item.net_weight),
            "gross_weight": _num(item.gross_weight),
            "length": _num(item.length),
            "width": _num(item.width),
            "height": _num(item.height),
        })
    return snapshot


def source_label_for(db, source, source_ref):


    if not source_ref:
        return None

    try:
        ref_id = int(source_ref)
    except (TypeError, ValueError):
        return None

    if source == "from-logistics":
        return db.execute(
            select(LogisticsOrderGroup.mo_no)
            .select_from(LogisticsConsignment)
            .join(LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id)
            .where(LogisticsConsignment.id == ref_id)
        ).scalar()

    if source == "from-import-fob":
        consignment = db.get(Consignment, ref_id)
        if consignment is None:
            return None
        return payment_reference(consignment) or consignment_number(consignment) or None


    return None


def snapshot_for_source(db, source, source_ref):


    if not source or not source_ref:
        return []

    try:
        ref_id = int(source_ref)
    except (TypeError, ValueError):
        return []

    if source == "from-logistics":
        order = db.execute(
            select(LogisticsConsignment)
            .where(LogisticsConsignment.id == ref_id)
            .options(


                joinedload(LogisticsConsignment.order_group)
                    .selectinload(LogisticsOrderGroup.jobs).selectinload(LogisticsJob.job_items),
                selectinload(LogisticsConsignment.packages),
            )
        ).unique().scalar_one_or_none()

        return _logistics_snapshot(order) if order else []

    if source == "from-import-fob":
        consignment = db.execute(
            select(Consignment)
            .where(Consignment.id == ref_id)
            .options(


                selectinload(Consignment.items)
                    .selectinload(ConsignmentItem.order_item),
            )
        ).unique().scalar_one_or_none()

        return _import_snapshot(consignment) if consignment else []

    return []


def derive_open_requests(db):
    requests = []


    allocation = package_allocation_by_order(db)

    log_orders = db.execute(
        select(LogisticsConsignment)
        .where(LogisticsConsignment.is_deleted == False)
        .where(LogisticsConsignment.sent_to_trucking == True)
        .options(
            joinedload(LogisticsConsignment.order_group)
                .selectinload(LogisticsOrderGroup.jobs).selectinload(LogisticsJob.job_items),
            selectinload(LogisticsConsignment.packages),
        )
        .order_by(LogisticsConsignment.id.desc())
    ).scalars().all()

    for order in log_orders:
        loaded, jobs = allocation.get(str(order.id), (set(), set()))
        note = _allocation_note(order, loaded, jobs)


        if jobs and note["outstanding"] == 0:
            continue

        group = order.order_group
        ref = str(order.id)
        label = " ".join(p for p in [group.department, group.order_type] if p).strip()
        requests.append({
            "source": "from-logistics",
            "source_ref": ref,
            "movement_type": "Outbound",
            "label": f"{label} — {group.customer_name or 'Order ' + ref}".strip(" —"),
            "customer": group.customer_name,
            "mo_no": group.mo_no,


            "source_label": group.mo_no,
            "snapshot": _logistics_snapshot(order),
            "allocation": note,
            "days_open": _days_open(order.sent_to_trucking_at),
        })


    imports_sent = db.execute(
        select(Consignment)
        .where(Consignment.is_deleted == False)
        .where(Consignment.sent_to_trucking_at.is_not(None))
        .where(_not_taken("from-import-fob", Consignment.id))
        .options(


            selectinload(Consignment.items)
                .selectinload(ConsignmentItem.order_item),


            joinedload(Consignment.batch_group)
                .joinedload(ConsignmentBatchGroup.supplier),
        )
        .order_by(Consignment.sent_to_trucking_at.desc())
    ).scalars().all()

    for consignment in imports_sent:
        
        
        ref = str(consignment.id)


        number = consignment_number(consignment) or ref
        requests.append({
            "source": "from-import-fob",
            "source_ref": ref,
            "movement_type": "Inbound",
            "label": f"Import {number} — {order_supplier_name(consignment) or order_origin(consignment) or ''}".strip(" —"),
            "supplier": order_supplier_name(consignment),
            "instrument_number": order_instrument_number(consignment),


            "payment_reference": payment_reference(consignment) or None,


            "source_label": payment_reference(consignment) or number or None,
            "snapshot": _import_snapshot(consignment),
            "days_open": _days_open(consignment.sent_to_trucking_at),
        })

    return requests


def derive_import_fob_jobs(db):
    consignments = db.execute(
        select(Consignment)
        .where(Consignment.is_deleted == False)
        .where(Consignment.sent_to_logistics_at.is_not(None))
        .options(
            
            
            selectinload(Consignment.items).joinedload(ConsignmentItem.order_item),


            joinedload(Consignment.batch_group)
                .joinedload(ConsignmentBatchGroup.supplier),
            joinedload(Consignment.clearing_agent),
        )
        .order_by(Consignment.sent_to_logistics_at.desc())
    ).scalars().all()

    jobs = []
    for consignment in consignments:
        items = [item for item in consignment.items if not item.is_deleted]


        first = line_item_name(items[0]) if items else None
        more = len(items) - 1

        jobs.append({
            "source": "from-import-fob",
            "source_ref": str(consignment.id),
            "consignment_id": consignment.id,
            "instrument_number": order_instrument_number(consignment),


            "consignment_number": consignment_number(consignment) or None,
            "payment_reference": payment_reference(consignment) or None,
            "supplier": order_supplier_name(consignment),
            "origin": order_origin(consignment),
            "item_summary": (
                f"{first}{f' +{more} more' if more > 0 else ''}" if first else None
            ),
            "status": consignment.current_status,
            
            "clearing_agent": (
                consignment.clearing_agent.name if consignment.clearing_agent else None
            ),
            "sent_at": consignment.sent_to_logistics_at,
        })

    return jobs


def find_trucking_jobs(db, source, source_ref):
    return db.execute(
        select(TruckingConsignment)
        .where(TruckingConsignment.is_deleted == False)
        .where(TruckingConsignment.source == source)
        .where(TruckingConsignment.source_ref == str(source_ref))
        .options(
            selectinload(TruckingConsignment.vehicles),
            selectinload(TruckingConsignment.change_history),
            joinedload(TruckingConsignment.created_by),
            joinedload(TruckingConsignment.deleted_by),
        )
        .order_by(TruckingConsignment.id.desc())
    ).scalars().all()
