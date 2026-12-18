from datetime import date
from decimal import Decimal

from app.dashboard.references import paginate, search_filter

from app.dashboard.period import build_trend
from app.enums import Status
from app.imports.demand_dates import earliest_required_date
from app.imports.order_view import (
    line_category, line_item_master, line_item_name,
    line_effective_unit_price, order_branch_name, order_exchange_rate, order_origin,
    order_supplier_id, order_supplier_name, reference_label,
    reference_label_from,
    order_type,
)
from app.dashboard.imports.factories import FACTORY_ORDER, factory_code


CLOSED_STATUS = Status.ARRIVED_AT_WORKS.value
UNDER_CLEARANCE_STATUS = Status.UNDER_CUSTOM_CLEARANCE.value


STORED = "stored"
COMPUTED = "computed"
UNVALUED = "unvalued"


def computed_value_pkr(consignment):


    foreign_total = Decimal("0")
    priced = False

    for item in consignment.items:
        if item.is_deleted:
            continue
        rate_per_unit = line_effective_unit_price(item)
        if item.quantity is not None and rate_per_unit is not None:
            foreign_total += item.quantity * rate_per_unit
            priced = True

    if not priced or order_exchange_rate(consignment) is None:
        return None

    return foreign_total * order_exchange_rate(consignment)


def value_basis(consignment):

    if consignment.pkr_total is not None:
        return STORED
    return COMPUTED if computed_value_pkr(consignment) is not None else UNVALUED


def consignment_value_pkr(consignment):


    if consignment.pkr_total is not None:
        return consignment.pkr_total

    return computed_value_pkr(consignment) or Decimal("0")


def value_data_notes(consignments):


    from app.dashboard.data_quality import coverage_note, note, collect, WARNING

    total = len(consignments)
    if not total:
        return []

    computed = sum(1 for c in consignments if value_basis(c) == COMPUTED)
    unvalued = sum(1 for c in consignments if value_basis(c) == UNVALUED)

    return collect(
        coverage_note(
            total - unvalued, total, "consignments shown", "a value",
            "The rest contribute nothing to the money figures.",
        ),
        note(WARNING, (
            f"{computed} of {total} consignments have no booked PKR total, so "
            f"their value was rebuilt from the item lines (quantity x unit price "
            f"at the booked rate). The rest use the figure finance booked."
        )) if computed else None,
    )


def kpis(consignments):
    total_value = Decimal("0")
    open_count = 0
    under_clearance = 0
    suppliers = set()

    for consignment in consignments:
        total_value = total_value + consignment_value_pkr(consignment)

        if consignment.current_status != CLOSED_STATUS:
            open_count = open_count + 1

        if consignment.current_status == UNDER_CLEARANCE_STATUS:
            under_clearance = under_clearance + 1


        supplier_id = order_supplier_id(consignment)
        if supplier_id is not None:
            suppliers.add(supplier_id)

    return {
        "total_value_pkr": total_value,
        "consignments_shown": len(consignments),
        "open": open_count,
        "under_clearance": under_clearance,
        "suppliers": len(suppliers)
    }


def value_by(consignments, key_fn, limit=None):


    stats = {}

    for consignment in consignments:
        label = key_fn(consignment)

        if not label:
            continue

        entry = stats.setdefault(label, {"count": 0, "value": Decimal("0")})
        entry["count"] += 1
        entry["value"] += consignment_value_pkr(consignment)

    rows = [
        {"label": label, "count": entry["count"], "value": entry["value"]}
        for label, entry in stats.items()
    ]

    rows.sort(key=lambda row: row["value"], reverse=True)

    if limit is not None:
        rows = rows[:limit]

    return rows


def value_by_supplier(consignments, limit=8):
    return value_by(
        consignments,
        order_supplier_name,
        limit
    )


def value_trend(consignments, period_from, period_to):


    dated = []
    undated = 0

    for consignment in consignments:
        day = (
            consignment.eta_works or consignment.etd
            or consignment.eta or consignment.cargo_readiness_date
        )

        if day is None:
            undated += 1
            continue

        dated.append((day, consignment_value_pkr(consignment)))

    trend = build_trend(period_from, period_to, dated)
    trend["undated_consignments"] = undated
    return trend


