from decimal import Decimal

from app.enums import VehicleTrackingStatus, MovementType, UNDISPATCHED_STATUSES


from app.logistics.helpers import total_package_count
from app.logistics.helpers import rfd_lateness_days as _rfd_lateness_days
from app.logistics.helpers import on_time_packing_days as _on_time_packing_days
from app.logistics.helpers import packing_material_mfg_delay_days as _material_delay_days
from app.logistics.helpers import arrival_delay_days as _arrival_delay_days


from app.dashboard.logistics.helpers import UNCLASSIFIED
from app.dashboard.logistics.countries import canonical_country, place_kind


DELIVERED = "Delivered"


def _num(value):
    return value if value is not None else Decimal("0")


COST_FIELDS = [
    "packing_cost", "transportation_charges", "container_detention", "insurance",
    "trucking_lhr_to_khi", "fumigation_cost", "lashing", "hub_charges",
    "hub_container_movement", "custom_clearance_charges", "port_charges",
    "dhl_charges", "sea_air_freight", "fob_charges",
    "lolo_yard_charges", "dump_at_yard", "dumping_freight", "weighment_charges", "loading_unloading_charges", "port_return_charges", "port_storage_charges",
]


STAGE_PRE = "Pre-Shipment"
STAGE_TRANSIT = "In Transit"
STAGE_CUSTOMS = "Customs"
STAGE_DELIVERED = "Delivered"
SHIPMENT_STAGES = [STAGE_PRE, STAGE_TRANSIT, STAGE_CUSTOMS, STAGE_DELIVERED]

_STAGE_MAP = {
    "delivered": STAGE_DELIVERED,
    "at port": STAGE_CUSTOMS,
    "at hub": STAGE_CUSTOMS,
    "on water": STAGE_TRANSIT,
    "sailing": STAGE_TRANSIT,
    "transportation": STAGE_TRANSIT,
    "under shipping arrangement": STAGE_TRANSIT,
    "gate out": STAGE_TRANSIT,
}


def total_logistics_cost(order):
    total = Decimal("0")
    for field in COST_FIELDS:
        total += _num(getattr(order, field))
    return total


def order_gross_weight(order):


    total = Decimal("0")
    for pkg in order.packages:
        if not pkg.is_deleted and pkg.box_gross_weight is not None:
            total += pkg.box_gross_weight
    return total


def cost_per_kg(order):
    weight = order_gross_weight(order)
    if weight <= 0:
        return None
    return total_logistics_cost(order) / weight


def shipment_stage(order):
    status = (order.current_status or "").strip().lower()
    return _STAGE_MAP.get(status, STAGE_PRE)


def shipments_kpis(orders):
    delivered = 0
    not_yet_linked = 0
    countries = set()

    for order in orders:
        if order.current_status == DELIVERED:
            delivered += 1
        if not order.order_group.mo_no:            
            not_yet_linked += 1
        
        
        country = canonical_country(order.order_group.origin_country)
        if country:
            countries.add(country)

    return {
        "shipments_shown": len(orders),
        "delivered": delivered,
        "not_yet_linked": not_yet_linked,
        "countries": len(countries),
    }


COST_BREAKDOWN_FIELDS = [
    ("packing_cost", "Packing Cost"),
    ("trucking_lhr_to_khi", "LHR ~ KHI"),
    ("fumigation_cost", "Fumigation"),
    ("lashing", "Lashing"),
    ("hub_charges", "HUB Cost"),
    ("hub_container_movement", "HUB ~ Port"),
    ("custom_clearance_charges", "Clearance Cost"),
    ("port_charges", "Wharfage"),
    ("dhl_charges", "DHL Charges"),
    ("insurance", "Insurance"),
    ("sea_air_freight", "Sea Freight"),
    ("container_detention", "Detention"),
    ("lolo_yard_charges", "LOLO + Yard Charges"),
    ("dump_at_yard", "Dump At Yard"),
    ("dumping_freight", "Dumping Freight"),
    ("weighment_charges", "Weighment Charges"),
    ("loading_unloading_charges", "Loading/Unloading/Stuffing/Lifters"),
    ("port_return_charges", "Port Return Charges"),
    ("port_storage_charges", "Port Storage Charges"),
]


