from datetime import date

from app.dashboard.imports.calculations import DELAY_GRACE_DAYS, IN_PROCESS_STATUSES
from app.dashboard.kpis.imports import stages as st
from app.enums import Status

CLOSED = Status.ARRIVED_AT_WORKS.value
SUPPLIER_TOP = 10
NO_SUPPLIER = "No supplier"
NO_ORIGIN = "No origin"


def _f(v):
    return None if v is None else float(v)


def pct(part, whole):
    if not whole:
        return None
    return round(part / whole * 100, 1)


def wmean(pairs, digits=1):

    total = sum(w for _v, w in pairs)
    if not total:
        return None
    return round(sum(v * w for v, w in pairs) / total, digits)


def _earliest(values):
    values = [v for v in values if v is not None]
    return min(values) if values else None


def consignment_units(lines, date_from, date_to):

    grouped = {}
    for r in lines:
        grouped.setdefault(r["consignment_id"], []).append(r)

    units = []
    for cid, rows in grouped.items():
        head = rows[0]
        in_window = [r["period_eta"] for r in rows
                     if r["period_eta"] is not None and date_from <= r["period_eta"] <= date_to]
        values = [r["value"] for r in rows if r["value"] is not None]
        units.append({
            "id": cid, "weight": 1.0,
            "reference": head["reference"], "number": head["number"],
            "supplier": head["supplier"], "origin": head["origin"],
            "status": head["status"],
            "etd": head["etd"], "port_eta": head["port_eta"], "gate_out": head["gate_out"],
            "required": _earliest(r["required"] for r in rows),
            "requisition": _earliest(r["requisition"] for r in rows),
            
            
            "arrival": head["eta_works"] or (max(in_window) if in_window else None),
            "in_window": bool(in_window),
            
            
            "value": (_f(head["pkr_total"]) if head["pkr_total"] is not None
                      else round(sum(values), 2)),
            "pieces": None,
            
            "lines": [{"item": r["item_name"], "specification": r.get("specification"),
                       "quantity": _f(r["quantity"]), "uom": r.get("uom"),
                       "is_shaft": bool(r.get("is_shaft"))} for r in rows],
        })
    return units


def line_units(lines, date_from, date_to):

    units = []
    for r in lines:
        if not r["is_shaft"]:
            continue
        eta = r["period_eta"]
        units.append({
            "id": r["line_id"], "consignment_id": r["consignment_id"],
            "weight": float(r["quantity"] or 0),
            "reference": r["reference"], "number": r["number"],
            "supplier": r["supplier"], "origin": r["origin"], "status": r["status"],
            "etd": r["etd"], "port_eta": r["port_eta"], "gate_out": r["gate_out"],
            "required": r["required"], "requisition": r["requisition"],
            "item": r["item_name"], "specification": r.get("specification"),
            "uom": r.get("uom"),
            "arrival": eta,
            "in_window": eta is not None and date_from <= eta <= date_to,
            "value": _f(r["value"]), "pieces": float(r["quantity"] or 0),
        })
    return units


def arrivals(units):

    return [u for u in units if u["status"] == CLOSED and u["in_window"]]


def days_late(arrival, required):
    return (arrival - required).days


def is_late(arrival, required):


    return days_late(arrival, required) > DELAY_GRACE_DAYS


def overdue_open(units, today):


    out = []
    for u in units:
        if u["status"] not in IN_PROCESS_STATUSES or u["required"] is None:
            continue
        over = (today - u["required"]).days
        if over > DELAY_GRACE_DAYS:
            out.append({**u, "days_overdue": over})
    return out


def arrival_metrics(arrived, open_units, today):

    meas = [u for u in arrived if u["required"] is not None and u["arrival"] is not None]
    late = [u for u in meas if is_late(u["arrival"], u["required"])]
    on_time = [u for u in meas if not is_late(u["arrival"], u["required"])]
    total_w = sum(u["weight"] for u in arrived)
    meas_w = sum(u["weight"] for u in meas)
    late_w = sum(u["weight"] for u in late)
    on_w = sum(u["weight"] for u in on_time)

    overdue = overdue_open(open_units, today)
    overdue_w = sum(u["weight"] for u in overdue)

    transit = [(float((u["arrival"] - u["etd"]).days), u["weight"])
               for u in arrived if u["etd"] is not None and u["arrival"] is not None]

    customs_all = [(u, (u["gate_out"] - u["port_eta"]).days) for u in arrived
                   if u["gate_out"] is not None and u["port_eta"] is not None]
    customs = [(float(d), u["weight"]) for u, d in customs_all if d >= 0]
    customs_negative = [u for u, d in customs_all if d < 0]

    lead = [(float((u["arrival"] - u["requisition"]).days), u["weight"])
            for u in arrived if u["requisition"] is not None and u["arrival"] is not None]

    return {
        "arrivals": round(total_w, 3),
        "measurable": round(meas_w, 3),
        "not_measurable": round(total_w - meas_w, 3),
        "on_time": round(on_w, 3),
        "on_time_pct": pct(on_w, meas_w),
        "late": round(late_w, 3),
        "avg_delay": wmean([(float(days_late(u["arrival"], u["required"])), u["weight"]) for u in late]),
        "delayed": {"late": round(late_w, 3), "overdue": round(overdue_w, 3),
                    "total": round(late_w + overdue_w, 3)},
        "avg_transit": wmean(transit),
        "transit_n": round(sum(w for _v, w in transit), 3),
        "customs": wmean(customs),
        "customs_n": round(sum(w for _v, w in customs), 3),
        "customs_excluded": round(sum(u["weight"] for u in customs_negative), 3),
        "lead_time": wmean(lead),
        "lead_n": round(sum(w for _v, w in lead), 3),
    }