TERMINAL_STATUSES = (Status.ARRIVED_AT_WORKS.value, Status.ORDER_CANCELLED.value)


def consignment_reference(consignment):


    items = [line_item_name(i) for i in consignment.items
             if not i.is_deleted and line_item_name(i)]
    detail = ", ".join(items[:2])
    if len(items) > 2:
        detail += f" +{len(items) - 2} more"

    meta = " · ".join(part for part in (
        order_supplier_name(consignment),
        order_branch_name(consignment),
        f"GD {consignment.gd_number}" if consignment.gd_number else None,
    ) if part)

    return {
        "id": consignment.id,
        "reference": reference_label(consignment),
        "detail": detail or None,
        "meta": meta or None,


        "badge": _money(consignment_value_pkr(consignment)),
        "status": consignment.current_status,
    }


def references(consignments, page=None, page_size=None, search=None,
               with_status=False):


    items = [consignment_reference(c) for c in consignments]

    if with_status:
        for item in items:
            item["meta"] = " · ".join(
                part for part in (item.get("meta"), item.get("status")) if part)

    return paginate(search_filter(items, search), page, page_size)


def late_references(dated_consignments, page=None, page_size=None, search=None):


    rows = []
    for days, consignment in sorted(dated_consignments, key=lambda p: p[0], reverse=True):
        row = consignment_reference(consignment)
        row["badge"] = f"{days} days late"
        rows.append(row)

    return paginate(search_filter(rows, search), page, page_size)


def count_and_value(consignments, total_value=None):

    value = sum((consignment_value_pkr(c) for c in consignments), Decimal("0"))

    return {
        "count": len(consignments),
        "value": value,
        "value_pct": _pct(float(value), float(total_value)) if total_value else None,
    }


def population_split(consignments):


    total = sum((consignment_value_pkr(c) for c in consignments), Decimal("0"))

    in_process, arrived, cancelled = [], [], []
    for consignment in consignments:
        if consignment.current_status == CLOSED_STATUS:
            arrived.append(consignment)
        elif consignment.current_status in TERMINAL_STATUSES:
            cancelled.append(consignment)
        else:
            in_process.append(consignment)

    return {
        "total": count_and_value(consignments),
        "in_process": count_and_value(in_process, total),
        "arrived": count_and_value(arrived, total),
        "cancelled": count_and_value(cancelled, total),
        "references": {
            "total": references(consignments),
            "in_process": references(in_process),
            "arrived": references(arrived),
            "cancelled": references(cancelled),
        },
    }


def _pct(part, whole, digits=1):
    if not whole:
        return None
    return round((part / whole) * 100, digits)


EFS = "EFS"
REGULAR = "Regular import"
NOT_STATED = "Not stated"
EFS_CLASSES = [EFS, REGULAR, NOT_STATED]


def efs_split(consignments, page=None, page_size=None, search=None):
    counts = {c: 0 for c in EFS_CLASSES}
    by_class = {c: [] for c in EFS_CLASSES}


    for consignment in consignments:
        name = order_type(consignment) or NOT_STATED
        counts[name] = counts.get(name, 0) + 1
        by_class.setdefault(name, []).append(consignment)

    total = len(consignments)
    stated = counts[EFS] + counts[REGULAR]

    return {
        "counts": [
            {
                "label": name,
                "consignments": counts[name],
                "pct": round(counts[name] / total * 100, 1) if total else None,
            }
            for name in EFS_CLASSES
        ],
        
        "efs_references": references(by_class[EFS], page, page_size, search),
        "efs": counts[EFS],
        "efs_value": count_and_value(by_class[EFS])["value"],
        "regular": counts[REGULAR],
        "regular_value": count_and_value(by_class[REGULAR])["value"],
        "not_stated": counts[NOT_STATED],
        
        
        "efs_pct_of_stated": round(counts[EFS] / stated * 100, 1) if stated else None,
        "stated_basis": stated,
    }


def demand_counts(consignments):
    processed = 0
    processed_consignments = []

    for consignment in consignments:
        if consignment.current_status in TERMINAL_STATUSES:
            processed += 1
            processed_consignments.append(consignment)

    received = len(consignments)
    in_process = received - processed

    return {
        "received": received,
        "processed": processed,
        "in_process": in_process,
        "processed_pct": _pct(processed, received),
        
        "processed_references": references(processed_consignments),
    }


