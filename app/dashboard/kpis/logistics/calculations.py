from collections import defaultdict


VEHICLE_TYPE_MIN_TRIPS = 5


def _ratio(part, whole, places=1):

    if not whole:
        return None
    return round(float(part) / float(whole) * 100, places)


def _basis(measurable, population, noun="trips"):

    return {
        "measurable": measurable,
        "population": population,
        "noun": noun,
        "coverage_pct": _ratio(measurable, population),
    }


HEALTH_GREEN = 1.00
HEALTH_AMBER = 0.80


def target_kind(ceiling):

    return "ceiling" if ceiling else "target"


_VERDICTS = {
    "good": "meets it",
    "normal": "close, but short of it",
    "bad": "well short of it",
}


def health(actual, target, ceiling, render):


    if actual is None or not target:
        return None
    if ceiling and not actual:
        return None
    ratio = (target / actual) if ceiling else (actual / target)
    status = ("good" if ratio >= HEALTH_GREEN
              else "normal" if ratio >= HEALTH_AMBER else "bad")
    return {
        "status": status,


        "fill": round(min(max(ratio, 0.0), 1.0), 3),
        "detail": (f"{render(actual)} against a "
                   f"{'ceiling' if ceiling else 'floor'} of {render(target)}"
                   f" — {_VERDICTS[status]}."),
    }


def _month(when):
    return f"{when.year:04d}-{when.month:02d}"


def _median(values):
    ordered = sorted(values)
    if not ordered:
        return None
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return round((ordered[middle - 1] + ordered[middle]) / 2, 1)


COST_PER_KG_TARGETS = {
    "Inbound": 15.0,
    "Outbound": 7.5,
    "Intrafactory": 2.0,
}


def t01_cost_per_kg(trips, targets=COST_PER_KG_TARGETS):


    buckets = defaultdict(lambda: {"freight": 0.0, "weight": 0.0, "trips": 0})
    for t in trips:
        freight, weight = t.get("actual_freight"), t.get("gross_weight")
        if not freight or not weight:
            continue
        for key in (t.get("movement_type") or "Unclassified", "__all__"):
            b = buckets[key]
            b["freight"] += float(freight)
            b["weight"] += float(weight)
            b["trips"] += 1

    def target_for(key):


        if key != "__all__":
            return targets.get(key)
        flows_present = [k for k in buckets if k != "__all__"]
        return targets.get(flows_present[0]) if len(flows_present) == 1 else None

    def row(key):
        b = buckets.get(key)
        if not b or not b["weight"]:
            return None


        per_kg = round(b["freight"] / b["weight"], 2)
        target = target_for(key)
        return {"freight": round(b["freight"], 2), "weight": round(b["weight"], 3),
                "per_kg": per_kg,
                "trips": b["trips"],
                "target_per_kg": target,
                "target_kind": target_kind(True),


                "health": health(per_kg, target, ceiling=True,
                                 render=lambda v: f"PKR {v:,.2f} per kg")}


    by_type = defaultdict(lambda: {"freight": 0.0, "weight": 0.0, "trips": 0})
    for t in trips:
        freight, weight, vtype = t.get("actual_freight"), t.get("gross_weight"), t.get("vehicle_type")
        if not freight or not weight or not vtype:
            continue
        b = by_type[vtype]
        b["freight"] += float(freight)
        b["weight"] += float(weight)
        b["trips"] += 1


    kept, thin, thin_trips = [], 0, 0
    for k, v in by_type.items():
        if not v["weight"]:
            continue
        if v["trips"] < VEHICLE_TYPE_MIN_TRIPS:
            thin += 1
            thin_trips += v["trips"]
            continue
        kept.append({"vehicle_type": k, "per_kg": round(v["freight"] / v["weight"], 2),
                     "freight": round(v["freight"], 2), "trips": v["trips"]})
    
    
    vehicle_rows = sorted(kept, key=lambda r: (-r["per_kg"], r["vehicle_type"]))

    flows = {k: row(k) for k in buckets if k != "__all__"}
    return {
        "overall": row("__all__"),
        "by_movement": dict(sorted(flows.items())),
        "by_vehicle_type": vehicle_rows,
        "vehicle_types_excluded": {"types": thin, "trips": thin_trips,
                                   "min_trips": VEHICLE_TYPE_MIN_TRIPS},
        "basis": _basis(buckets["__all__"]["trips"] if "__all__" in buckets else 0,
                        len(trips)),


        "note": ("Divided by the per-row Gross Weight the loader reads. The KPI "
                 "framework divides by the sheet's Total Gross Weight column, "
                 "which is not loaded — on that basis inbound is 12.79/kg "
                 "against the 13.68 shown here."),
    }


SAVINGS_TARGET_PCT = 5.0


