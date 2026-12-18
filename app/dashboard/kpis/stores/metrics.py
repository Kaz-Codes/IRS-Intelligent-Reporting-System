from app.dashboard.kpis import format as fmt
from app.dashboard.kpis.stores import calculations as calc
from app.dashboard.kpis.stores import framework as fw
from app.dashboard.kpis.stores import rules

NUMBER_KEYS = [
    "available", "consumed",
    "dead_value", "dead_lines", "slow_value",
    "fast_n", "fast_out",
    "iss_lines", "iss_value", "hold_lines", "hold_value", "traced_lines",
    "req_sum", "pend_sum", "req_n", "req_full",
    "avail_n", "avail_ok", "post_n", "post_ok",
]
LIST_KEYS = ["avail_days", "received_ages", "post_diffs", "lead_diffs"]

AT_LEAST = {"turnover", "issue_traceability", "fill_rate",
            "on_time_availability", "grn_posting"}   


def empty_components():
    return {**{k: 0.0 for k in NUMBER_KEYS}, **{k: [] for k in LIST_KEYS}}


def combine(parts):
    out = empty_components()
    for c in parts:
        for k in NUMBER_KEYS:
            out[k] += c.get(k, 0) or 0
        for k in LIST_KEYS:
            out[k].extend(c.get(k, []))
    return out


def compute_components(raw):

    latest_prepare = raw.get("latest_prepare")
    out = {}
    for f in raw["factories"]:
        code = f["code"]
        c = empty_components()
        c["available"] = float(raw["available"].get(code, 0) or 0)
        c["consumed"] = float(raw["consumed"].get(code, 0) or 0)

        
        mv = raw["movement"].get(code) or {}
        c["dead_value"] = float((mv.get("dead") or {}).get("value", 0) or 0)
        c["dead_lines"] = float((mv.get("dead") or {}).get("count", 0) or 0)
        c["slow_value"] = float((mv.get("slow") or {}).get("value", 0) or 0)

        for p in raw["positions"].get(code, []):
            
            if rules.is_fast_mover(p["movement"]):
                c["fast_n"] += 1
                if float(p["available_qty"] or 0) <= 0:
                    c["fast_out"] += 1
        
        i = raw["issuance"].get(code) or {}
        for k_src, k_dst in (("lines", "iss_lines"), ("value", "iss_value"), ("hold_lines", "hold_lines"),
                             ("hold_value", "hold_value"), ("traced_lines", "traced_lines")):
            c[k_dst] = float(i.get(k_src, 0) or 0)

        
        for r in raw["requests"].get(code, []):
            req_q, pend = float(r["req"] or 0), float(r["pending"] or 0)
            c["req_sum"] += req_q
            c["pend_sum"] += pend
            c["req_n"] += 1
            if pend == 0:
                c["req_full"] += 1
            if r["stock_in"] is not None:
                c["avail_n"] += 1
                if r["orig_required"] is not None and rules.available_on_time(r["stock_in"], r["orig_required"]):
                    c["avail_ok"] += 1
                if r["prepare"] is not None:
                    c["avail_days"].append((r["stock_in"] - r["prepare"]).days)
                if r.get("purchase_date") is not None:
                    c["post_n"] += 1
                    c["post_diffs"].append((r["stock_in"] - r["purchase_date"]).days)
                    if rules.grn_on_time(r["stock_in"], r["purchase_date"]):
                        c["post_ok"] += 1

        
        for r in raw["received"].get(code, []):
            c["received_ages"].append(rules.request_age(latest_prepare, r["stock_in"]))

        
        c["lead_diffs"] = list(raw["lead"].get(code, []))
        out[code] = c
    return out


def scopes_of(raw):

    codes = [f["code"] for f in raw["factories"]]
    out = {"GROUP": ("Group", codes)}
    for key, label, cs in raw["segments"]:
        out[key] = (label, list(cs))
    for f in raw["factories"]:
        out[f["code"]] = (f["name"], [f["code"]])
    return out