DELAY_GRACE_DAYS = 7


def delivery_delay(consignments, page=None, page_size=None, search=None):


    late = 0
    on_time = 0
    within_grace = 0
    total_days_late = 0
    worst = None
    late_consignments = []   

    for consignment in consignments:
        required = earliest_required_date(consignment)
        arrival = consignment.eta_works

        if required is None or arrival is None:
            continue

        days = (arrival - required).days

        if days > DELAY_GRACE_DAYS:
            late += 1
            late_consignments.append((days, consignment))
            total_days_late += days
            worst = days if worst is None else max(worst, days)
        else:
            on_time += 1
            if days > 0:
                within_grace += 1

    comparable = late + on_time

    late_value = sum(
        (consignment_value_pkr(c) for _days, c in late_consignments), Decimal("0")
    )

    return {
        "delay_pct": _pct(late, comparable),
        "delayed": late,
        
        
        "delayed_value": late_value,
        "on_time": on_time,


        "delayed_references": late_references(late_consignments, page, page_size, search),
        
        
        "within_grace": within_grace,
        "grace_days": DELAY_GRACE_DAYS,
        "basis": comparable,
        "not_measurable": len(consignments) - comparable,
        "avg_days_late": round(total_days_late / late, 1) if late else None,
        "worst_days_late": worst,
        "definition": (
            f"ETA Works minus required date; more than {DELAY_GRACE_DAYS} days "
            f"late counts as delayed, anything less is on time"
        ),
    }


def supplier_spend_pareto(consignments, limit=10):


    totals = {}
    counts = {}

    for consignment in consignments:
        name = order_supplier_name(consignment) or "(no supplier)"
        totals[name] = totals.get(name, Decimal("0")) + consignment_value_pkr(consignment)
        counts[name] = counts.get(name, 0) + 1

    grand_total = sum(totals.values(), Decimal("0"))

    ordered = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)

    rows = []
    running = Decimal("0")
    for name, value in ordered:
        running += value
        rows.append({
            
            
            "label": name,
            "supplier": name,
            "count": counts[name],
            "value": value,
            "share_pct": _pct(value, grand_total),
            "cumulative_pct": _pct(running, grand_total),
        })

    return {
        "total": grand_total,
        "suppliers_total": len(ordered),
        "rows": rows[:limit],
    }


UNCATEGORISED = "Uncategorised"


def consignment_categories(consignment):
    categories = set()

    for item in consignment.items:
        if item.is_deleted:
            continue
        category = line_category(item) if line_item_master(item) else None
        categories.add(category or UNCATEGORISED)

    return categories or {UNCATEGORISED}


def category_delays(consignments, limit=10):
    stats = {}

    for consignment in consignments:
        required = earliest_required_date(consignment)
        if required is None:
            continue

        arrival = consignment.gate_out_date or consignment.eta
        if arrival is None:
            continue

        days_late = (arrival - required).days

        for category in consignment_categories(consignment):  # noqa: E501
            entry = stats.setdefault(
                category, {"total": 0, "delayed": 0, "days_late": 0}
            )
            entry["total"] += 1


            if days_late > DELAY_GRACE_DAYS:
                entry["delayed"] += 1
                entry["days_late"] += days_late

    rows = [
        {
            "category": category,
            
            
            "label": category,
            "count": entry["delayed"],
            "consignments": entry["total"],
            "delayed": entry["delayed"],
            "delay_pct": _pct(entry["delayed"], entry["total"]),
            "avg_days_late": (
                round(entry["days_late"] / entry["delayed"], 1)
                if entry["delayed"] else None
            ),
        }
        for category, entry in stats.items()
    ]


    rows.sort(key=lambda r: (r["delayed"], r["delay_pct"] or 0), reverse=True)
    return rows[:limit]