def cost_breakdown(orders):


    rows = []
    for field, label in COST_BREAKDOWN_FIELDS:
        total = Decimal("0")
        basis = 0
        for order in orders:
            value = getattr(order, field)
            total += _num(value)
            if value is not None:
                basis += 1
        rows.append({"field": field, "label": label, "total": total, "basis": basis})
    return rows


def destinations(orders, limit=8):


    rows = {}
    for order in orders:
        raw = order.order_group.origin_country
        country = canonical_country(raw)
        if not country:
            continue
        entry = rows.setdefault(country, {
            "shipments": 0, "costable": 0,
            "kg": Decimal("0"), "cost": Decimal("0"), "named": {},
        })
        entry["shipments"] += 1

        kind = place_kind(raw)
        if kind != "country":
            
            
            written = " ".join(str(raw).split())
            seen = entry["named"].setdefault(written, {"kind": kind, "shipments": 0})
            seen["shipments"] += 1

        weight, cost = order_gross_weight(order), total_logistics_cost(order)
        if weight > 0 and cost > 0:
            entry["costable"] += 1
            entry["kg"] += weight
            entry["cost"] += cost

    out = []
    for name, e in rows.items():
        out.append({
            "country": name,
            "shipments": e["shipments"],
            "costable": e["costable"],
            "tonnes": round(float(e["kg"]) / 1000, 1) if e["kg"] else None,
            "cost_per_kg": (round(float(e["cost"] / e["kg"]), 1)
                            if e["kg"] else None),


            "cost": round(float(e["cost"]), 2) if e["cost"] else None,
            "named_as": sorted(
                ({"name": k, "kind": v["kind"], "shipments": v["shipments"]}
                 for k, v in e["named"].items()),
                key=lambda r: -r["shipments"]),
        })


    out.sort(key=lambda r: (-r["shipments"], r["country"]))

    stated = sum(r["shipments"] for r in out)
    return {
        "rows": out,
        "top": [r["country"] for r in out[:limit]],
        "destinations": len(out),
        "shipments_placed": stated,
        "population": len(orders),
        
        
        "unstated": len(orders) - stated,
    }


def is_dispatched(order):
    return order.actual_arrival_date is not None


def arrival_delay_days(order):
    
    
    return _arrival_delay_days(order)


def _pct(part, whole, digits=1):
    if not whole:
        return None
    return round((part / whole) * 100, digits)


def dispatch_kpis(orders):
    dispatched = 0
    weight = Decimal("0")
    on_time = 0
    delayed = 0
    delay_days = []

    for order in orders:
        if is_dispatched(order):
            dispatched += 1
            weight += order_gross_weight(order)

        days = arrival_delay_days(order)
        if days is None:
            continue
        if days > 0:
            delayed += 1
            delay_days.append(days)
        else:
            on_time += 1

    measured = on_time + delayed

    return {
        "total_dispatches": dispatched,
        
        
        "total_weight_dispatched_kg": weight,
        "on_time_dispatches": on_time,
        "delayed_dispatches": delayed,
        "on_time_pct": _pct(on_time, measured),
        "basis": measured,
        "avg_days_late": round(sum(delay_days) / len(delay_days), 1) if delay_days else None,
    }


UNASSIGNED = "Unassigned"


def dispatch_by_segment(orders, segment_fn=None):
    segment_fn = segment_fn or (lambda o: o.order_group.department)
    stats = {}
    segmented = 0
    unsegmented = 0

    for order in orders:
        days = arrival_delay_days(order)
        if days is None:
            continue

        segment = segment_fn(order)
        if segment:
            segmented += 1
        else:
            unsegmented += 1

        entry = stats.setdefault(
            segment or UNASSIGNED,
            {"total": 0, "on_time": 0, "delayed": 0},
        )
        entry["total"] += 1
        if days > 0:
            entry["delayed"] += 1
        else:
            entry["on_time"] += 1

    rows = [
        {
            "segment": segment,
            "total": entry["total"],
            "on_time": entry["on_time"],
            "delayed": entry["delayed"],
            "on_time_pct": _pct(entry["on_time"], entry["total"]),
        }
        for segment, entry in stats.items()
    ]
    rows.sort(key=lambda r: r["total"], reverse=True)

    return {
        "rows": rows,
        "segmented": segmented,
        "unsegmented": unsegmented,
        "has_segmentation": segmented > 0,
    }