def t02_savings(trips, target_pct=SAVINGS_TARGET_PCT):


    buckets = defaultdict(lambda: {"quoted": 0.0, "actual": 0.0, "trips": 0, "over": 0})
    for t in trips:
        quoted, actual = t.get("comparable_quoted"), t.get("comparable_actual")
        if not quoted or not actual:
            continue
        for key in (t.get("movement_type") or "Unclassified", "__all__"):
            b = buckets[key]
            b["quoted"] += float(quoted)
            b["actual"] += float(actual)
            b["trips"] += 1
            if float(actual) > float(quoted):
                b["over"] += 1

    def row(key):
        b = buckets.get(key)
        if not b or not b["quoted"]:
            return None


        flows_present = [k for k in buckets if k != "__all__"]
        judged = key != "__all__" or len(flows_present) == 1
        saved_pct = _ratio(b["quoted"] - b["actual"], b["quoted"], 2)
        target = target_pct if judged else None
        return {"quoted": round(b["quoted"], 2), "actual": round(b["actual"], 2),
                "saved": round(b["quoted"] - b["actual"], 2),
                "saved_pct": saved_pct,
                "target_pct": target,
                "target_kind": target_kind(False),


                "health": health(saved_pct, target, ceiling=False,
                                 render=lambda v: f"{v:,.1f}%"),
                "trips": b["trips"], "over_quote": b["over"]}


    months = defaultdict(lambda: {"quoted": 0.0, "actual": 0.0, "trips": 0})
    for t in trips:
        quoted, actual, when = (t.get("comparable_quoted"), t.get("comparable_actual"),
                                t.get("execution_date"))
        if not quoted or not actual or not when:
            continue
        m = months[f"{when.year:04d}-{when.month:02d}"]
        m["quoted"] += float(quoted)
        m["actual"] += float(actual)
        m["trips"] += 1

    monthly = [{"month": k, "saved": round(v["quoted"] - v["actual"], 2),
                "saved_pct": _ratio(v["quoted"] - v["actual"], v["quoted"], 2),
                "trips": v["trips"]}
               for k, v in sorted(months.items())]

    flows = {k: row(k) for k in buckets if k != "__all__"}
    return {
        "overall": row("__all__"),
        "by_movement": dict(sorted(flows.items())),
        "by_month": monthly,
        "basis": _basis(buckets["__all__"]["trips"] if "__all__" in buckets else 0,
                        len(trips)),
    }


EXTRA_CHARGE_FIELDS = ("container_detention", "port_return_charges", "dumping_freight")
HAULAGE_FIELDS = ("trucking_lhr_to_khi", "hub_container_movement")


EXTRA_CHARGES_TARGET_PCT = 0.5


def t03_extra_charges(shipments, target_pct=EXTRA_CHARGES_TARGET_PCT):


    extra = haulage = 0.0
    with_extra = with_haulage = 0
    for s in shipments:
        e = sum(float(s.get(f) or 0) for f in EXTRA_CHARGE_FIELDS)
        h = sum(float(s.get(f) or 0) for f in HAULAGE_FIELDS)
        extra += e
        haulage += h
        if e:
            with_extra += 1
        if h:
            with_haulage += 1

    
    pct = _ratio(extra, haulage, 2) if extra else None
    return {
        "extra": round(extra, 2),
        "haulage": round(haulage, 2),
        "pct": pct,
        "shipments_with_extra": with_extra,
        "shipments_with_haulage": with_haulage,
        "target_pct": target_pct,
        "target_kind": target_kind(True),


        "health": health(pct, target_pct, ceiling=True,
                         render=lambda v: f"{v:,.2f}%"),
        "basis": _basis(with_extra, len(shipments), "batches"),
    }


def t04_concentration(trips, top_n=8):


    by_flow = defaultdict(lambda: defaultdict(int))
    freight = defaultdict(lambda: defaultdict(float))
    for t in trips:
        name, vehicles = t.get("transporter"), t.get("vehicles") or 0
        if not name or not vehicles:
            continue
        for key in (t.get("movement_type") or "Unclassified", "__all__"):
            by_flow[key][name] += int(vehicles)
            freight[key][name] += float(t.get("actual_freight") or 0)

    def row(key):
        carriers = by_flow.get(key)
        if not carriers:
            return None
        total = sum(carriers.values())
        spend = freight.get(key, {})
        spend_total = sum(spend.values())
        ranked = sorted(carriers.items(), key=lambda kv: (-kv[1], kv[0]))


        return {
            "total": total,
            "transporters": len(carriers),
            "top_name": ranked[0][0],
            "top_vehicles": ranked[0][1],
            "top_share": _ratio(ranked[0][1], total),
            "top_rows": [{"name": n, "vehicles": v, "share": _ratio(v, total),
                          "freight": spend.get(n, 0.0) or None,
                          "freight_share": _ratio(spend.get(n, 0.0), spend_total)}
                         for n, v in ranked[:top_n]],
        }

    flows = {k: row(k) for k in by_flow if k != "__all__"}
    named = sum(1 for t in trips if t.get("transporter") and t.get("vehicles"))
    return {
        "overall": row("__all__"),
        "by_movement": dict(sorted(flows.items())),
        "basis": _basis(named, len(trips)),
    }


PLACEMENT_TARGET_DAYS = 1


PLACEMENT_BUCKETS = (
    ("Same day", 0),
    ("1 day", 1),
    ("2-3 days", 3),
    ("4-7 days", 7),
    ("Over a week", None),
)


def _placement_buckets(trips):


    counts = {label: 0 for label, _ in PLACEMENT_BUCKETS}
    for t in trips:
        gap = t.get("placement_days")
        if gap is None or gap < 0:
            continue
        for label, upper in PLACEMENT_BUCKETS:
            if upper is None or gap <= upper:
                counts[label] += 1
                break
    total = sum(counts.values())
    return [{"label": label, "trips": counts[label],
             "pct": _ratio(counts[label], total)}
            for label, _ in PLACEMENT_BUCKETS]


PLACEMENT_TARGET_PCT = 95.0