def line_reference(row):

    quantity = row.quantity
    unit = row.unit_of_measurement or ""
    measure = f"{quantity:,.3f}".rstrip("0").rstrip(".") if quantity is not None else "?"

    return {
        
        "id": f"line-{row.id}",


        "reference": reference_label_from(
            row.payment_instrument, row.instrument_number,
            row.founding_consignment_id, row.batches_ever, row.batch_sequence),
        "detail": row.item_name,
        "meta": " · ".join(part for part in (
            f"{measure} {unit}".strip() or None,
            f"ETA {row.period_eta}" if row.period_eta else "no ETA",
            row.supplier,
        ) if part),
        "badge": _money(row.value),
    }


def _money(amount):
    value = float(amount or 0)
    if abs(value) >= 1_000_000_000:
        return f"Rs {value / 1_000_000_000:.2f}B"
    if abs(value) >= 1_000_000:
        return f"Rs {value / 1_000_000:.1f}M"
    if abs(value) >= 1_000:
        return f"Rs {value / 1_000:.0f}K"
    return f"Rs {value:,.0f}"


def line_references(rows, page=None, page_size=None, search=None):


    term = (search or "").strip().lower()
    pairs = [(row, line_reference(row)) for row in rows]
    if term:
        from app.dashboard.references import matches_search
        pairs = [(row, item) for row, item in pairs if matches_search(item, term)]

    return paginate(
        [item for _row, item in pairs], page, page_size,
        unit="line",
        groups=len({row.consignment_id for row, _item in pairs}),
        group_unit="consignment",
    )


def shafts_from_lines(rows):


    value = sum((Decimal(str(row.value)) for row in rows if row.value is not None),
                Decimal("0"))
    unpriced = sum(1 for row in rows if row.value is None)

    return {
        "value": value,
        "lines": len(rows),
        "consignments": len({row.consignment_id for row in rows}),
        
        
        "unpriced_lines": unpriced,
        "references": line_references(rows),
    }


def period_value_from_lines(rows):


    value = sum((Decimal(str(r.value)) for r in rows if r.value is not None),
                Decimal("0"))

    return {
        "value": value,
        "consignments": len({r.consignment_id for r in rows}),
        "lines": len(rows),
        "unpriced_lines": sum(1 for r in rows if r.value is None),
        "basis": "consignment ETA at works",
        "references": line_references(rows),
    }


def population_from_lines(rows):


    buckets = {"in_process": [], "arrived": [], "cancelled": []}

    for row in rows:
        if row.current_status == CLOSED_STATUS:
            buckets["arrived"].append(row)
        elif row.current_status in TERMINAL_STATUSES:
            buckets["cancelled"].append(row)
        else:
            buckets["in_process"].append(row)

    def block(lines, total_value=None):
        value = sum((Decimal(str(r.value)) for r in lines if r.value is not None),
                    Decimal("0"))
        return {
            "count": len({r.consignment_id for r in lines}),
            "lines": len(lines),
            "value": value,
            "value_pct": _pct(float(value), float(total_value)) if total_value else None,
        }

    total = sum((Decimal(str(r.value)) for r in rows if r.value is not None),
                Decimal("0"))

    return {
        "total": block(rows),
        **{name: block(lines, total) for name, lines in buckets.items()},
        "references": {
            "total": line_references(rows),
            **{name: line_references(lines) for name, lines in buckets.items()},
        },
    }


ALL_IN_PROCESS = "all_in_process"

TILE_SPEC = [
    (ALL_IN_PROCESS,          "All in process",         None),
    ("pending_to_be_order",   Status.PENDING_TO_BE_ORDER.value,    Status.PENDING_TO_BE_ORDER.value),
    ("tt_lc_in_process",      Status.TT_LC_IN_PROCESS.value,       Status.TT_LC_IN_PROCESS.value),
    ("under_production",      Status.UNDER_PRODUCTION.value,       Status.UNDER_PRODUCTION.value),
    ("under_inspection",      Status.UNDER_INSPECTION.value,       Status.UNDER_INSPECTION.value),
    ("ready_awaiting_sailing", Status.READY_AWAITING_SAILING.value, Status.READY_AWAITING_SAILING.value),
    ("in_transit",            Status.IN_TRANSIT.value,             Status.IN_TRANSIT.value),
    ("arrived_at_port",       Status.ARRIVED_AT_PORT.value,        Status.ARRIVED_AT_PORT.value),
    ("under_custom_clearance", Status.UNDER_CUSTOM_CLEARANCE.value, Status.UNDER_CUSTOM_CLEARANCE.value),
    ("under_examination",     Status.UNDER_EXAMINATION.value,      Status.UNDER_EXAMINATION.value),
    ("under_assessment",      Status.UNDER_ASSESSMENT.value,       Status.UNDER_ASSESSMENT.value),
    ("assigned_to_gate_out",  Status.ASSIGNED_TO_GATE_OUT.value,   Status.ASSIGNED_TO_GATE_OUT.value),
    ("arrived_at_hub",        Status.ARRIVED_AT_HUB.value,         Status.ARRIVED_AT_HUB.value),
    ("on_road",               Status.ON_ROAD.value,                Status.ON_ROAD.value),
    ("arrived_at_works",      Status.ARRIVED_AT_WORKS.value,       Status.ARRIVED_AT_WORKS.value),
]