CONTAINER_TYPES = (
    "20' Dry", "40' Dry", "40' High Cube", "20' Open Top", "40' Open Top",
    "Flat Rack", "Flat Rack OW", "40' Out of Gauge", "LCL", "AIR",
)

def container_freight(order):


    return order.sea_air_freight or Decimal("0")


CONTAINER_TYPE_ALIASES = {
    "20' standard": "20' Dry",
    "40' standard": "40' Dry",
    "20' flat rack": "Flat Rack",
    "40' flat rack": "Flat Rack",
}


def canonical_container_type(raw):


    if not raw:
        return None
    text = raw.strip()
    alias = CONTAINER_TYPE_ALIASES.get(text.lower())
    if alias:
        return alias
    for known in CONTAINER_TYPES:
        if known.lower() == text.lower():
            return known
    return None


def container_type_usage(orders):


    rows = {}
    excluded = {}
    total = 0
    multi_type = 0
    with_containers = 0
    for order in orders:


        live = [c for c in order.containers if not c.is_deleted]
        if not live:
            continue

        types = set()
        for container in live:
            label = canonical_container_type(container.container_type)
            if label is None:
                key = (container.container_type or "").strip() or "(unspecified)"
                excluded[key] = excluded.get(key, 0) + 1
                continue
            total += 1
            entry = rows.setdefault(label, {
                "containers": 0, "batches": 0, "costable": 0, "weighed": 0,


                "kg": Decimal("0"), "rate_kg": Decimal("0"),
                "cost": Decimal("0"),
            })
            entry["containers"] += 1
            types.add(label)

        if types:
            with_containers += 1
        if len(types) > 1:
            multi_type += 1


        weight, cost = order_gross_weight(order), container_freight(order)
        for label in types:
            entry = rows[label]
            entry["batches"] += 1


            if weight > 0:
                entry["weighed"] += 1
                entry["kg"] += weight
            if weight > 0 and cost > 0:
                entry["costable"] += 1
                entry["rate_kg"] += weight
                entry["cost"] += cost

    out = []
    for label, e in rows.items():
        out.append({
            "container_type": label,
            "containers": e["containers"],
            "share_pct": _pct(e["containers"], total),
            "batches": e["batches"],
            "costable": e["costable"],


            "weighed": e["weighed"],
            "tonnes": round(float(e["kg"]) / 1000, 1) if e["kg"] else None,


            "cost_per_kg": (round(float(e["cost"] / e["rate_kg"]), 1)
                            if e["rate_kg"] else None),
        })
    
    
    out.sort(key=lambda r: r["containers"], reverse=True)

    return {
        "total": total,
        "rows": out,
        
        "excluded": sorted(
            ({"container_type": k, "containers": n} for k, n in excluded.items()),
            key=lambda r: r["containers"], reverse=True),
        "excluded_total": sum(excluded.values()),
        "multi_type_batches": multi_type,


        "batches_with_containers": with_containers,
        "population": len(orders),


        "cost_basis": "Sea/Air Freight (Actual)",
    }


DELAY_THRESHOLD_DAYS = 7


def customer_delays(orders, threshold_days=DELAY_THRESHOLD_DAYS, limit=10):
    stats = {}

    for order in orders:
        days = arrival_delay_days(order)
        if days is None or days <= threshold_days:
            continue

        entry = stats.setdefault(
            order.order_group.customer_name or "(no customer)",
            {"orders": 0, "days": 0, "worst": 0},
        )
        entry["orders"] += 1
        entry["days"] += days
        entry["worst"] = max(entry["worst"], days)

    rows = [
        {
            "customer": customer,
            "delayed_orders": entry["orders"],
            "avg_days_late": round(entry["days"] / entry["orders"], 1),
            "worst_days_late": entry["worst"],
        }
        for customer, entry in stats.items()
    ]
    rows.sort(key=lambda r: r["avg_days_late"], reverse=True)

    return {"threshold_days": threshold_days, "customers": len(rows), "rows": rows[:limit]}


PACKED = "Packed"