def t07_placement(trips, target_days=PLACEMENT_TARGET_DAYS,
                  target_pct=PLACEMENT_TARGET_PCT):


    within = late = negative = 0
    days_total = 0
    buckets = defaultdict(lambda: {"within": 0, "measured": 0})

    for t in trips:
        gap = t.get("placement_days")
        if gap is None:
            continue
        if gap < 0:
            negative += 1
            continue
        days_total += gap
        key = t.get("movement_type") or "Unclassified"
        buckets[key]["measured"] += 1
        if gap <= target_days:
            within += 1
            buckets[key]["within"] += 1
        else:
            late += 1

    measured = within + late
    within_pct = _ratio(within, measured)
    return {
        "within_pct": within_pct,
        "within": within,
        "late": late,
        "measured": measured,
        "avg_days": round(days_total / measured, 1) if measured else None,
        "negative": negative,


        "target_days": target_days,
        "target_pct": target_pct,
        "target_kind": target_kind(False),
        "health": health(within_pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),


        "distribution": _placement_buckets(trips),
        "by_movement": {k: {"within": v["within"], "measured": v["measured"],
                            "within_pct": _ratio(v["within"], v["measured"])}
                        for k, v in sorted(buckets.items())},
        "basis": _basis(measured, len(trips)),
    }


CUTOFF_TARGET_PCT = 100.0