IN_PROCESS_STATUSES = frozenset(
    status.value for status in Status if status.value not in TERMINAL_STATUSES
)


def shaft_quantity(rows):

    return sum((Decimal(str(r.quantity)) for r in rows if r.quantity is not None),
               Decimal("0"))


def _line_value(rows):
    return sum((Decimal(str(r.value)) for r in rows if r.value is not None),
               Decimal("0"))


def hero(period_lines, period_from, period_to, shafts_only=False):
    arrived = [r for r in period_lines if r.current_status == CLOSED_STATUS]

    trend = build_trend(
        period_from, period_to,
        [(r.period_eta, Decimal(str(r.value)))
         for r in arrived if r.period_eta is not None and r.value is not None],
    )
    trend["undated_lines"] = sum(1 for r in arrived if r.period_eta is None)

    return {
        "value": _line_value(arrived),
        
        "count": len({r.consignment_id for r in arrived}),
        "lines": len(arrived),


        "quantity": shaft_quantity(arrived) if shafts_only else None,
        "trend": trend,
        "basis": "consignment ETA at works, arrived only",
    }


def _status_totals(consignments):

    totals = {}
    for consignment in consignments:
        entry = totals.setdefault(
            consignment.current_status,
            {"count": 0, "value": Decimal("0"), "consignments": []},
        )
        entry["count"] += 1
        entry["value"] += consignment_value_pkr(consignment)
        entry["consignments"].append(consignment)
    return totals


def in_process_rollup(consignments, shaft_lines=None):


    in_process = [c for c in consignments
                  if c.current_status in IN_PROCESS_STATUSES]
    lines = [r for r in (shaft_lines or [])
             if r.current_status in IN_PROCESS_STATUSES]
    return {
        "count": len(in_process),
        "quantity": shaft_quantity(lines) if shaft_lines else None,
        "value": _line_value(lines) if shaft_lines else sum(
            (consignment_value_pkr(c) for c in in_process), Decimal("0")),
        "consignments": in_process,
        "lines": lines,
    }


def status_breakdown(consignments, shaft_lines=None):


    totals = _status_totals(consignments)

    by_status_lines = {}
    for row in (shaft_lines or []):
        by_status_lines.setdefault(row.current_status, []).append(row)

    rows = []
    for status in FACTORY_STATUS_ORDER:
        entry = totals.get(status)
        lines = by_status_lines.get(status, [])
        rows.append({
            "status": status,
            "count": entry["count"] if entry else 0,
            "quantity": shaft_quantity(lines) if shaft_lines else None,
            "value": _line_value(lines) if shaft_lines else (
                entry["value"] if entry else Decimal("0")),
        })
    return rows