def monthly(arrived):

    months = {}
    for u in arrived:
        if u["arrival"] is None:
            continue
        key = f"{u['arrival'].year:04d}-{u['arrival'].month:02d}"
        months.setdefault(key, []).append(u)
    out = []
    for key in sorted(months):
        rows = months[key]
        meas = [u for u in rows if u["required"] is not None]
        late = [u for u in meas if is_late(u["arrival"], u["required"])]
        on_w = sum(u["weight"] for u in meas) - sum(u["weight"] for u in late)
        out.append({
            "month": key,
            "arrivals": round(sum(u["weight"] for u in rows), 3),
            "measurable": round(sum(u["weight"] for u in meas), 3),
            "on_time_pct": pct(on_w, sum(u["weight"] for u in meas)),
            "avg_delay": wmean([(float(days_late(u["arrival"], u["required"])), u["weight"]) for u in late]),
            "delayed": round(sum(u["weight"] for u in late), 3),
        })
    return out


def lead_by(arrived, key, label_none, top=None):


    groups = {}
    for u in arrived:
        groups.setdefault(u[key] or label_none, []).append(u)
    rows = []
    for name, us in groups.items():
        lead = [(float((u["arrival"] - u["requisition"]).days), u["weight"])
                for u in us if u["requisition"] is not None and u["arrival"] is not None]
        rows.append({"name": name, "arrivals": round(sum(u["weight"] for u in us), 3),
                     "lead_time": wmean(lead), "lead_n": round(sum(w for _v, w in lead), 3)})
    rows.sort(key=lambda r: (-r["arrivals"], r["name"]))
    return rows[:top] if top else rows


def supplier_table(arrived, open_units, today):


    names = {}
    for u in arrived:
        names.setdefault(u["supplier"] or NO_SUPPLIER, {"arr": [], "open": []})["arr"].append(u)
    for u in overdue_open(open_units, today):
        names.setdefault(u["supplier"] or NO_SUPPLIER, {"arr": [], "open": []})["open"].append(u)

    rows = []
    for name, g in names.items():
        m = arrival_metrics(g["arr"], [], today)
        overdue_w = sum(u["weight"] for u in g["open"])
        rows.append({
            "supplier": name, "arrivals": m["arrivals"], "measurable": m["measurable"],
            "on_time_pct": m["on_time_pct"], "avg_delay": m["avg_delay"],
            "delayed": round(m["late"] + overdue_w, 3),
            "late": m["late"], "overdue": round(overdue_w, 3),
            "lead_time": m["lead_time"],
        })
    rows.sort(key=lambda r: (-r["arrivals"], -r["delayed"], r["supplier"]))
    return rows


def pipeline(units, arrived, tab, lines, date_from, date_to):


    rows = {s: {"stage": s, "consignments": set(), "value": 0.0, "pieces": 0.0} for s in st.STAGES}

    for u in units:
        stage = st.stage_of(u["status"])
        if stage is None or stage == st.WORKS:
            continue
        r = rows[stage]
        r["consignments"].add(u.get("consignment_id", u["id"]))
        r["value"] += u["value"] or 0.0
        r["pieces"] += u["pieces"] or 0.0


    w = rows[st.WORKS]
    for r in lines:
        if tab == "shafts" and not r["is_shaft"]:
            continue
        eta = r["period_eta"]
        if r["status"] == CLOSED and eta is not None and date_from <= eta <= date_to:
            w["consignments"].add(r["consignment_id"])
            w["value"] += _f(r["value"]) or 0.0
            w["pieces"] += float(r["quantity"] or 0)
    return [{"stage": s, "count": len(r["consignments"]), "value": round(r["value"], 2),
             "pieces": round(r["pieces"], 3) if tab == "shafts" else None,
             "statuses": st.STATUSES_BY_STAGE[s]} for s, r in rows.items()]


