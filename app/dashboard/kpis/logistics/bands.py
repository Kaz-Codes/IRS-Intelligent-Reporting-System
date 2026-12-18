from app.dashboard.kpis.logistics.calculations import _ratio

GOOD, WARN, BAD = "good", "normal", "bad"


MAX_LISTED_ROWS = 4


def _strip(noun, measured, rows, kind="verdict", note=None):

    if not measured or not rows:
        return None
    return {
        "kind": kind,
        "noun": noun,
        "measured": measured,
        "rows": [{"label": label, "count": count, "value": value,
                  "pct": _ratio(count, measured) if count is not None else None,
                  "status": status}
                 for label, count, value, status in rows],
        "note": note,
    }


def _buckets(block, field, count_key):

    rows = block.get(field) or []
    if not rows:
        return {}
    label_key = "bucket" if "bucket" in rows[0] else "label"
    return {r[label_key]: r[count_key] for r in rows}


def _sum(buckets, *labels):
    return sum(buckets.get(label, 0) for label in labels)


def _split(block, good_key, bad_key, good_label, bad_label, noun):

    good, bad = block.get(good_key), block.get(bad_key)
    if good is None or bad is None:
        return None
    return _strip(noun, good + bad, [
        (good_label, good, None, GOOD),
        (bad_label, bad, None, BAD),
    ])


def _e01(b):


    k = _buckets(b, "buckets", "shipments")
    if not k:
        return None
    return _strip("shipments", b["measured"], [
        (f"Within {b['target_days']} days", _sum(k, "0-3 d", "4-7 d"), None, GOOD),
        ("8-30 days", _sum(k, "8-15 d", "16-30 d"), None, WARN),
        (f"Over {b['long_days']} days", _sum(k, "Over 30 d"), None, BAD),
        ("Date faults", _sum(k, "Before arrival"), None, None),
    ])


def _cutoff(b):


    if not b.get("measured"):
        return None
    with_room = b["on_time"] - b["same_day"]
    return _strip("batches", b["measured"], [
        ("Met with room to spare", with_room, None, GOOD),
        ("Met on the cut-off day", b["same_day"], None, WARN),
        ("Missed the cut-off", b["late"], None, BAD),
    ])


def _e03(b):
    k = _buckets(b, "buckets", "shipments")
    if not k:
        return None
    return _strip("shipments", b["measured"], [
        (f"Within {b['target_days']} days", _sum(k, "0-3 d", "4-7 d"), None, GOOD),
        ("8-15 days", _sum(k, "8-15 d"), None, WARN),
        ("Over 15 days", _sum(k, "Over 15 d"), None, BAD),
        ("Date faults", _sum(k, "Sailed before port-in"), None, None),
    ])


def _e08(b):
    k = _buckets(b, "buckets", "shipments")
    if not k:
        return None
    return _strip("shipments", b["measured"], [
        (f"{b['lead_days']}+ days clear",
         _sum(k, "3-7 days", "8-14 days", "15+ days"), None, GOOD),
        ("Under 3 days", _sum(k, "0-2 days"), None, WARN),
        ("Cleared after sailing", _sum(k, "After sailing"), None, BAD),
    ])


def _e04(b):
    k = _buckets(b, "buckets", "shipments")
    if not k:
        return None
    return _strip("shipments", b["measured"], [
        (f"Within {b['target_days']} days",
         _sum(k, "30 d or less", "31-45 d"), None, GOOD),
        ("46-90 days", _sum(k, "46-60 d", "61-90 d"), None, WARN),
        ("Over 90 days", _sum(k, "Over 90 d"), None, BAD),
    ])


def _e05(b):
    k = _buckets(b, "buckets", "shipments")
    if not k:
        return None
    return _strip("shipments", b["measured"], [
        ("Arrived on time", _sum(k, "On time"), None, GOOD),
        ("1-15 days late", _sum(k, "1-7 d", "8-15 d"), None, WARN),
        ("Over 15 days late", _sum(k, "16-30 d", "Over 30 d"), None, BAD),
    ])


def _e06(b):
    k = _buckets(b, "buckets", "shipments")
    if not k:
        return None
    return _strip("shipments", b["measured"], [
        (f"Within {b['target_days']} days",
         _sum(k, "45 d or less", "46-60 d"), None, GOOD),
        ("61-120 days", _sum(k, "61-90 d", "91-120 d"), None, WARN),
        ("Over 120 days", _sum(k, "Over 120 d"), None, BAD),
    ])


def _recent(rows, label_key, count_key, value_key, unit, noun, take=3):


    tail = rows[-take:]
    if not tail:
        return None
    return _strip(
        noun, sum(r[count_key] for r in tail),
        [(r[label_key], r[count_key],
          f"{r[value_key]:,.0f} {unit}" if r.get(value_key) else None, None)
         for r in tail],
        kind="composition",
        note=f"The most recent {len(tail)} of {len(rows)} periods.")


def _e09(b):
    return _recent(b.get("by_month") or [], "month", "shipments",
                   "tonnes", "t", "shipments")


def _p01(b):
    k = _buckets(b, "slip_buckets", "lines")
    if not b.get("measured"):
        return None
    return _strip("packing lines", b["measured"], [
        ("Released on time", b["on_time"], None, GOOD),
        ("1-15 days late", _sum(k, "1-7", "8-15"), None, WARN),
        ("Over 15 days late", _sum(k, "16-30", ">30"), None, BAD),
    ])