def status_tiles(consignments, arrived=None, arrived_references=None,
                 shaft_lines=None, arrived_shaft_lines=None):


    totals = _status_totals(consignments)
    shaft_lines = shaft_lines or []


    by_status_lines = {}
    for row in shaft_lines:
        by_status_lines.setdefault(row.current_status, []).append(row)

    
    rollup = in_process_rollup(consignments, shaft_lines or None)
    in_process = rollup["consignments"]

    def refs(rows_consignments, lines, with_status=False):


        if shaft_lines:
            return line_references(lines)
        return references(rows_consignments, with_status=with_status)

    rows = []
    for key, label, status in TILE_SPEC:

        if key == ALL_IN_PROCESS:
            lines = rollup["lines"]
            rows.append({
                "key": key, "label": label, "status": None,
                "count": rollup["count"],
                "quantity": rollup["quantity"],
                "value": rollup["value"],
                "references": refs(in_process, lines, with_status=True),
                "basis": "all_time",
            })
            continue

        if status == CLOSED_STATUS and arrived is not None:
            lines = arrived_shaft_lines or []
            rows.append({
                "key": key, "label": label, "status": status,
                "count": arrived["count"],
                "quantity": shaft_quantity(lines) if shaft_lines else None,
                "value": _line_value(lines) if shaft_lines else arrived["value"],


                "references": line_references(lines) if shaft_lines
                              else arrived_references,
                
                
                "basis": "period",
            })
            continue

        entry = totals.get(status)
        lines = by_status_lines.get(status, [])
        rows.append({
            "key": key, "label": label, "status": status,
            "count": entry["count"] if entry else 0,
            "quantity": shaft_quantity(lines) if shaft_lines else None,
            "value": _line_value(lines) if shaft_lines else (
                entry["value"] if entry else Decimal("0")),
            "references": refs(entry["consignments"] if entry else [], lines),
            "basis": "all_time",
        })

    cancelled = totals.get(Status.ORDER_CANCELLED.value)
    cancelled_lines = by_status_lines.get(Status.ORDER_CANCELLED.value, [])

    return {
        "rows": rows,
        
        
        "cancelled_note": {
            "count": cancelled["count"] if cancelled else 0,
            "quantity": shaft_quantity(cancelled_lines) if shaft_lines else None,
            "value": _line_value(cancelled_lines) if shaft_lines else (
                cancelled["value"] if cancelled else Decimal("0")),
            "references": line_references(cancelled_lines) if shaft_lines
                          else references(cancelled["consignments"] if cancelled else []),
        },
    }


def shaft_status(tiles):


    return [
        {"key": r["key"], "label": r["label"],
         "quantity": r["quantity"], "value": r["value"], "count": r["count"]}
        for r in tiles["rows"]
    ]


def shaft_eta_schedule(rows, today):
    buckets = {}
    undated_lines = 0
    undated_quantity = Decimal("0")

    for row in rows:
        day = row.period_eta
        if day is None:
            undated_lines += 1
            if row.quantity is not None:
                undated_quantity += Decimal(str(row.quantity))
            continue

        bucket = buckets.setdefault(
            day, {"quantity": Decimal("0"), "lines": 0, "value": Decimal("0"),
                  "suppliers": {}})
        bucket["lines"] += 1
        if row.quantity is not None:
            bucket["quantity"] += Decimal(str(row.quantity))
        if row.value is not None:
            bucket["value"] += Decimal(str(row.value))


        supplier = bucket["suppliers"].setdefault(
            row.supplier or NO_SUPPLIER, {"quantity": Decimal("0"), "value": Decimal("0")})
        if row.quantity is not None:
            supplier["quantity"] += Decimal(str(row.quantity))
        if row.value is not None:
            supplier["value"] += Decimal(str(row.value))

    schedule = [
        {
            "date": day,
            "quantity": b["quantity"],
            "lines": b["lines"],
            "value": b["value"],
            "overdue": day < today,
            
            
            "days_overdue": (today - day).days if day < today else 0,
            
            "suppliers": [
                {"name": name, "quantity": v["quantity"], "value": v["value"]}
                for name, v in sorted(b["suppliers"].items(),
                                      key=lambda kv: (-kv[1]["quantity"], kv[0]))
            ],
        }
        for day, b in sorted(buckets.items())
    ]

    return {
        "rows": schedule,
        "total_quantity": sum((b["quantity"] for b in schedule), Decimal("0")),
        "total_lines": sum(b["lines"] for b in schedule),
        "overdue_quantity": sum((b["quantity"] for b in schedule if b["overdue"]),
                                Decimal("0")),
        "overdue_lines": sum(b["lines"] for b in schedule if b["overdue"]),
        
        "undated_lines": undated_lines,
        "undated_quantity": undated_quantity,
        "today": today,
    }