def t08_cutoff_compliance(shipments, target_pct=CUTOFF_TARGET_PCT):


    on_time = late = same_day = 0
    late_days = 0
    for s in shipments:
        port_in, cut_off = s.get("port_in_date"), s.get("cut_off_date")
        if port_in is None or cut_off is None:
            continue
        gap = (port_in - cut_off).days
        if gap <= 0:
            on_time += 1
            if gap == 0:
                same_day += 1
        else:
            late += 1
            late_days += gap

    measured = on_time + late
    on_time_pct = _ratio(on_time, measured)
    return {
        "on_time_pct": on_time_pct,
        "on_time": on_time,
        "late": late,
        "same_day": same_day,
        "measured": measured,
        "avg_days_late": round(late_days / late, 1) if late else None,
        "target_pct": target_pct,
        "target_kind": target_kind(False),


        "health": health(on_time_pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "basis": _basis(measured, len(shipments), "batches"),
    }


IRS_PAYS = "IRS to pay"


BILL_COMPLIANCE_TARGET_PCT = 98.0


def t12_bill_compliance(trips, target_pct=BILL_COMPLIANCE_TARGET_PCT):


    eligible = [t for t in trips
                if t.get("delivered") and (t.get("payment_term") or "") == IRS_PAYS]
    if not eligible:
        return {"done_pct": None, "done": 0, "measured": 0,
                "by_month": [], "by_movement": {},
                "target_pct": target_pct, "target_kind": target_kind(False),
                "health": None,
                "basis": _basis(0, len(trips)),
                "note": "No delivered, IRS-paid trip in this window."}

    def is_done(t):
        return str(t.get("bill_status") or "").strip().lower() == "yes"

    done = sum(1 for t in eligible if is_done(t))
    done_pct = _ratio(done, len(eligible))


    months = defaultdict(lambda: {"done": 0, "trips": 0})
    for t in eligible:
        when = t.get("execution_date")
        if when is None:
            continue
        m = months[f"{when.year:04d}-{when.month:02d}"]
        m["trips"] += 1
        m["done"] += 1 if is_done(t) else 0
    monthly = [{"month": k, "done": v["done"], "trips": v["trips"],
                "done_pct": _ratio(v["done"], v["trips"])}
               for k, v in sorted(months.items())]


    flows = defaultdict(lambda: {"done": 0, "trips": 0})
    for t in eligible:
        f = flows[t.get("movement_type") or "Unclassified"]
        f["trips"] += 1
        f["done"] += 1 if is_done(t) else 0

    return {
        "by_month": monthly,
        "by_movement": {k: {"done": v["done"], "trips": v["trips"],
                            "done_pct": _ratio(v["done"], v["trips"])}
                        for k, v in sorted(flows.items())},
        "done_pct": done_pct,
        "done": done,
        "outstanding": len(eligible) - done,
        "measured": len(eligible),
        "target_pct": target_pct,
        "target_kind": target_kind(False),


        "health": health(done_pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "basis": _basis(len(eligible), len(trips)),


        "note": ("Delivered and IRS-paid trips only; trips the customer pays "
                 "direct are excluded. A blank bilty counts as not done, which "
                 "is why a recent month reads low while billing catches up."),
    }


PAYMENT_TARGET_DAYS = 30


PAYMENT_BUCKETS = (
    ("<= 7", 7),
    ("8-15", 15),
    ("16-30", 30),
    ("31-60", 60),
    ("> 60", None),
)


def _payment_buckets(bills):


    rows = {label: {"bills": 0, "value": 0.0} for label, _ in PAYMENT_BUCKETS}
    for b in bills:
        submitted, paid_on = b.get("bill_submission"), b.get("payment_date")
        if not (submitted and paid_on):
            continue
        gap = (paid_on - submitted).days
        for label, upper in PAYMENT_BUCKETS:
            if upper is None or gap <= upper:
                rows[label]["bills"] += 1
                rows[label]["value"] += float(b.get("amount") or 0)
                break
    total = sum(r["bills"] for r in rows.values())


    return [{"label": label, "bills": rows[label]["bills"],
             "value": round(rows[label]["value"], 2),
             "pct": _ratio(rows[label]["bills"], total)}
            for label, _ in PAYMENT_BUCKETS]


PAID, UNPAID, DIRECT = "paid", "un-paid", "direct"


PAYMENT_TARGET_PCT = 90.0


def t14_payment_cycle(bills, target_days=PAYMENT_TARGET_DAYS, today=None,
                      target_pct=PAYMENT_TARGET_PCT):


    if not bills:
        return {"within_pct": None, "measured": 0, "bills": 0,
                "distribution": [],
                "outstanding": None, "outstanding_bills": 0,
                "overdue": None, "overdue_bills": 0,
                "target_days": target_days,
                "target_pct": target_pct, "target_kind": target_kind(False),
                "health": None,
                "basis": _basis(0, 0, "bills"),
                "note": "The transporter ledger is not loaded."}

    within = late = 0
    gaps = []
    outstanding = overdue = 0.0
    outstanding_bills = overdue_bills = 0

    for b in bills:
        submitted, paid_on = b.get("bill_submission"), b.get("payment_date")
        status = str(b.get("payment_status") or "").strip().lower()


        if submitted and paid_on:
            gap = (paid_on - submitted).days
            gaps.append(gap)
            if gap <= target_days:
                within += 1
            else:
                late += 1


        if status == UNPAID:
            value = float(b.get("amount") or 0)
            outstanding += value
            outstanding_bills += 1
            if today and submitted and (today - submitted).days > target_days:
                overdue += value
                overdue_bills += 1

    measured = within + late
    gaps.sort()


    if gaps:
        mid = len(gaps) // 2
        median = gaps[mid] if len(gaps) % 2 else round((gaps[mid - 1] + gaps[mid]) / 2, 1)
    else:
        median = None

    within_pct = _ratio(within, measured)
    return {
        "within_pct": within_pct,
        "within": within,
        "late": late,
        "measured": measured,
        "bills": len(bills),
        "target_pct": target_pct,
        "target_kind": target_kind(False),
        
        
        "health": health(within_pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "avg_days": round(sum(gaps) / len(gaps), 1) if gaps else None,


        "median_days": median,
        "distribution": _payment_buckets(bills),
        "outstanding": round(outstanding, 2),
        "outstanding_bills": outstanding_bills,
        
        
        "overdue": round(overdue, 2),
        "overdue_bills": overdue_bills,
        "target_days": target_days,
        "basis": _basis(measured, len(bills), "bills"),
        "note": ("Counted in BILLS, not trips — a bill can cover several "
                 "trucks and most name none. The whole ledger is read, not "
                 "just the period: money owed now may be for a move last "
                 "quarter."),
    }


RFD_ADHERENCE_TARGET_PCT = 95.0
MATERIAL_READINESS_TARGET_PCT = 95.0
ON_TIME_PACKING_TARGET_PCT = 95.0
PACK_TO_GATE_TARGET_PCT = 80.0
PACK_TO_GATE_TARGET_DAYS = 3
COSTED_TARGET_PCT = 100.0
COST_VARIANCE_TARGET_PCT = 5.0


FULL_COMPLIANCE_TARGET_PCT = 100.0

BACKLOG_GRACE_DAYS = 3


TARE_REVIEW_THRESHOLD_PCT = 30.0

SLIP_BUCKETS = (("1-7", 0, 7), ("8-15", 7, 15), ("16-30", 15, 30),
                (">30", 30, None))
TARE_BUCKETS = (("<=5%", None, 5.0), ("5-10%", 5.0, 10.0),
                ("10-20%", 10.0, 20.0), ("20-30%", 20.0, 30.0),
                (">30%", 30.0, None))


def _bucket(value, buckets):

    for label, low, high in buckets:
        if (low is None or value > low) and (high is None or value <= high):
            return label
    return None


def _rate(records, key, noun, target_pct, population):


    days = [r[key] for r in records if r.get(key) is not None]
    on_time = sum(1 for d in days if d <= 0)
    pct = _ratio(on_time, len(days))
    return {
        "on_time_pct": pct,
        "on_time": on_time,
        "late": len(days) - on_time,
        "measured": len(days),
        "median_overrun_days": _median([d for d in days if d > 0]),
        "target_pct": target_pct,
        "target_kind": target_kind(False),
        "health": health(pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "basis": _basis(len(days), population, noun),
    }


def p01_rfd_adherence(lines, target_pct=RFD_ADHERENCE_TARGET_PCT):


    block = _rate(lines, "rfd_slip_days", "packing lines", target_pct, len(lines))
    counts = {label: 0 for label, _, _ in SLIP_BUCKETS}
    for line in lines:
        slip = line.get("rfd_slip_days")
        if slip is None or slip <= 0:
            continue
        label = _bucket(slip, SLIP_BUCKETS)
        if label:
            counts[label] += 1
    block["slip_buckets"] = [{"bucket": label, "lines": counts[label]}
                             for label, _, _ in SLIP_BUCKETS]
    return block


def p02_material_readiness(lines, target_pct=MATERIAL_READINESS_TARGET_PCT):


    block = _rate(lines, "material_delay_days", "packing lines", target_pct,
                  len(lines))
    exact = sum(1 for r in lines if r.get("material_delay_days") == 0)
    block["exactly_on_target"] = exact
    block["note"] = (
        f"{exact:,} of {block['measured']:,} measured lines record an actual "
        "packing-material date equal to their target to the day, which is "
        "more likely typed from the target than observed.")
    return block


def p04_on_time_packing(lines, target_pct=ON_TIME_PACKING_TARGET_PCT):


    block = _rate(lines, "on_time_days", "packing lines", target_pct, len(lines))


    months = defaultdict(lambda: {"on_time": 0, "measured": 0})
    for line in lines:
        days, when = line.get("on_time_days"), line.get("packing_date")
        if days is None or when is None:
            continue
        month = months[_month(when)]
        month["measured"] += 1
        month["on_time"] += 1 if days <= 0 else 0
    block["by_month"] = [
        {"month": key, "on_time_pct": _ratio(v["on_time"], v["measured"]),
         "measured": v["measured"]}
        for key, v in sorted(months.items())]
    
    
    block["packed_on_rfd_day"] = sum(
        1 for r in lines
        if r.get("packing_date") is not None
        and r.get("packing_date") == r.get("actual_rfd_date"))
    return block


def p05_backlog(open_lines, today, grace_days=BACKLOG_GRACE_DAYS):


    openers = [r for r in open_lines if r.get("packing_status") != "Packed"]
    overdue = []
    overdue_any = 0
    for line in openers:
        target = line.get("target_packing_date")
        if target is None:
            continue
        days = (today - target).days
        if days > 0:
            overdue_any += 1
        if days > grace_days:
            overdue.append(line)

    statuses = defaultdict(int)
    for line in openers:
        statuses[line.get("packing_status") or "Not stated"] += 1

    without_rfd = sum(1 for r in openers if r.get("actual_rfd_date") is None)


    within_pct = _ratio(len(openers) - len(overdue), len(openers))
    return {
        "open": len(openers),
        "overdue": len(overdue),
        "within_pct": within_pct,
        "overdue_any": overdue_any,
        "grace_days": grace_days,
        "without_rfd": without_rfd,
        "scheduled": sum(1 for r in openers
                         if r.get("target_packing_date") is not None),
        "target_breaches": 0,
        "target_pct": FULL_COMPLIANCE_TARGET_PCT,
        "target_kind": target_kind(False),
        "health": health(within_pct, FULL_COMPLIANCE_TARGET_PCT, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "by_status": [{"status": key, "lines": value} for key, value
                      in sorted(statuses.items(), key=lambda kv: -kv[1])],
        "basis": _basis(len(openers), len(open_lines), "packing lines"),
        "note": ("Counted now rather than over the period — an unpacked line "
                 "has no packing date to window on. "
                 f"{without_rfd:,} open line(s) carry no Actual RFD date, so "
                 "they cannot be scheduled at all."),
    }


def p06_throughput(lines):


    months = defaultdict(lambda: {"packages": 0, "kg": 0.0, "lines": 0})
    for line in lines:
        when = line.get("packing_date")
        if when is None:
            continue
        month = months[_month(when)]
        month["packages"] += line.get("packages") or 0
        month["lines"] += 1
        if line.get("gross_weight") is not None:
            month["kg"] += float(line["gross_weight"])

    monthly = [{"month": key, "packages": v["packages"], "lines": v["lines"],
                "tonnes": round(v["kg"] / 1000, 1)}
               for key, v in sorted(months.items())]
    measured = len(monthly)
    dated = sum(1 for line in lines if line.get("packing_date") is not None)
    return {
        "by_month": monthly,
        "avg_packages": (round(sum(m["packages"] for m in monthly) / measured)
                         if measured else None),
        "avg_tonnes": (round(sum(m["tonnes"] for m in monthly) / measured, 1)
                       if measured else None),
        "avg_lines": (round(sum(m["lines"] for m in monthly) / measured)
                      if measured else None),
        "months": measured,
        "target_kind": None,
        "health": None,
        "basis": _basis(dated, len(lines), "packing lines"),
        "note": ("Averaged over the months that carry a packed line. No "
                 "target is shown: the framework measures throughput against "
                 "a monthly packing plan, which this system does not hold."),
    }


def p07_tare_ratio(lines, threshold_pct=TARE_REVIEW_THRESHOLD_PCT):


    gross_total = 0.0
    net_total = 0.0
    counts = {label: 0 for label, _, _ in TARE_BUCKETS}
    ratios = []
    over = 0
    negative = 0
    for line in lines:
        gross, net = line.get("gross_weight"), line.get("net_weight")
        if gross is None or net is None or not gross:
            continue
        gross, net = float(gross), float(net)
        gross_total += gross
        net_total += net
        ratio = (gross - net) / gross * 100
        ratios.append(ratio)
        if ratio < 0:
            negative += 1
        if ratio > threshold_pct:
            over += 1
        label = _bucket(ratio, TARE_BUCKETS)
        if label:
            counts[label] += 1

    measured = len(ratios)
    
    
    within_pct = _ratio(measured - over, measured)
    note = ("Judged on how many lines sit over the threshold. The framework "
            "also asks for a tare band per product type; none has been set, "
            "so none is claimed here.")
    if negative:
        note += (f" {negative:,} line(s) record a net weight above gross, "
                 "which is a weighing fault rather than a tare.")
    return {
        "tare_pct": _ratio(gross_total - net_total, gross_total),
        "tare_kg": round(gross_total - net_total, 1) if measured else None,
        "gross_kg": round(gross_total, 1) if measured else None,
        "median_line_pct": round(_median(ratios), 1) if measured else None,
        "over_threshold": over,
        "threshold_pct": threshold_pct,
        "negative": negative,
        "measured": measured,
        "within_pct": within_pct,
        "target_breaches": 0,
        "target_pct": FULL_COMPLIANCE_TARGET_PCT,
        "target_kind": target_kind(False),
        "health": health(within_pct, FULL_COMPLIANCE_TARGET_PCT, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "buckets": [{"bucket": label, "lines": counts[label]}
                    for label, _, _ in TARE_BUCKETS],
        "basis": _basis(measured, len(lines), "packing lines"),
        "note": note,
    }


def p08_pack_to_gate(lines, target_pct=PACK_TO_GATE_TARGET_PCT,
                     target_days=PACK_TO_GATE_TARGET_DAYS):


    days = [r["pack_to_gate_days"] for r in lines
            if r.get("pack_to_gate_days") is not None]
    negative = sum(1 for d in days if d < 0)
    measurable = [d for d in days if d >= 0]
    within = sum(1 for d in measurable if d <= target_days)
    pct = _ratio(within, len(measurable))


    months = defaultdict(lambda: {"within": 0, "measured": 0})
    for line in lines:
        dwell, when = line.get("pack_to_gate_days"), line.get("packing_date")
        if dwell is None or dwell < 0 or when is None:
            continue
        month = months[_month(when)]
        month["measured"] += 1
        month["within"] += 1 if dwell <= target_days else 0

    ordered = sorted(measurable)
    return {
        "within_pct": pct,
        "within": within,
        "late": len(measurable) - within,
        "measured": len(measurable),
        "negative": negative,
        "median_days": _median(measurable),
        "p90_days": (ordered[min(int(len(ordered) * 0.9), len(ordered) - 1)]
                     if ordered else None),
        "target_days": target_days,
        "target_pct": target_pct,
        "target_kind": target_kind(False),
        "health": health(pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "by_month": [
            {"month": key, "within_pct": _ratio(v["within"], v["measured"]),
             "measured": v["measured"]}
            for key, v in sorted(months.items())],
        "basis": _basis(len(measurable), len(lines), "packing lines"),
        "note": (f"{negative:,} line(s) record a gate-out before their own "
                 "packing date and are excluded rather than counted as fast "
                 "dispatches." if negative else None),
    }


def p09_cost_per_package(batches, target_pct=COSTED_TARGET_PCT,
                         variance_target_pct=COST_VARIANCE_TARGET_PCT):


    costed = [b for b in batches if b.get("packing_cost") is not None]
    actual_total = sum(float(b["packing_cost"]) for b in costed)
    packages = sum(b.get("packages") or 0 for b in costed)
    costed_pct = _ratio(len(costed), len(batches))

    comparable = [b for b in batches
                  if b.get("packing_cost") is not None
                  and b.get("quoted_packing_cost") is not None]
    budget = sum(float(b["quoted_packing_cost"]) for b in comparable)
    spent = sum(float(b["packing_cost"]) for b in comparable)

    months = defaultdict(lambda: {"cost": 0.0, "packages": 0})
    for batch in costed:
        when = batch.get("packing_date")
        if when is None:
            continue
        month = months[_month(when)]
        month["cost"] += float(batch["packing_cost"])
        month["packages"] += batch.get("packages") or 0

    return {
        "costed_pct": costed_pct,
        "costed": len(costed),
        "cost_per_package": (round(actual_total / packages)
                             if packages else None),
        "total_cost": round(actual_total, 2) if costed else None,
        "packages": packages,
        "variance_pct": _ratio(spent - budget, budget) if budget else None,
        "variance_target_pct": variance_target_pct,
        "variance_basis": _basis(len(comparable), len(batches), "batches"),
        "budget": round(budget, 2) if comparable else None,
        "target_pct": target_pct,
        "target_kind": target_kind(False),
        "health": health(costed_pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "by_month": [{"month": key,
                      "cost_per_package": (round(v["cost"] / v["packages"])
                                           if v["packages"] else None),
                      "packages": v["packages"]}
                     for key, v in sorted(months.items())],
        "basis": _basis(len(costed), len(batches), "batches"),
        "note": ("Read from the batch's own packing cost, which the shipping "
                 "plan fills. The framework reports 0% costed because it "
                 "reads the packing sheet's separate Actual Packing Cost "
                 "column, blank on every line — two different columns, not a "
                 "disagreement about one."),
    }


DAYS_WITHIN_TARGET_PCT = 80.0


HUB_DWELL_TARGET_DAYS = 7


HUB_DWELL_LONG_DAYS = 30


SAIL_WAIT_TARGET_DAYS = 7


DOCS_LEAD_DAYS = 3
DOCS_LEAD_TARGET_PCT = 98.0


TRANSIT_TARGET_DAYS = 45


ARRIVAL_ADHERENCE_TARGET_PCT = 80.0


CYCLE_TARGET_DAYS = 60

DWELL_BUCKETS = (("Before arrival", None, -1), ("0-3 d", -1, 3),
                 ("4-7 d", 3, 7), ("8-15 d", 7, 15),
                 ("16-30 d", 15, 30), ("Over 30 d", 30, None))
DOCS_BUCKETS = (("After sailing", None, -1), ("0-2 days", -1, 2),
                ("3-7 days", 2, 7), ("8-14 days", 7, 14),
                ("15+ days", 14, None))
TRANSIT_BUCKETS = (("30 d or less", None, 30), ("31-45 d", 30, 45),
                   ("46-60 d", 45, 60), ("61-90 d", 60, 90),
                   ("Over 90 d", 90, None))
DELAY_BUCKETS = (("On time", None, 0), ("1-7 d", 0, 7), ("8-15 d", 7, 15),
                 ("16-30 d", 15, 30), ("Over 30 d", 30, None))


SAIL_BUCKETS = (("Sailed before port-in", None, -1), ("0-3 d", -1, 3),
                ("4-7 d", 3, 7), ("8-15 d", 7, 15), ("Over 15 d", 15, None))
CYCLE_BUCKETS = (("45 d or less", None, 45), ("46-60 d", 45, 60),
                 ("61-90 d", 60, 90), ("91-120 d", 90, 120),
                 ("Over 120 d", 120, None))


def _p90(ordered):

    if not ordered:
        return None
    return float(ordered[min(int(len(ordered) * 0.9), len(ordered) - 1)])


def _spread(records, key, population, noun="shipments", buckets=None,
            within_days=None):


    days = [r[key] for r in records if r.get(key) is not None]
    ordered = sorted(days)
    block = {
        "mean_days": round(sum(days) / len(days), 1) if days else None,
        "p90_days": _p90(ordered),
        "measured": len(days),
        "basis": _basis(len(days), population, noun),
    }
    if within_days is not None:
        within = sum(1 for d in days if _within(within_days)(d))
        block["within"] = within
        block["short"] = len(days) - within
        block["within_pct"] = _ratio(within, len(days))
    if buckets:
        counts = {label: 0 for label, _, _ in buckets}
        for d in days:
            label = _bucket(d, buckets)
            if label:
                counts[label] += 1
        block["buckets"] = [{"bucket": label, "shipments": counts[label]}
                            for label, _, _ in buckets]
    return block


def _within(ceiling):


    return lambda d: 0 <= d <= ceiling


def _monthly_rate(records, key, date_key, test):


    months = defaultdict(lambda: {"passed": 0, "n": 0})
    for r in records:
        value, when = r.get(key), r.get(date_key)
        if value is None or when is None:
            continue
        q = months[_month(when)]
        q["n"] += 1
        q["passed"] += 1 if test(value) else 0
    return [{"month": q, "rate_pct": _ratio(v["passed"], v["n"]),
             "measured": v["n"]}
            for q, v in sorted(months.items())]


def _threshold_rate(records, key, test, noun, target_pct, population):


    days = [r[key] for r in records if r.get(key) is not None]
    within = sum(1 for d in days if test(d))
    pct = _ratio(within, len(days))
    return {
        "within_pct": pct,
        "within": within,
        "short": len(days) - within,
        "measured": len(days),
        "target_pct": target_pct,
        "target_kind": target_kind(False),
        "health": health(pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "basis": _basis(len(days), population, noun),
    }


def _days_health(within_pct, target_pct=DAYS_WITHIN_TARGET_PCT):


    return health(within_pct, target_pct, ceiling=False,
                  render=lambda v: f"{v:,.1f}%")


def _bucket_rows(days, buckets):
    counts = {label: 0 for label, _, _ in buckets}
    for d in days:
        label = _bucket(d, buckets)
        if label:
            counts[label] += 1
    return [{"bucket": label, "shipments": counts[label]}
            for label, _, _ in buckets]


def e01_hub_dwell(shipments, target_days=HUB_DWELL_TARGET_DAYS,
                  long_days=HUB_DWELL_LONG_DAYS):


    block = _spread(shipments, "hub_dwell_days", len(shipments),
                    buckets=DWELL_BUCKETS, within_days=target_days)
    days = [r["hub_dwell_days"] for r in shipments
            if r.get("hub_dwell_days") is not None]
    block["over_long"] = sum(1 for d in days if d > long_days)
    block["long_days"] = long_days


    block["before_arrival"] = sum(1 for d in days if d < 0)
    block["target_days"] = target_days
    block["target_pct"] = DAYS_WITHIN_TARGET_PCT
    block["target_kind"] = target_kind(False)
    block["health"] = _days_health(block["within_pct"])
    block["by_month"] = _monthly_rate(shipments, "hub_dwell_days",
                                          "port_in_date", _within(target_days))
    block["note"] = (
        f"{block['over_long']:,} shipment(s) waited more than {long_days} days. "
        "The sheet's own HUB Stayed Time column is deliberately not read: it "
        "is typed by hand and disagrees with this subtraction on 76 of its "
        "473 filled rows.")
    return block


def e02_cutoff_compliance(shipments):


    return t08_cutoff_compliance(shipments)


def e03_port_in_to_sail(shipments, target_days=SAIL_WAIT_TARGET_DAYS):


    block = _spread(shipments, "port_in_to_sail_days", len(shipments),
                    buckets=SAIL_BUCKETS, within_days=target_days)
    days = [r["port_in_to_sail_days"] for r in shipments
            if r.get("port_in_to_sail_days") is not None]
    block["over_15"] = sum(1 for d in days if d > 15)
    
    
    block["sailed_before_port_in"] = sum(1 for d in days if d < 0)
    block["target_days"] = target_days
    block["target_pct"] = DAYS_WITHIN_TARGET_PCT
    block["target_kind"] = target_kind(False)
    block["health"] = _days_health(block["within_pct"])
    block["by_month"] = _monthly_rate(shipments, "port_in_to_sail_days",
                                          "etd_sailing_date",
                                          _within(target_days))
    block["note"] = (
        f"{block['over_15']:,} shipment(s) waited more than 15 days. "
        f"{block['sailed_before_port_in']:,} record a sailing before their own "
        "port-in, which is a date fault rather than an instant departure.")
    return block


def e08_docs_lead(shipments, lead_days=DOCS_LEAD_DAYS,
                  target_pct=DOCS_LEAD_TARGET_PCT):


    block = _threshold_rate(shipments, "docs_lead_days",
                            lambda d: d >= lead_days, "shipments",
                            target_pct, len(shipments))
    days = [r["docs_lead_days"] for r in shipments
            if r.get("docs_lead_days") is not None]
    block["buckets"] = _bucket_rows(days, DOCS_BUCKETS)
    block["lead_days"] = lead_days
    block["after_sailing"] = sum(1 for d in days if d < 0)
    block["by_month"] = _monthly_rate(shipments, "docs_lead_days",
                                          "etd_sailing_date",
                                          lambda d: d >= lead_days)
    block["note"] = (
        "This lengthens when the documents come earlier OR when the vessel "
        "slips, and the column cannot tell those apart — which is why the "
        f"tile is judged on the {lead_days}-day rate rather than on the "
        f"median. {block['after_sailing']:,} shipment(s) cleared after sailing.")
    return block


def e04_transit_time(shipments, target_days=TRANSIT_TARGET_DAYS):


    block = _spread(shipments, "transit_days", len(shipments),
                    buckets=TRANSIT_BUCKETS, within_days=target_days)
    block["target_days"] = target_days
    block["target_pct"] = DAYS_WITHIN_TARGET_PCT
    block["target_kind"] = target_kind(False)
    block["health"] = _days_health(block["within_pct"])
    block["by_month"] = _monthly_rate(shipments, "transit_days",
                                          "etd_sailing_date", _within(target_days))
    block["note"] = (
        "The distribution is bimodal because the lanes differ — South Africa "
        "runs short, Latin America long — so one company median is a starting "
        "point rather than the final standard. Delivered shipments only: a "
        "batch short of Delivered carries an EXPECTED arrival, which the "
        "loader refuses to store as an actual.")
    return block


def e05_arrival_adherence(shipments, target_pct=ARRIVAL_ADHERENCE_TARGET_PCT):


    days = [r["arrival_delay_days"] for r in shipments
            if r.get("arrival_delay_days") is not None]
    on_time = sum(1 for d in days if d <= 0)
    pct = _ratio(on_time, len(days))
    return {
        "on_time_pct": pct,
        "on_time": on_time,
        "late": len(days) - on_time,
        "measured": len(days),
        "p90_days": _p90(sorted(days)),
        "buckets": _bucket_rows(days, DELAY_BUCKETS),
        "by_month": _monthly_rate(shipments, "arrival_delay_days",
                                      "etd_sailing_date", lambda d: d <= 0),
        "target_pct": target_pct,
        "target_kind": target_kind(False),
        "health": health(pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "basis": _basis(len(days), len(shipments), "shipments"),
        "note": ("The CRO arrival date is recorded once and not revised when "
                 "the line reschedules, so part of this gap is a bookkeeping "
                 "artefact rather than a late ship. A delay reason code would "
                 "separate controllable slippage from the carrier's own."),
    }


def e06_export_cycle(shipments, target_days=CYCLE_TARGET_DAYS):


    block = _spread(shipments, "cycle_days", len(shipments),
                    buckets=CYCLE_BUCKETS, within_days=target_days)
    block["target_days"] = target_days
    block["target_pct"] = DAYS_WITHIN_TARGET_PCT
    block["target_kind"] = target_kind(False)
    block["health"] = _days_health(block["within_pct"])
    block["by_month"] = _monthly_rate(shipments, "cycle_days",
                                          "etd_sailing_date", _within(target_days))

    legs = ("hub_dwell_days", "port_in_to_sail_days", "transit_days")
    full = [r for r in shipments
            if r.get("cycle_days") is not None
            and all(r.get(k) is not None for k in legs)]
    if full:
        mean = lambda k: sum(r[k] for r in full) / len(full)
        dwell, wait, sea = mean(legs[0]), mean(legs[1]), mean(legs[2])
        total = dwell + wait + sea
        block["legs"] = {
            "mean_days": round(total, 2),
            "rows": [
                {"leg": "HUB to port dwell", "mean_days": round(dwell, 2),
                 "share_pct": _ratio(dwell, total)},
                {"leg": "Port-in to sailing", "mean_days": round(wait, 2),
                 "share_pct": _ratio(wait, total)},
                {"leg": "Ocean transit", "mean_days": round(sea, 2),
                 "share_pct": _ratio(sea, total)},
            ],
            "basis": _basis(len(full), len(shipments), "shipments"),
        }
    else:
        block["legs"] = None
    block["note"] = (
        "The three legs add to this figure exactly, over the shipments "
        "carrying all four dates — so a slipping cycle can be explained by "
        "naming the leg that moved. Two thirds of it is time at sea, which "
        "nobody here controls; the leg to move is HUB dwell.")
    return block


def e09_throughput(shipments):


    sailed = [r for r in shipments if r.get("etd_sailing_date") is not None]
    weighed = [r for r in sailed if r.get("gross_weight")]

    months = defaultdict(lambda: {"shipments": 0, "kg": 0.0, "packages": 0})
    for r in sailed:
        q = months[_month(r["etd_sailing_date"])]
        q["shipments"] += 1
        q["kg"] += r.get("gross_weight") or 0.0
        q["packages"] += r.get("packages") or 0

    by_month = [{"month": key, "shipments": v["shipments"],
                   "tonnes": round(v["kg"] / 1000, 1),
                   "packages": v["packages"]}
                  for key, v in sorted(months.items())]
    total_kg = sum(r["gross_weight"] for r in weighed)
    return {
        "sailings": len(sailed),
        "avg_per_month": (round(len(sailed) / len(by_month), 1)
                            if by_month else None),
        "months": len(by_month),
        "tonnes": round(total_kg / 1000, 1) if weighed else None,
        "packages": sum(r.get("packages") or 0 for r in sailed) or None,
        "by_month": by_month,


        "target_pct": None,
        "target_kind": None,
        "health": None,
        "basis": _basis(len(sailed), len(shipments), "shipments"),
        "weight_basis": _basis(len(weighed), len(sailed), "sailed shipments"),
        "note": ("Volume, not performance: the business governs this against "
                 "a shipping-plan forecast the system does not hold, so the "
                 "tile reports and does not judge. Tonnage covers fewer "
                 "shipments than the count — gross weight is computed from "
                 "package box weights, which not every shipment carries."),
    }
