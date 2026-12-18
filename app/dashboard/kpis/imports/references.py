from app.dashboard.imports.calculations import IN_PROCESS_STATUSES
from app.dashboard.kpis.format import money
from app.dashboard.kpis.imports import calculations as calc
from app.dashboard.kpis.imports import stages as st
from app.dashboard.references import paginate, search_filter

PAGE_SIZE = 25


KEYS = [
    "on_time", "avg_delay", "delayed", "transit", "customs", "lead_time",
    "monthly_on_time", "transit_country", "lead_country", "lead_supplier", "pipeline",
]


def _units(lines, tab, date_from, date_to):
    units = (calc.line_units if tab == "shafts" else calc.consignment_units)(lines, date_from, date_to)
    arrived = calc.arrivals(units)
    open_units = [u for u in units if u["status"] in IN_PROCESS_STATUSES]
    return units, arrived, open_units


def _label(u):
    ref, number = u["reference"], u["number"]
    return ref if (not number or ref == number) else f"{ref} · #{number}"


def _detail(u, tab):
    if tab == "shafts":
        qty = calc.format_quantity(u["weight"])
        return " · ".join(x for x in (u.get("item"), u.get("specification"),
                                      f"{qty} pieces") if x)
    texts = [calc.line_text(l) for l in u.get("lines") or []]
    if len(texts) > 2:
        return "; ".join(texts[:2]) + f" (+{len(texts) - 2} more)"
    return "; ".join(texts) or None


def _meta(u):
    return " · ".join(x for x in (u["supplier"], u["origin"]) if x) or None


def _row(u, tab, badge, group=None):
    return {"id": f"{tab}-{u['id']}", "reference": _label(u), "detail": _detail(u, tab),
            "meta": _meta(u), "badge": badge, "group": group, "weight": u["weight"],
            "consignment": u.get("consignment_id", u["id"])}


def _vs_required(u):
    d = calc.days_late(u["arrival"], u["required"])
    if d > calc.DELAY_GRACE_DAYS:
        return f"{d} days late"
    if d > 0:
        return f"{d} days late (within grace)"
    return f"{-d} days early" if d < 0 else "on the required date"


def _month(u):
    return f"{u['arrival'].year:04d}-{u['arrival'].month:02d}"


def rows_for(lines, tab, key, date_from, date_to, today):

    if key not in KEYS:
        raise KeyError(key)
    units, arrived, open_units = _units(lines, tab, date_from, date_to)

    meas = [u for u in arrived if u["required"] is not None and u["arrival"] is not None]
    late = [u for u in meas if calc.is_late(u["arrival"], u["required"])]
    with_etd = [u for u in arrived if u["etd"] is not None and u["arrival"] is not None]
    customs = [(u, (u["gate_out"] - u["port_eta"]).days) for u in arrived
               if u["gate_out"] is not None and u["port_eta"] is not None]
    customs = [(u, d) for u, d in customs if d >= 0]
    with_lead = [u for u in arrived if u["requisition"] is not None and u["arrival"] is not None]

    transit = lambda u: f"{(u['arrival'] - u['etd']).days} days transit"
    leadtxt = lambda u: f"{(u['arrival'] - u['requisition']).days} days"

    if key == "on_time":
        return [_row(u, tab, _vs_required(u)) for u in sorted(meas, key=lambda u: (u["arrival"], u["reference"] or ""), reverse=True)]
    if key == "avg_delay":
        return [_row(u, tab, _vs_required(u)) for u in sorted(late, key=lambda u: -calc.days_late(u["arrival"], u["required"]))]
    if key == "delayed":
        out = []
        for u, kind, d, sort in calc._delayed_candidates(arrived, open_units, today):
            out.append((sort, _row(u, tab, f"{d} days late" if kind == "late" else f"{d} days overdue (open)")))
        out.sort(key=lambda t: (t[0], t[1]["reference"]), reverse=True)
        return [r for _s, r in out]
    if key == "transit":
        return [_row(u, tab, transit(u)) for u in sorted(with_etd, key=lambda u: (u["arrival"] - u["etd"]).days, reverse=True)]
    if key == "customs":
        return [_row(u, tab, f"{d} days") for u, d in sorted(customs, key=lambda t: -t[1])]
    if key == "lead_time":
        return [_row(u, tab, leadtxt(u)) for u in sorted(with_lead, key=lambda u: (u["arrival"] - u["requisition"]).days, reverse=True)]

    if key == "monthly_on_time":
        return [_row(u, tab, _vs_required(u), _month(u))
                for u in sorted(meas, key=lambda u: (_month(u), u["arrival"], u["reference"] or ""))]

    def grouped(source, name_of, badge_of, order):
        groups = {}
        for u in source:
            groups.setdefault(name_of(u), []).append(u)
        out = []
        for name in order:
            for u in sorted(groups.get(name, []), key=lambda u: (u["arrival"], u["reference"] or "")):
                out.append(_row(u, tab, badge_of(u), name))
        return out

    if key == "transit_country":
        order = [r["name"] for r in calc.transit_by_country(arrived)]
        return grouped(with_etd, lambda u: u["origin"] or calc.NO_ORIGIN, transit, order)
    if key == "lead_country":
        order = [r["name"] for r in calc.lead_by(arrived, "origin", calc.NO_ORIGIN)]
        return grouped(with_lead, lambda u: u["origin"] or calc.NO_ORIGIN, leadtxt, order)
    if key == "lead_supplier":
        order = [r["name"] for r in calc.lead_by(arrived, "supplier", calc.NO_SUPPLIER, calc.SUPPLIER_TOP)]
        return grouped(with_lead, lambda u: u["supplier"] or calc.NO_SUPPLIER, leadtxt, order)

    
    by_consignment = {}
    for r in lines:
        eta = r["period_eta"]
        if (r["status"] == calc.CLOSED and eta is not None and date_from <= eta <= date_to
                and (tab == "all" or r["is_shaft"])):
            by_consignment[r["consignment_id"]] = by_consignment.get(r["consignment_id"], 0.0) + float(r["value"] or 0)
    out = []
    for stage in st.STAGES:
        if stage == st.WORKS:
            source = arrived
        else:
            source = [u for u in open_units if st.stage_of(u["status"]) == stage]
        for u in sorted(source, key=lambda u: (u["reference"] or "", u["id"])):
            value = (by_consignment.get(u.get("consignment_id", u["id"]), 0.0)
                     if stage == st.WORKS and tab == "all" else (u["value"] or 0.0))
            if stage == st.WORKS and tab == "shafts":
                value = u["value"] or 0.0
            out.append(_row(u, tab, money(value), stage))
    return out


def reference_set(rows, tab, page=None, page_size=None, search=None):


    rows = search_filter(rows, search)
    unit = "line" if tab == "shafts" else "consignment"
    groups = len({r["consignment"] for r in rows})
    out = paginate(rows, page or 1, page_size or PAGE_SIZE, unit=unit,
                   groups=groups if tab == "shafts" else None,
                   group_unit="consignment" if tab == "shafts" else None)
    out["items"] = [{k: v for k, v in r.items() if k not in ("weight", "consignment")}
                    for r in out["items"]]
    out["weight_total"] = round(sum(r["weight"] for r in rows), 3)
    out["weight_unit"] = "pieces" if tab == "shafts" else "consignments"
    return out


def build_refs(lines, tab, date_from, date_to, today):

    return {key: reference_set(rows_for(lines, tab, key, date_from, date_to, today), tab)
            for key in KEYS}