FACTORY_STATUS_ORDER = [
    status.value for status in Status
    if status.value != Status.ORDER_CANCELLED.value
]


def works_status(consignments, arrived_lines=None):

    arrived_lines = arrived_lines or []


    static = {}
    for consignment in consignments:
        if consignment.current_status == CLOSED_STATUS:
            continue
        code = factory_code(order_branch_name(consignment))
        entry = static.setdefault((code, consignment.current_status),
                                  {"count": 0, "value": Decimal("0")})
        entry["count"] += 1
        entry["value"] += consignment_value_pkr(consignment)


    arrived = {}
    for row in arrived_lines:
        if row.current_status != CLOSED_STATUS:
            continue
        code = factory_code(row.branch)
        entry = arrived.setdefault(code, {"ids": set(), "value": Decimal("0"),
                                          "priced": set()})
        entry["ids"].add(row.consignment_id)
        if row.value is not None:
            entry["value"] += Decimal(str(row.value))
            entry["priced"].add(row.consignment_id)

    def block(code):
        rows = []
        for status in FACTORY_STATUS_ORDER:
            if status == CLOSED_STATUS:
                hit = arrived.get(code)
                rows.append({
                    "status": status,
                    "count": len(hit["ids"]) if hit else 0,
                    "value": hit["value"] if hit else Decimal("0"),
                })
                continue
            hit = static.get((code, status))
            rows.append({
                "status": status,
                "count": hit["count"] if hit else 0,
                "value": hit["value"] if hit else Decimal("0"),
            })
        return rows

    factories = []
    for code in FACTORY_ORDER:
        rows = block(code)
        factories.append({
            "code": code,
            "rows": rows,
            "count": sum(r["count"] for r in rows),
            "value": sum((r["value"] for r in rows), Decimal("0")),
        })


    branchless_rows = block(None)


    unvalued = sum(
        1 for consignment in consignments
        if order_branch_name(consignment) is None
        and consignment.current_status not in (CLOSED_STATUS,)
        and value_basis(consignment) == UNVALUED
    )
    arrived_branchless = arrived.get(None)
    if arrived_branchless:
        unvalued += len(arrived_branchless["ids"] - arrived_branchless["priced"])

    return {
        "statuses": list(FACTORY_STATUS_ORDER),
        "factories": factories,
        "branchless": {
            "count": sum(r["count"] for r in branchless_rows),
            "value": sum((r["value"] for r in branchless_rows), Decimal("0")),
            "unvalued": unvalued,
            "by_status": branchless_rows,
        },
    }


def arrived_lines(period_lines):

    return [r for r in (period_lines or []) if r.current_status == CLOSED_STATUS]


def _group_lines(rows, key_fn, fallback_label, with_quantity):


    groups = {}
    for row in rows:
        label = key_fn(row) or fallback_label
        entry = groups.setdefault(
            label, {"value": Decimal("0"), "quantity": Decimal("0"),
                    "consignments": set()})
        entry["consignments"].add(row.consignment_id)
        if row.value is not None:
            entry["value"] += Decimal(str(row.value))
        if with_quantity and row.quantity is not None:
            entry["quantity"] += Decimal(str(row.quantity))
    return groups


def _bar(label, entry, with_quantity, **extra):
    return {
        "label": label,
        "value": entry["value"],
        "count": len(entry["consignments"]) if isinstance(entry["consignments"], set)
                 else entry["consignments"],
        
        
        "quantity": entry["quantity"] if with_quantity else None,
        **extra,
    }


def _merge(entries):

    merged = {"value": Decimal("0"), "quantity": Decimal("0"), "consignments": set()}
    for entry in entries:
        merged["value"] += entry["value"]
        merged["quantity"] += entry["quantity"]
        merged["consignments"] |= entry["consignments"]
    return merged


NO_SUPPLIER = "No supplier"
NO_WORKS = "No works"