def format_quantity(q):

    if q is None:
        return None
    text = f"{float(q):,.3f}".rstrip("0").rstrip(".")
    return text or "0"


def line_text(line):

    qty = format_quantity(line.get("quantity"))
    tail = " ".join(x for x in (qty, line.get("uom")) if x)
    return " · ".join(x for x in (line.get("item"), line.get("specification"), tail) if x)


def item_spec_text(item, specification):
    return " · ".join(x for x in (item, specification) if x)


def _delayed_candidates(arrived, open_units, today):
    rows = []
    for u in arrived:
        if u["required"] is not None and u["arrival"] is not None and is_late(u["arrival"], u["required"]):
            rows.append((u, "late", days_late(u["arrival"], u["required"]), u["arrival"]))
    for u in overdue_open(open_units, today):
        rows.append((u, "overdue", u["days_overdue"], u["required"]))
    return rows


def recent_delayed(arrived, open_units, today, tab="all"):


    rows = []
    for u, kind, d, sort in _delayed_candidates(arrived, open_units, today):
        rows.append({**_ref_row(u, tab), "kind": kind, "days": d, "sort": sort})

    if tab == "shafts":
        merged = {}
        for r in rows:
            key = (r["number"], r["supplier"], r["etd"], r["required"], r["eta_works"], r["kind"])
            m = merged.get(key)
            if m is None:
                merged[key] = {**r, "lines": 1, "items": list(r["items"])}
            else:
                m["weight"] = round(m["weight"] + r["weight"], 3)
                m["lines"] += 1
                for text in r["items"]:
                    if text not in m["items"]:
                        m["items"].append(text)
        rows = list(merged.values())
    else:


        kept = []
        for r in rows:
            if not r["items"]:
                continue
            r["lines"] = len(r["items"])
            kept.append(r)
        rows = kept

    rows.sort(key=lambda r: (r["sort"], r["reference"] or ""), reverse=True)
    for r in rows:
        r.pop("sort")
    return rows


def _ref_row(u, tab="all"):
    if tab == "shafts":
        items = [item_spec_text(u.get("item"), u.get("specification"))]
    else:
        items = [line_text(l) for l in u.get("lines") or [] if not l.get("is_shaft")]
    return {"reference": u["reference"], "number": u["number"], "supplier": u["supplier"],
            "origin": u["origin"], "etd": u["etd"], "required": u["required"],
            "eta_works": u["arrival"], "status": u["status"],
            "items": items, "weight": round(u["weight"], 3)}


def shaft_only_excluded(arrived, open_units, today):


    return sum(1 for u, _kind, _d, _s in _delayed_candidates(arrived, open_units, today)
               if not any(not l.get("is_shaft") for l in u.get("lines") or []))


def transit_by_country(arrived):


    groups = {}
    for u in arrived:
        groups.setdefault(u["origin"] or NO_ORIGIN, []).append(u)
    rows = []
    for name, us in groups.items():
        t = [(float((u["arrival"] - u["etd"]).days), u["weight"])
             for u in us if u["etd"] is not None and u["arrival"] is not None]
        rows.append({"name": name, "arrivals": round(sum(u["weight"] for u in us), 3),
                     "measurable": round(sum(w for _v, w in t), 3), "avg_transit": wmean(t)})
    rows.sort(key=lambda r: (-r["arrivals"], r["name"]))
    return rows


def build_tab(lines, tab, date_from, date_to, today):

    if tab == "shafts":
        units = line_units(lines, date_from, date_to)
    else:
        units = consignment_units(lines, date_from, date_to)
    arrived = arrivals(units)
    open_units = [u for u in units if u["status"] in IN_PROCESS_STATUSES]
    metrics = arrival_metrics(arrived, open_units, today)
    return {
        "unit": "pieces" if tab == "shafts" else "consignments",
        "metrics": metrics,
        "monthly": monthly(arrived),
        "lead_by_country": lead_by(arrived, "origin", NO_ORIGIN),
        "lead_by_supplier": lead_by(arrived, "supplier", NO_SUPPLIER, SUPPLIER_TOP),
        "pipeline": pipeline(units, arrived, tab, lines, date_from, date_to),
        "suppliers": supplier_table(arrived, open_units, today),
        "recent_delayed": recent_delayed(arrived, open_units, today, tab),
        
        "delayed_shaft_only": (shaft_only_excluded(arrived, open_units, today)
                               if tab == "all" else None),
        "transit_by_country": transit_by_country(arrived),
    }