def _batches_of(packages):
    seen = {}
    for package in packages:
        batch = package.consignment
        if batch is not None and batch.id not in seen:
            seen[batch.id] = batch
    return list(seen.values())


def on_time_packing_days(batch):


    return _on_time_packing_days(batch)


def rfd_lateness_days(batch):


    return _rfd_lateness_days(batch)


def material_delay_days(batch):
    return _material_delay_days(batch)


def packing_kpis(packages, packed_lines=None):
    batches = _batches_of(packages)
    total_cost = sum((_num(b.packing_cost) for b in batches), Decimal("0"))


    orders_packed = sum(1 for b in batches if b.packing_status == PACKED)
    categories = {b.order_group.department for b in batches if b.order_group.department}


    delays = [d for d in (on_time_packing_days(p.consignment) for p in packages)
              if d is not None]
    on_time_count = sum(1 for d in delays if d <= 0)
    delayed_count = sum(1 for d in delays if d > 0)

    missing_rfd_dates = sum(1 for b in batches if b.first_rfd_date is None)


    rfd_lateness = [d for d in (rfd_lateness_days(p.consignment) for p in packages)
                    if d is not None]
    avg_rfd_lateness = round(sum(rfd_lateness) / len(rfd_lateness), 1) if rfd_lateness else None

    material_delays = [d for d in (material_delay_days(p.consignment) for p in packages)
                       if d is not None]
    packing_material_delays = sum(1 for d in material_delays if d > 0)
    
    
    material_on_time = len(material_delays) - packing_material_delays


    rfd_on_time = sum(1 for d in rfd_lateness if d <= 0)

    return {


        "total_packages": total_package_count(packed_lines if packed_lines is not None else packages),
        
        
        "packing_jobs_shown": len(packages),
        "orders_packed": orders_packed,
        "orders": len(batches),
        "total_cost": total_cost,
        "categories": len(categories),


        "on_time_count": on_time_count,
        "delayed_count": delayed_count,
        "on_time_pct": _pct(on_time_count, len(delays)),
        "delayed_pct": _pct(delayed_count, len(delays)),
        "delay_basis": len(delays),
        "missing_rfd_dates": missing_rfd_dates,
        "avg_rfd_lateness_days": avg_rfd_lateness,
        "rfd_lateness_basis": len(rfd_lateness),
        "rfd_adherence_pct": _pct(rfd_on_time, len(rfd_lateness)),
        "packing_material_delays": packing_material_delays,
        "packing_material_delay_basis": len(material_delays),
        "packing_material_readiness_pct": _pct(material_on_time, len(material_delays)),
    }


def packing_on_time_trend(packages):
    months = {}
    for package in packages:
        batch = package.consignment
        if batch is None or batch.packing_date is None:
            continue
        days = on_time_packing_days(batch)
        if days is None:
            continue
        key = batch.packing_date.strftime("%Y-%m")
        row = months.setdefault(key, {"on_time": 0, "delayed": 0})
        row["on_time" if days <= 0 else "delayed"] += 1

    rows = []
    for key in sorted(months):
        on_time = months[key]["on_time"]
        delayed = months[key]["delayed"]
        measured = on_time + delayed
        rows.append({
            "label": key,
            "measured": measured,
            "on_time": on_time,
            "delayed": delayed,
            "on_time_pct": _pct(on_time, measured),
            "delayed_pct": _pct(delayed, measured),
        })
    return rows


NOT_YET_PACKED_STATUSES = UNDISPATCHED_STATUSES


def _plural(n, one, many):
    return one if n == 1 else many