def supplier_value(period_lines, top=10, with_quantity=False):


    rows_in = arrived_lines(period_lines)
    groups = _group_lines(rows_in, lambda r: r.supplier, NO_SUPPLIER, with_quantity)

    unattributed = groups.pop(NO_SUPPLIER, None)
    ranked = sorted(groups.items(), key=lambda kv: kv[1]["value"], reverse=True)

    bars = [_bar(label, entry, with_quantity) for label, entry in ranked[:top]]

    rest = ranked[top:]
    if rest:
        bars.append(_bar("Others", _merge(e for _l, e in rest), with_quantity,
                         
                         suppliers_combined=len(rest)))

    if unattributed:
        bars.append(_bar(NO_SUPPLIER, unattributed, with_quantity))

    return _totals(bars, ranked, with_quantity)


def works_value(period_lines, top=None, with_quantity=False):


    rows_in = arrived_lines(period_lines)
    groups = _group_lines(rows_in, lambda r: factory_code(r.branch), NO_WORKS,
                          with_quantity)

    branchless = groups.pop(NO_WORKS, None)
    ranked = sorted(groups.items(), key=lambda kv: kv[1]["value"], reverse=True)

    bars = [_bar(label, entry, with_quantity)
            for label, entry in (ranked[:top] if top else ranked)]
    if branchless:
        bars.append(_bar(NO_WORKS, branchless, with_quantity))

    return _totals(bars, ranked, with_quantity)


def _totals(bars, ranked, with_quantity):

    return {
        "rows": bars,
        "suppliers_total": len(ranked),
        
        
        "total_value": sum((b["value"] for b in bars), Decimal("0")),
        "total_quantity": sum((b["quantity"] for b in bars), Decimal("0"))
                          if with_quantity else None,
        
        
        "basis": "arrived in period",
        "measure": "shaft_lines" if with_quantity else "lines",
    }


UNCATEGORISED = "Uncategorised"


def category_value(period_lines):
    totals = {}
    for row in period_lines:
        if row.current_status != CLOSED_STATUS:
            continue
        label = (row.category or "").strip() or UNCATEGORISED
        entry = totals.setdefault(label, {"value": Decimal("0"), "lines": 0})
        entry["lines"] += 1
        if row.value is not None:
            entry["value"] += Decimal(str(row.value))

    ranked = sorted(totals.items(), key=lambda kv: kv[1]["value"], reverse=True)
    total = sum((e["value"] for _l, e in ranked), Decimal("0"))

    return {
        "rows": [
            {"category": label, "value": entry["value"], "lines": entry["lines"],
             "share_pct": _pct(float(entry["value"]), float(total)) if total else None}
            for label, entry in ranked
        ],
        "total_value": total,
        "categories_total": len([l for l, _e in ranked if l != UNCATEGORISED]),
        
        
        "uncategorised_lines": totals.get(UNCATEGORISED, {}).get("lines", 0),
        "uncategorised_value": totals.get(UNCATEGORISED, {}).get("value", Decimal("0")),
    }


def shaft_table(rows):

    table = []

    for row in rows:
        eta_works = row.period_eta
        required = row.required_date

        days_late = None
        if eta_works is not None and required is not None:
            days_late = (eta_works - required).days

        table.append({
            "id": f"line-{row.id}",
            "consignment_id": row.consignment_id,
            "reference": reference_label_from(
                row.payment_instrument, row.instrument_number,
                row.founding_consignment_id, row.batches_ever, row.batch_sequence),
            "branch": factory_code(row.branch),
            "supplier": row.supplier,
            "item_name": row.item_name,
            "specification": row.specification,
            "quantity": row.quantity,
            "unit": row.unit_of_measurement,


            "previous_eta": row.previous_eta,
            "latest_eta": row.latest_eta,


            "eta_works": eta_works,
            "required_date": required,
            "days_late": days_late,
            "delayed": days_late is not None and days_late > DELAY_GRACE_DAYS,
            
            
            "remarks": row.remarks,
            "status": row.current_status,
            "value": row.value,
        })


    table.sort(key=lambda r: (
        0 if r["delayed"] else 1,
        -(r["days_late"] or 0) if r["delayed"] else 0,
        r["eta_works"] or date.max,
    ))

    return {
        "rows": table,
        "total": len(table),
        "delayed": sum(1 for r in table if r["delayed"]),
        "grace_days": DELAY_GRACE_DAYS,
        "definition": (
            f"A line is delayed when its own ETA Works is more than "
            f"{DELAY_GRACE_DAYS} days past its own required date."
        ),
    }
