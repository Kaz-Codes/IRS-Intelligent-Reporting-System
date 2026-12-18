from app.dashboard.references import paginate, search_filter, matches_search
from app.logistics.batching import mo_display
from app.dashboard.logistics.calculations import (
    on_time_packing_days, rfd_lateness_days, material_delay_days,
)


def _money(amount):
    value = float(amount or 0)
    if abs(value) >= 1_000_000_000:
        return f"Rs {value / 1_000_000_000:.2f}B"
    if abs(value) >= 1_000_000:
        return f"Rs {value / 1_000_000:.1f}M"
    if abs(value) >= 1_000:
        return f"Rs {value / 1_000:.0f}K"
    return f"Rs {value:,.0f}"


def _joined(*parts):
    return " · ".join(str(p) for p in parts if p) or None


def order_reference(order, badge=None, batches_ever_by_group=None):
    group = order.order_group
    batches_ever = (batches_ever_by_group or {}).get(order.order_group_id)
    return {
        "id": order.id,


        "reference": mo_display(group.mo_no, batches_ever, order.batch_no) or f"LOG-{order.id}",
        "detail": group.customer_name,
        "meta": _joined(
            group.order_type or "type not stated",
            group.origin_country,
            order.current_status,
        ),
        "badge": badge(order) if badge else order.current_status,
    }


def order_references(orders, page=None, page_size=None, badge=None, search=None,
                     batches_ever_by_group=None):
    items = search_filter(
        [order_reference(o, badge, batches_ever_by_group) for o in orders], search)
    return paginate(items, page, page_size, unit="order")


def package_reference(package, badge=None, batches_ever_by_group=None):
    order = package.consignment
    weight = package.box_gross_weight
    
    
    reference = None
    if order:
        reference = mo_display(
            order.order_group.mo_no,
            (batches_ever_by_group or {}).get(order.order_group_id),
            order.batch_no,
        )

    return {
        "id": package.id,
        "reference": reference or f"PKG-{package.id}",
        
        
        "detail": package.package_no or (
            (order.colour_code or ", ".join(order.packing_works or [])) if order else None
        ) or None,
        "meta": _joined(
            order.order_group.customer_name if order else None,
            f"{float(weight):,.0f} kg" if weight else None,
            order.packing_status if order else None,
        ),
        "badge": badge(package) if badge else (order.packing_status if order else None),
    }


def package_references(packages, page=None, page_size=None, badge=None, search=None,
                       batches_ever_by_group=None):


    term = (search or "").strip().lower()
    pairs = [(p, package_reference(p, badge, batches_ever_by_group)) for p in packages]
    if term:
        pairs = [(p, item) for p, item in pairs if matches_search(item, term)]

    return paginate(
        [item for _p, item in pairs], page, page_size,


        unit="packing line",
        groups=len({p.consignment_id for p, _item in pairs if p.consignment_id}),
        group_unit="order",
    )


def job_reference(job, badge=None):


    vehicle_numbers = [v.vehicle_number for v in job.vehicles if not v.is_deleted and v.vehicle_number]
    return {
        "id": job.id,
        "reference": job.reference_no or f"TRK-{job.id}",
        "detail": _joined(
            job.item_details,
            f"Vehicles: {', '.join(vehicle_numbers)}" if vehicle_numbers else None,
        ),
        "meta": _joined(
            job.movement_type or "Unclassified",
            job.transporter_name,
            _joined(job.pickup, job.destination) if (job.pickup or job.destination) else None,
        ),
        "badge": badge(job) if badge else _money(job.actual_freight),
    }


def job_references(jobs, page=None, page_size=None, badge=None, search=None):
    items = search_filter([job_reference(j, badge) for j in jobs], search)
    return paginate(items, page, page_size, unit="trip")