def packing_data_notes(batches, cover, all_data):

    from app.dashboard.data_quality import (
        coverage_note, note, collect, INFO, WARNING,
    )

    notes = []
    packed = [b for b in batches if b.packing_date is not None]

    if all_data:
        undated = [b for b in batches if b.packing_date is None]
        not_packed = sum(1 for b in undated if b.current_status in NOT_YET_PACKED_STATUSES)
        past = len(undated) - not_packed
    elif cover["date_field"] == "packed date":
        undated_total = cover["rows_total"] - cover["rows_dated"]
        not_packed = cover.get("undated_not_packed", 0)
        past = undated_total - not_packed
    else:
        
        not_packed = past = 0
        notes.append(coverage_note(
            cover["rows_dated"], cover["rows_total"], "batches", cover["date_field"],
            "Batches with no such date fall in no period at all.",
        ))

    where = ("included in every total and breakdown, but not in Avg Packing Delay"
             if all_data else "they fall in no period")
    if not_packed:
        notes.append(note(INFO,
            f"{not_packed:,} {_plural(not_packed, 'batch is', 'batches are')} not packed yet "
            f"(no packing date expected) — {where}."))
    if past:
        notes.append(note(WARNING,
            f"{past:,} {_plural(past, 'batch has', 'batches have')} moved past packing "
            f"but no packing date entered — {where}."))

    
    measured = sum(1 for b in packed if b.first_rfd_date is not None)
    if packed and measured < len(packed):
        notes.append(note(INFO,
            f"Avg Packing Delay is measured over {measured:,} of {len(packed):,} packed "
            f"batches — the other {len(packed) - measured:,} have no First RFD."))

    costed = [b for b in packed if b.packing_cost is not None]
    notes.append(coverage_note(
        len(costed), len(packed), "packed batches", "an actual packing cost",
        "Cost totals cover only the batches that recorded one.",
    ))
    quoted = sum(1 for b in packed if b.quoted_packing_cost is not None)
    both = sum(1 for b in costed if b.quoted_packing_cost is not None)
    if packed and both < len(packed):
        if both:
            notes.append(note(INFO,
                f"Packing savings rest on {both:,} {_plural(both, 'batch', 'batches')} with both "
                f"a quoted and an actual cost ({quoted:,} of {len(packed):,} packed batches "
                f"have a quoted cost)."))
        else:
            notes.append(note(WARNING,
                "Packing savings are unavailable: no packed batch has both a quoted and an "
                f"actual cost ({quoted:,} have a quoted cost). Reported as unavailable, "
                "not as zero."))
    zero = sum(1 for b in costed if b.packing_cost == 0)
    if zero:
        notes.append(note(INFO,
            f"{zero:,} {_plural(zero, 'batch records', 'batches record')} a packing cost of 0 — "
            "counted as Rs 0 in the total. Check whether it was nil or simply not entered."))

    return collect(*notes)


def packing_cost_kpis(packages):
    total_weight = Decimal("0")
    weighed = 0
    weight_by_batch = {}
    for package in packages:
        weight = package.box_gross_weight
        if weight is not None:
            total_weight += weight
            weighed += 1
            if package.consignment is not None:
                weight_by_batch[package.consignment.id] = weight_by_batch.get(package.consignment.id, Decimal("0")) + weight

    quoted_total = Decimal("0")
    quoted_count = 0
    actual_total = Decimal("0")
    actual_count = 0
    
    
    comparable_saving = Decimal("0")
    comparable_weight = Decimal("0")
    comparable_count = 0

    batches = _batches_of(packages)
    for batch in batches:
        quoted = batch.quoted_packing_cost
        actual = batch.packing_cost
        if quoted is not None:
            quoted_total += quoted
            quoted_count += 1
        if actual is not None:
            actual_total += actual
            actual_count += 1
        if quoted is not None and actual is not None:
            comparable_saving += quoted - actual
            comparable_count += 1
            comparable_weight += weight_by_batch.get(batch.id, Decimal("0"))

    avg_saving_per_kg = (
        comparable_saving / comparable_weight if comparable_weight > 0 else None
    )

    return {
        
        "total_packages": total_package_count(packages),
        "package_rows": len(packages),
        "total_weight_kg": total_weight,


        "packages_with_weight": weighed,

        "batches": len(batches),
        "total_quoted_cost": quoted_total,
        "batches_with_quoted_cost": quoted_count,
        "total_actual_cost": actual_total,
        "batches_with_actual_cost": actual_count,

        "total_savings": comparable_saving if comparable_count else None,
        "avg_saving_per_kg": avg_saving_per_kg,
        "savings_basis": comparable_count,
    }


def package_gross_weight(package):


    return package.box_gross_weight