def _support(label, value, kind):
    return {"label": label, "value": value, "kind": kind}


def kpi_value(key, c, effective_days):


    spec = fw.KPIS[key]
    out = {"value": None, "kind": spec["unit"], "support": [], "measures": {}}

    sup, m = out["support"], out["measures"]

    if key in ("turnover", "days_on_hand"):
        days, turns = calc.runway(c["available"], c["consumed"], effective_days)
        if key == "turnover":
            out["value"] = None if turns is None else round(float(turns), 1)
            m["turnover"] = out["value"]
        else:
            out["value"] = days
            m["days"] = days
        sup += [_support("Available value", c["available"], "money"),
                _support("Issued (stock-matched)", c["consumed"], "money")]
    elif key == "dead_stock":
        v = rules.pct(c["dead_value"], c["available"])
        out["value"] = m["dead_pct"] = v
        sup += [_support("Dead stock value", c["dead_value"], "money"),
                _support("Dead positions", c["dead_lines"], "count"),
                _support("Slow moving value", c["slow_value"], "money"),
                _support("Slow moving share", rules.pct(c["slow_value"], c["available"]), "pct"),
                _support("Available value", c["available"], "money")]
    elif key == "fast_stockout":
        v = rules.pct(c["fast_out"], c["fast_n"])
        out["value"] = m["stockout_pct"] = v
        sup += [_support("Fast movers out of stock", c["fast_out"], "count"),
                _support("Fast movers", c["fast_n"], "count")]
    elif key == "issuance_on_hold":
        v = rules.pct(c["hold_lines"], c["iss_lines"])
        out["value"] = m["hold_pct"] = v
        sup += [_support("Lines on hold", c["hold_lines"], "count"), _support("Value on hold", c["hold_value"], "money"),
                _support("Issue lines", c["iss_lines"], "count")]
    elif key == "issue_traceability":
        v = rules.pct(c["traced_lines"], c["iss_lines"])
        out["value"] = m["traceable_pct"] = v
        sup += [_support("Lines with a job number", c["traced_lines"], "count"),
                _support("Issue lines", c["iss_lines"], "count")]
    elif key == "fill_rate":
        v = rules.pct(c["req_sum"] - c["pend_sum"], c["req_sum"])
        out["value"] = m["fill_pct"] = v
        sup += [_support("Fully filled requests", rules.pct(c["req_full"], c["req_n"]), "pct"),
                _support("Total requests", c["req_n"], "count"),
                _support("Requested qty", c["req_sum"], "number"), _support("Pending qty", c["pend_sum"], "number")]
    elif key == "on_time_availability":
        v = rules.pct(c["avail_ok"], c["avail_n"])
        out["value"] = m["on_time_pct"] = v
        sup += [_support("Median days, request to stock-in", rules.med(c["avail_days"]), "days"),
                _support("Requests with a stock-in date", c["avail_n"], "count"),
                _support("In stock on time", c["avail_ok"], "count")]
    elif key == "received_not_issued":
        ages = c["received_ages"]
        over = sum(1 for a in ages if a > rules.P.RECEIVED_NOT_ISSUED_DAYS)
        out["value"] = m["lines"] = over
        buckets = {b: 0 for b in rules.BUCKET_LABELS}
        for a in ages:
            buckets[rules.age_bucket(a)] += 1
        out["buckets"] = [{"label": b, "count": n} for b, n in buckets.items()]
        sup += [_support("Median age", rules.med(ages), "days"),
                _support("Received, not issued (all ages)", len(ages), "count")]
    elif key == "grn_posting":
        v = rules.pct(c["post_ok"], c["post_n"])
        out["value"] = m["grn_pct"] = v
        sup += [_support("Median days, purchase to stock-in", rules.med(c["post_diffs"]), "days"),
                _support("Requests with both dates", c["post_n"], "count"),
                _support("Posted within 2 days", c["post_ok"], "count")]
    elif key == "lead_time":
        d = c["lead_diffs"]
        median = rules.med(d)
        tail = rules.pct(sum(1 for x in d if x > rules.P.LEAD_TAIL_DAYS), len(d))
        out["value"] = m["median_days"] = median
        m["tail_pct"] = tail
        sup += [_support(f"Tail over {rules.P.LEAD_TAIL_DAYS} days", tail, "pct"),
                _support("Purchase lines", len(d), "count")]

    status, gap, unit = rules.evaluate(key, m)
    out["status"], out["gap"], out["gap_unit"] = status, gap, unit
    out["gap_text"] = gap_text(key, gap, unit) if status == "off_target" else None
    return out


