from app.dashboard.imports.calculations import DELAY_GRACE_DAYS
from app.dashboard.kpis.format import count, days, money, pct
from app.dashboard.kpis.imports import stages as st


def _n(v, unit):

    noun = "pieces" if unit == "pieces" else "consignments"
    v = round(v)
    if v == 1:
        noun = noun[:-1] if noun != "pieces" else "piece"
    return f"{count(v)} {noun}"


def tab_insights(block):
    m, unit = block["metrics"], block["unit"]
    out = []

    if m["arrivals"]:
        s = (f"On-time delivery was {pct(m['on_time_pct'])} across the {_n(m['measurable'], unit)} "
             f"that arrived against a required date (within {DELAY_GRACE_DAYS} days).")
        if m["not_measurable"]:
            s += f" {_n(m['not_measurable'], unit)} had no required date and could not be measured."
        out.append(s)
    else:
        out.append("Nothing arrived at Works in this period, so no delivery figure can be stated.")

    d = m["delayed"]
    if d["total"]:
        s = (f"{_n(d['late'], unit)} arrived late and {_n(d['overdue'], unit)} still open "
             f"are past their required date.")
        if m["avg_delay"] is not None:
            s += f" Late arrivals averaged {days(m['avg_delay'])} days after the required date."
        out.append(s)

    suppliers = [r for r in block["suppliers"] if r["measurable"] and r["on_time_pct"] is not None]
    if suppliers:
        most = suppliers[0]
        s = f"{most['supplier']} had the most arrivals ({_n(most['arrivals'], unit)})"
        lowest = min(suppliers, key=lambda r: (r["on_time_pct"], -r["measurable"], r["supplier"]))
        if lowest["supplier"] != most["supplier"]:
            s += (f"; {lowest['supplier']} had the lowest on-time delivery "
                  f"({pct(lowest['on_time_pct'])} of {_n(lowest['measurable'], unit)}).")
        else:
            s += f", with on-time delivery of {pct(most['on_time_pct'])}."
        out.append(s)

    if m["avg_transit"] is not None:
        s = f"Average transit, ETD to ETA Works, was {days(m['avg_transit'])} days."
        if m["customs"] is not None:
            s += f" The customs estimate, port ETA to gate-out, averaged {days(m['customs'])} days."
        out.append(s)

    open_rows = [r for r in block["pipeline"] if r["stage"] in st.OPEN_STAGES and r["count"]]
    if open_rows:
        top = max(open_rows, key=lambda r: (r["value"], r["stage"]))
        works = next(r for r in block["pipeline"] if r["stage"] == st.WORKS)
        out.append(f"The {top['stage']} stage is the largest open stage by value ({money(top['value'])}); "
                   f"{money(works['value'])} arrived at Works in the period.")
    return out