def packing_by_works(packages):
    lines = {}
    weight = {}
    weighed = {}
    batch_ids = {}
    for package in packages:
        batch = package.consignment
        if batch is None:
            continue
        kg = package_gross_weight(package)
        for works in (batch.packing_works or []):
            if not works:
                continue
            lines[works] = lines.get(works, 0) + 1
            batch_ids.setdefault(works, set()).add(batch.id)
            if kg:
                weight[works] = weight.get(works, Decimal("0")) + kg
                weighed[works] = weighed.get(works, 0) + 1

    rows = [{
        "label": works,
        "value": count,
        "batches": len(batch_ids[works]),
        
        
        "amount": round(float(weight.get(works, 0)), 2),
        "amount_basis": weighed.get(works, 0),
    } for works, count in lines.items()]
    rows.sort(key=lambda r: r["value"], reverse=True)

    multi = {b.id for b in _batches_of(packages)
             if len(b.packing_works or []) > 1}
    return {
        "rows": rows,
        "lines": len(packages),
        "batches": len(_batches_of(packages)),
        "multi_works_batches": len(multi),


        "lines_without_works": sum(
            1 for p in packages
            if p.consignment is None or not (p.consignment.packing_works or [])),
    }


def packing_cost_per_kg(packages):
    weight_by_batch = {}
    for package in packages:
        batch = package.consignment
        kg = package_gross_weight(package)
        if batch is None or not kg:
            continue
        weight_by_batch[batch.id] = weight_by_batch.get(batch.id, Decimal("0")) + kg

    cost = {}
    weight = {}
    batches = {}
    for batch in _batches_of(packages):
        kg = weight_by_batch.get(batch.id, Decimal("0"))
        amount = batch.packing_cost
        
        
        if not amount or kg <= 0:
            continue
        for works in (batch.packing_works or []):
            if not works:
                continue
            cost[works] = cost.get(works, Decimal("0")) + amount
            weight[works] = weight.get(works, Decimal("0")) + kg
            batches[works] = batches.get(works, 0) + 1

    rows = [{
        "label": works,
        
        "value": round(float(cost[works] / weight[works]), 2),
        "cost": round(float(cost[works]), 2),
        "weight_kg": round(float(weight[works]), 2),


        "basis": batches[works],
    } for works in cost]
    rows.sort(key=lambda r: r["value"], reverse=True)

    total_cost = sum(cost.values(), Decimal("0"))
    total_weight = sum(weight.values(), Decimal("0"))
    return {
        "rows": rows,
        
        "comparable_batches": sum(
            1 for b in _batches_of(packages)
            if b.packing_cost and weight_by_batch.get(b.id, Decimal("0")) > 0),
        "batches": len(_batches_of(packages)),
        "multi_works_batches": sum(
            1 for b in _batches_of(packages) if len(b.packing_works or []) > 1),
        
        
        "overall": round(float(total_cost / total_weight), 2) if total_weight > 0 else None,
    }


TRANSPORT_BOOKED = "Booked"
TRANSPORT_IN_PROGRESS = "In Progress"
TRANSPORT_DELIVERED = "Delivered"
TRANSPORT_STATUSES = [TRANSPORT_BOOKED, TRANSPORT_IN_PROGRESS, TRANSPORT_DELIVERED]


def transport_status(job):
    
    active = [v for v in job.vehicles if not v.is_deleted]
    if not active:
        return TRANSPORT_BOOKED
    if all(v.tracking_status == VehicleTrackingStatus.DELIVERED.value for v in active):
        return TRANSPORT_DELIVERED
    return TRANSPORT_IN_PROGRESS


def _job_link(job, links):


    if job.source != "from-logistics" or not job.source_ref:
        return None

    if len([s for s in job.sources if not s.is_deleted]) > 1:
        return None

    return links.get(job.source_ref)


def job_customer(job, links):
    link = _job_link(job, links)
    return link.get("customer") if link else None


def job_province(job, links):
    link = _job_link(job, links)
    return link.get("province") if link else None


def job_city(job, links):
    link = _job_link(job, links)
    return link.get("city") if link else None


def freight_savings(job):


    return job_savings(job)[0]


def job_savings(job):


    total = Decimal("0")
    trucks = 0

    for vehicle in job.vehicles:
        if vehicle.is_deleted:
            continue
        quoted, actual = comparable_freight(vehicle)
        if quoted is None or actual is None or quoted == 0 or actual == 0:
            continue
        total += quoted - actual
        trucks += 1

    return total, trucks