def gap_text(key, gap, unit):
    if gap is None:
        return None
    amount = f"{int(gap):,} lines" if unit == "lines" else fmt.kpi_value(unit, gap)
    if key == "lead_time":
        return f"{amount} over target"
    return f"{amount} {'short of' if key in AT_LEAST else 'over'} target"


def all_scope_values(raw, comps):

    eff = raw.get("effective_days")
    out = {}
    for scope, (_label, codes) in scopes_of(raw).items():
        c = combine([comps[x] for x in codes])
        out[scope] = {k: kpi_value(k, c, eff) for k in rules.KEYS}
    return out


def _val(entry):
    return fmt.kpi_value(entry["kind"], entry["value"])


def card_insight(key, scope, scope_label, values, factories, target_text):


    here = values[scope][key]
    if here["value"] is None:
        return None
    parts = [f"{scope_label} is at {_val(here)} against a target of {target_text}"]
    if here["status"] == "on_target":
        parts[0] += ": on target."
    elif here["status"] == "off_target":
        parts[0] += f": off target, {here['gap_text']}."
    else:
        parts[0] += "."

    ranked = [(f["name"], f["code"], values[f["code"]][key]["value"]) for f in factories
              if values[f["code"]][key]["value"] is not None]
    if len(ranked) > 1:
        hi = max(ranked, key=lambda r: (r[2], r[1]))
        lo = min(ranked, key=lambda r: (r[2], r[1]))
        if hi[1] != lo[1] and hi[2] != lo[2]:
            kind = here["kind"]
            parts.append(f"{hi[0]} ({hi[1]}) is highest at {fmt.kpi_value(kind, hi[2])} and "
                         f"{lo[0]} ({lo[1]}) lowest at {fmt.kpi_value(kind, lo[2])}.")
    extra = SUPPORT_SENTENCE.get(key)
    if extra:
        s = extra(here)
        if s:
            parts.append(s)
    return " ".join(parts)


def _sup(entry, label):
    for s in entry["support"]:
        if s["label"] == label:
            return s["value"]
    return None


SUPPORT_SENTENCE = {
    "dead_stock": lambda e: (f"Dead stock is {fmt.money(_sup(e, 'Dead stock value'))} across "
                             f"{fmt.count(_sup(e, 'Dead positions'))} positions."),
    "fast_stockout": lambda e: (f"{fmt.count(_sup(e, 'Fast movers out of stock'))} of "
                                f"{fmt.count(_sup(e, 'Fast movers'))} fast movers have nothing available."),
    "issuance_on_hold": lambda e: (f"{fmt.count(_sup(e, 'Lines on hold'))} lines are on hold, worth "
                                   f"{fmt.money(_sup(e, 'Value on hold'))}."),
    "received_not_issued": lambda e: (f"{fmt.count(_sup(e, 'Received, not issued (all ages)'))} lines are received and not issued, "
                                      f"with a median age of {fmt.days(_sup(e, 'Median age'))} days."),
    "lead_time": lambda e: (f"The tail over {rules.P.LEAD_TAIL_DAYS} days is "
                            f"{fmt.pct(_sup(e, f'Tail over {rules.P.LEAD_TAIL_DAYS} days'))} "
                            f"of {fmt.count(_sup(e, 'Purchase lines'))} purchase lines."),
}