def _p05(b):


    if not b.get("open"):
        return None
    unscheduled = b.get("without_rfd", 0)
    within = b["open"] - b["overdue"] - unscheduled
    return _strip("open lines", b["open"], [
        (f"Within the {b['grace_days']}-day grace", within, None, GOOD),
        ("Not schedulable (no RFD)", unscheduled, None, None),
        (f"More than {b['grace_days']} days late", b["overdue"], None, BAD),
    ])


def _p06(b):
    return _recent(b.get("by_month") or [], "month", "packages",
                   "tonnes", "t", "packages")


def _p07(b):
    k = _buckets(b, "buckets", "lines")
    if not k:
        return None
    return _strip("packing lines", b["measured"], [
        ("Under 10% tare", _sum(k, "<=5%", "5-10%"), None, GOOD),
        ("10-30% tare", _sum(k, "10-20%", "20-30%"), None, WARN),
        (f"Over {b['threshold_pct']:.0f}% tare", _sum(k, ">30%"), None, BAD),
    ])


def _p09(b):


    total = (b.get("basis") or {}).get("population")
    costed = b.get("costed")
    if not total or costed is None:
        return None
    return _strip("batches", total, [
        ("Carries an actual cost", costed, None, GOOD),
        ("No cost recorded", total - costed, None, BAD),
    ])


def _t01(b):


    rows = b.get("by_vehicle_type") or []
    overall = b.get("overall") or {}
    target = overall.get("target_per_kg")
    if not rows:
        return None
    
    
    listed, tail = rows[:MAX_LISTED_ROWS], rows[MAX_LISTED_ROWS:]
    out = [(r["vehicle_type"], r["trips"], f"PKR {r['per_kg']:,.2f}",
            None if target is None else (GOOD if r["per_kg"] <= target else BAD))
           for r in listed]


    excluded = b.get("vehicle_types_excluded") or {}
    rest_trips = sum(r["trips"] for r in tail) + (excluded.get("trips") or 0)
    rest_types = len(tail) + (excluded.get("types") or 0)
    if rest_trips:
        out.append((f"{rest_types} other vehicle types", rest_trips, None, None))
    note = (None if target is not None else
            "No ceiling on a blended population — pick one flow to judge these.")
    return _strip("trips", sum(c for _, c, _, _ in out), out, note=note)


def _t02(b):
    o = b.get("overall") or {}
    if not o.get("trips"):
        return None
    return _strip("trips", o["trips"], [
        ("Came in under quote", o["trips"] - o["over_quote"], None, GOOD),
        ("Came in over quote", o["over_quote"], None, BAD),
    ])


def _t03(b):
    total, extra = b.get("shipments_with_haulage"), b.get("shipments_with_extra")
    if not total or extra is None:
        return None
    return _strip("batches", total, [
        ("No avoidable charge", total - extra, None, GOOD),
        ("Carries a charge", extra, None, BAD),
    ])


def _t04(b):


    o = b.get("overall") or {}
    rows = (o.get("top_rows") or [])[:MAX_LISTED_ROWS]
    if not rows:
        return None
    named = sum(r["vehicles"] for r in rows)
    out = [(r["name"], r["vehicles"], None, None) for r in rows]
    
    rest = (o.get("total") or 0) - named
    if rest > 0:
        others = max((o.get("transporters") or 0) - len(rows), 0)
        out.append((f"{others} other transporters", rest, None, None))
    return _strip("vehicles", o.get("total") or named, out, kind="composition")


def _t07(b):
    return _split(b, "within", "late",
                  f"Placed within {b.get('target_days')} day",
                  "Took longer", "trips")


def _t12(b):
    return _split(b, "done", "outstanding",
                  "Bilty recorded", "Outstanding", "trips")


def _t14(b):
    k = _buckets(b, "distribution", "bills")
    if not k:
        return None
    return _strip("bills", b["measured"], [
        (f"Within {b['target_days']} days",
         _sum(k, "<= 7", "8-15", "16-30"), None, GOOD),
        ("31-60 days", _sum(k, "31-60"), None, WARN),
        ("Over 60 days", _sum(k, "> 60"), None, BAD),
    ])


BUILDERS = {
    "shipments": {
        "e01_hub_dwell": _e01, "e02_cutoff": _cutoff,
        "e03_port_in_to_sail": _e03, "e08_docs_lead": _e08, "e04_transit": _e04,
        "e05_arrival_adherence": _e05, "e06_cycle": _e06, "e09_throughput": _e09,
    },
    "packing": {
        "p01_rfd_adherence": _p01,
        "p02_material_readiness": lambda b: _split(
            b, "on_time", "late", "Ready on time", "Late", "packing lines"),
        "p04_on_time_packing": lambda b: _split(
            b, "on_time", "late", "Packed on time", "Delayed", "packing lines"),
        "p05_backlog": _p05, "p06_throughput": _p06, "p07_tare_ratio": _p07,
        "p08_pack_to_gate": lambda b: _split(
            b, "within", "late", "Gated out within 3 days", "Waited longer",
            "packing lines"),
        "p09_cost_per_package": _p09,
    },
    "transport": {
        "t01_cost_per_kg": _t01, "t02_savings": _t02, "t03_extra_charges": _t03,
        "t04_concentration": _t04, "t07_placement": _t07, "t08_cutoff": _cutoff,
        "t12_bill_compliance": _t12, "t14_payment_cycle": _t14,
    },
}


def attach(tab, block):


    for key, build in BUILDERS.get(tab, {}).items():
        if key in block:
            block[key]["bands"] = build(block[key])
    return block