def comparable_freight(vehicle):


    if vehicle.comparable_quoted_freight is None and vehicle.comparable_actual_freight is None:
        return vehicle.quoted_freight, vehicle.actual_freight
    return vehicle.comparable_quoted_freight, vehicle.comparable_actual_freight


def transport_kpis(jobs):
    delivered = 0
    in_progress = 0
    total_savings = Decimal("0")

    for job in jobs:
        status = transport_status(job)
        if status == TRANSPORT_DELIVERED:
            delivered += 1
        elif status == TRANSPORT_IN_PROGRESS:
            in_progress += 1
        total_savings += freight_savings(job)

    return {
        "jobs_shown": len(jobs),
        "delivered": delivered,
        "in_progress": in_progress,
        "total_savings": total_savings,
    }


MOVEMENT_INBOUND = MovementType.INBOUND.value
MOVEMENT_OUTBOUND = MovementType.OUTBOUND.value
MOVEMENT_INTRAFACTORY = MovementType.INTRAFACTORY.value


def freight_by_movement(jobs):


    buckets = {}
    for job in jobs:
        key = job.movement_type or UNCLASSIFIED
        bucket = buckets.setdefault(key, {"movement_type": key, "jobs": 0, "actual_freight": Decimal("0")})
        bucket["jobs"] += 1
        bucket["actual_freight"] += _num(job.actual_freight)
    rows = list(buckets.values())
    rows.sort(key=lambda r: r["actual_freight"], reverse=True)
    return rows


BILTY_CLEARED = "Cleared"
BILTY_NOT_CLEARED = "Not cleared (IRS pays)"
BILTY_CUSTOMER = "Customer pays"


BILTY_NO_TERM = "Payment term not recorded"
BILTY_ORDER = [BILTY_CLEARED, BILTY_NOT_CLEARED, BILTY_CUSTOMER, BILTY_NO_TERM]

IRS_PAYS = "IRS to pay"


def bilty_cleared(job):


    value = (job.bill_builty_status or "").strip().lower()
    return value == "yes"


def bilty_state(job):

    if bilty_cleared(job):
        return BILTY_CLEARED
    if job.payment_term == IRS_PAYS:
        return BILTY_NOT_CLEARED
    if job.payment_term:
        return BILTY_CUSTOMER
    return BILTY_NO_TERM


def bilty_split(jobs):


    counts = {name: 0 for name in BILTY_ORDER}
    by_movement = {}
    present = set()

    for job in jobs:
        state = bilty_state(job)
        counts[state] += 1
        movement = job.movement_type or UNCLASSIFIED
        present.add(movement)
        by_movement.setdefault(movement, {n: 0 for n in BILTY_ORDER})[state] += 1

    rows = [{"label": name, "value": counts[name]}
            for name in BILTY_ORDER if counts[name]]


    states = [{"name": name, "key": _series_key("state", name)}
              for name in BILTY_ORDER if counts[name]]

    
    order = [m.value for m in MovementType] + [UNCLASSIFIED]

    def rate(bucket):
        chased = bucket[BILTY_CLEARED] + bucket[BILTY_NOT_CLEARED]
        return (round(100 * bucket[BILTY_CLEARED] / chased, 1) if chased else None,
                bucket[BILTY_CLEARED], chased)

    movement_rows = []
    for name in order:
        if name not in present:
            continue
        bucket = by_movement[name]
        pct, cleared, chased = rate(bucket)
        row = {
            "label": name,
            "trips": sum(bucket.values()),
            "cleared": cleared,
            "chased": chased,
            "cleared_pct": pct,
        }
        
        
        for state in states:
            row[state["key"]] = bucket[state["name"]]
        movement_rows.append(row)


    overall_pct, cleared, chased = rate(counts)
    return {
        "rows": rows,
        "by_movement": movement_rows,
        "states": states,
        "trips": len(jobs),
        "cleared": cleared,
        "chased": chased,
        "cleared_pct": overall_pct,
    }