def shipment_sets(orders, delivered_status, page=None, page_size=None,
                  undated=None, search=None, batches_ever_by_group=None):


    delivered = [o for o in orders if o.current_status == delivered_status]
    by_type = lambda t: [o for o in orders
                         if (o.order_group.order_type == t if t else not o.order_group.order_type)]

    _refs = lambda rows: order_references(
        rows, page, page_size, search=search,
        batches_ever_by_group=batches_ever_by_group)

    sets = {
        "orders": _refs(orders),
        "delivered": _refs(delivered),
        "export": _refs(by_type("Export")),
        "local": _refs(by_type("Local")),
        "not_stated": _refs(by_type(None)),
    }
    if undated is not None:
        sets["undated"] = _refs(undated)
    return sets


def packing_sets(packages, packed_status, page=None, page_size=None, search=None,
                 batches_ever_by_group=None, packed_lines=None):


    batches = {}
    for package in packages:
        batch = package.consignment
        if batch is not None and batch.id not in batches:
            batches[batch.id] = batch
    batches = list(batches.values())
    packed_orders = [b for b in batches if b.packing_status == packed_status]

    _orders = lambda rows, badge=None: order_references(
        rows, page, page_size, badge=badge, search=search,
        batches_ever_by_group=batches_ever_by_group)


    _lines = lambda rows, badge=None: package_references(
        rows, page, page_size, badge=badge, search=search,
        batches_ever_by_group=batches_ever_by_group)

    delay_by_line = {p.id: on_time_packing_days(p.consignment) for p in packages}
    measured_delay = [p for p in packages if delay_by_line[p.id] is not None]
    on_time = [p for p in measured_delay if delay_by_line[p.id] <= 0]
    delayed = [p for p in measured_delay if delay_by_line[p.id] > 0]
    rfd_lateness_by_line = {p.id: rfd_lateness_days(p.consignment) for p in packages}
    rfd_late = [p for p in packages if rfd_lateness_by_line[p.id] is not None]
    material_delay_by_line = {p.id: material_delay_days(p.consignment) for p in packages}
    material_late = [p for p in packages
                     if material_delay_by_line[p.id] is not None
                     and material_delay_by_line[p.id] > 0]
    
    missing_rfd = [b for b in batches if b.first_rfd_date is None]
    comparable_cost = [b for b in batches
                       if b.quoted_packing_cost is not None and b.packing_cost is not None]

    sets = {
        "packages": package_references(
            packages, page, page_size, search=search,
            batches_ever_by_group=batches_ever_by_group),
        "packed": order_references(
            packed_orders, page, page_size, search=search,
            batches_ever_by_group=batches_ever_by_group),
        "on_time_packing": _lines(
            on_time, badge=lambda p: f"{delay_by_line[p.id]} days"),
        "delayed_packing": _lines(
            delayed, badge=lambda p: f"{delay_by_line[p.id]} days"),
        "rfd_lateness": _lines(
            rfd_late, badge=lambda p: f"{rfd_lateness_by_line[p.id]} days"),
        "missing_rfd_dates": _orders(missing_rfd),
        "packing_material_delays": _lines(
            material_late, badge=lambda p: f"{material_delay_by_line[p.id]} days"),
        "cost_savings": _orders(
            comparable_cost,
            badge=lambda b: _money(b.quoted_packing_cost - b.packing_cost)),
    }
    if packed_lines is not None:


        sets["packed_packages"] = package_references(
            packed_lines, page, page_size, search=search,
            batches_ever_by_group=batches_ever_by_group)
    return sets


def transport_sets(jobs, status_of, delivered, in_progress,
                   inbound=None, outbound=None, intrafactory=None,
                   page=None, page_size=None, search=None):
    sets = {
        "jobs": job_references(jobs, page, page_size, search=search),
        "delivered": job_references(
            [j for j in jobs if status_of(j) == delivered], page, page_size, search=search),
        "in_progress": job_references(
            [j for j in jobs if status_of(j) == in_progress], page, page_size, search=search),
    }


    if inbound is not None:
        sets["inbound"] = job_references(
            [j for j in jobs if j.movement_type == inbound], page, page_size, search=search)
    if outbound is not None:
        sets["outbound"] = job_references(
            [j for j in jobs if j.movement_type == outbound], page, page_size, search=search)
    if intrafactory is not None:
        sets["intrafactory"] = job_references(
            [j for j in jobs if j.movement_type == intrafactory], page, page_size, search=search)
    return sets