def trucking_savings_monthly(jobs):
    months = {}
    present = set()
    total = Decimal("0")
    trips = 0
    undated = 0

    for job in jobs:
        saving, trucks = job_savings(job)
        if not trucks:
            continue
        trips += 1
        total += saving
        when = job.execution_date
        if when is None:
            undated += 1
            continue
        movement = job.movement_type or UNCLASSIFIED
        present.add(movement)
        row = months.setdefault(when.strftime("%Y-%m"), {
            "savings": Decimal("0"), "trips": 0,
            "by_savings": {}, "by_trips": {},
        })
        row["savings"] += saving
        row["trips"] += 1
        row["by_savings"][movement] = (row["by_savings"].get(movement, Decimal("0"))
                                       + saving)
        row["by_trips"][movement] = row["by_trips"].get(movement, 0) + 1


    order = [m.value for m in MovementType] + [UNCLASSIFIED]
    movements = [{
        "name": name,
        "savings_key": _series_key("savings", name),
        "trips_key": _series_key("trips", name),
    } for name in order if name in present]

    rows = []
    for key in sorted(months):
        month = months[key]
        row = {
            "label": key,
            "savings": round(float(month["savings"]), 2),
            "trips": month["trips"],
        }
        for movement in movements:
            name = movement["name"]
            
            
            row[movement["savings_key"]] = round(
                float(month["by_savings"].get(name, 0)), 2)
            row[movement["trips_key"]] = month["by_trips"].get(name, 0)
        rows.append(row)

    return {
        "rows": rows,
        "movements": movements,
        "total": round(float(total), 2),
        
        
        "trips": trips,
        "undated": undated,
    }


def _series_key(prefix, name):
    return prefix + "_" + "".join(c if c.isalnum() else "_" for c in name)


def trucking_monthly(jobs):


    months = {}
    undated = 0
    present = set()
    for job in jobs:
        when = job.execution_date
        if when is None:
            undated += 1
            continue
        movement = job.movement_type or UNCLASSIFIED
        present.add(movement)
        row = months.setdefault(when.strftime("%Y-%m"), {
            "trips": 0, "freight": Decimal("0"), "basis": 0,
            "by_trips": {}, "by_freight": {},
        })
        row["trips"] += 1
        row["freight"] += _num(job.actual_freight)
        if job.actual_freight:
            row["basis"] += 1
        row["by_trips"][movement] = row["by_trips"].get(movement, 0) + 1
        row["by_freight"][movement] = (row["by_freight"].get(movement, Decimal("0"))
                                       + _num(job.actual_freight))


    order = [m.value for m in MovementType] + [UNCLASSIFIED]
    movements = [{
        "name": name,
        "trips_key": _series_key("trips", name),
        "freight_key": _series_key("freight", name),
    } for name in order if name in present]

    rows = []
    for key in sorted(months):
        month = months[key]
        row = {
            "label": key,
            "trips": month["trips"],
            "freight": round(float(month["freight"]), 2),
            
            "freight_basis": month["basis"],
        }


        for movement in movements:
            name = movement["name"]
            row[movement["trips_key"]] = month["by_trips"].get(name, 0)
            row[movement["freight_key"]] = round(
                float(month["by_freight"].get(name, 0)), 2)
        rows.append(row)

    return {
        "rows": rows,
        "movements": movements,
        "trips": len(jobs),
        "undated": undated,
    }


def count_split(items, label_fn, order=None, amount_fn=None):


    counts = {}
    amounts = {}
    bases = {}
    for item in items:
        label = label_fn(item)
        if not label:
            continue
        counts[label] = counts.get(label, 0) + 1
        if amount_fn is not None:
            value = amount_fn(item) or 0
            if value:
                amounts[label] = amounts.get(label, 0) + value
                bases[label] = bases.get(label, 0) + 1

    def row(lbl):
        out = {"label": lbl, "value": counts[lbl]}
        if amount_fn is not None:
            out["amount"] = round(float(amounts.get(lbl, 0)), 2)
            out["amount_basis"] = bases.get(lbl, 0)
        return out

    if order is not None:
        return [row(lbl) for lbl in order if counts.get(lbl)]

    rows = [row(lbl) for lbl in counts]
    rows.sort(key=lambda r: r["value"], reverse=True)
    return rows
