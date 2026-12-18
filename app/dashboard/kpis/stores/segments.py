from app.dashboard.inventory.trend import UNCATEGORISED, top_categories
from app.dashboard.kpis import format as fmt
from app.dashboard.kpis.stores import calculations as calc
from app.dashboard.kpis.stores import lists, metrics, requisitions as req
from app.dashboard.kpis.stores import rules

TOP = 9
OTHERS = "Others"
PARTIAL_LABEL = "Partially sourced"
PENDING_LABEL = "Pending"


def _name(category):
    return (category or "").strip() or UNCATEGORISED


def purchase_block(raw, codes):

    merged = {}
    for code in codes:
        for category, v in (raw["purchase_vs_issuance"].get(code) or {}).items():
            m = merged.setdefault(_name(category), {"purchased": 0.0, "issued": 0.0})
            m["purchased"] += v["purchased"]
            m["issued"] += v["issued"]

    total = {k: sum(v[k] for v in merged.values()) for k in ("purchased", "issued")}
    ranked = sorted((c for c in merged if c != UNCATEGORISED),
                    key=lambda c: (-max(merged[c]["purchased"], merged[c]["issued"]), c))
    named = ranked[:TOP]

    def row(category, fig, is_others=False):
        return {"category": category, "is_others": is_others,
                "purchased": round(fig["purchased"], 2), "issued": round(fig["issued"], 2),
                "net": round(fig["purchased"] - fig["issued"], 2)}

    rows = [row(c, merged[c]) for c in named]
    rest = [c for c in merged if c not in named]
    if any(merged[c]["purchased"] or merged[c]["issued"] for c in rest):
        
        rows.append(row(OTHERS, {k: total[k] - sum(merged[c][k] for c in named) for k in total}, True))
    return {"rows": rows,
            "totals": {"purchased": round(total["purchased"], 2), "issued": round(total["issued"], 2),
                       "net": round(total["purchased"] - total["issued"], 2)}}


def _merge(raw, codes):
    merged = {}
    for code in codes:
        for category, v in raw["categories"][code].items():
            m = merged.setdefault(category, {"available": 0.0, "consumed": 0.0})
            for k in m:
                m[k] += v[k]
    return merged


def _days_row(category, fig, effective_days, is_others=False):
    days, turns = calc.runway(fig["available"], fig["consumed"], effective_days)
    return {
        "category": category, "is_others": is_others,
        "available": round(fig["available"], 2), "consumed": round(fig["consumed"], 2),
        "stock_days": days, "turnover": None if turns is None else round(float(turns), 1),
        "no_issuance": fig["consumed"] <= 0,
    }


def days_block(raw, codes):

    merged = _merge(raw, codes)
    eff = raw.get("effective_days")
    total = {k: sum(v[k] for v in merged.values()) for k in ("available", "consumed")}

    
    ranked_rows = [r for code in codes for r in raw["category_rows"][code]
                   if (r["category"] or UNCATEGORISED) != UNCATEGORISED]
    ranked = top_categories(ranked_rows, raw["period_days"], limit=TOP)["categories"]
    names = [c["name"] for c in ranked if not c["is_others"]]

    rows = [_days_row(n, merged.get(n, {"available": 0.0, "consumed": 0.0}), eff) for n in names]
    remaining = {c: v for c, v in merged.items() if c not in names and (v["available"] or v["consumed"])}
    if remaining:
        other = {k: total[k] - sum(merged[n][k] for n in names if n in merged) for k in total}
        rows.append(_days_row(OTHERS, other, eff, is_others=True))

    days, turns = calc.runway(total["available"], total["consumed"], eff)
    return {
        "rows": rows,
        "totals": {"available": round(total["available"], 2), "consumed": round(total["consumed"], 2),
                   "stock_days": days, "turnover": None if turns is None else round(float(turns), 1)},
    }


def request_row(scope, label, codes, summary, comps):
    s = req.roll_up(summary["units"], codes)
    c = metrics.combine([comps[x] for x in codes])
    fill = rules.pct(c["req_sum"] - c["pend_sum"], c["req_sum"])      
    return {"scope": scope, "label": label, "total": s["total"], "fulfilled": s["fulfilled"],
            "partial": s["partial"], "open": s["open"], "fill_pct": fill}


def insight_purchases(label, block):
    rows = [r for r in block["rows"] if r["purchased"] > 0 or r["issued"] > 0]
    if not rows:
        return f"{label} has no purchases and no issuance in this period."
    t = block["totals"]
    parts = [f"{label} purchased {fmt.money(t['purchased'])} and issued {fmt.money(t['issued'])} in the period."]
    if t["purchased"] > 0:
        top = max(rows, key=lambda r: (r["purchased"], r["category"]))
        parts.append(f"{top['category']} was the largest purchase ({fmt.money(top['purchased'])}).")
    if t["issued"] > 0:
        lead = max(rows, key=lambda r: (r["issued"], r["category"]))
        parts.append(f"{lead['category']} issued the most ({fmt.money(lead['issued'])}).")
    return " ".join(parts)


def insight_days(label, block):
    t = block["totals"]
    with_days = [r for r in block["rows"] if r["stock_days"] is not None]
    none = sum(1 for r in block["rows"] if r["no_issuance"])
    if not with_days:
        return f"No category in {label} has issuance in this period, so no stock days can be stated."
    hi = max(with_days, key=lambda r: (r["stock_days"], r["category"]))
    lo = min(with_days, key=lambda r: (r["stock_days"], r["category"]))
    parts = [f"{label} holds {fmt.days(t['stock_days'])} days of stock overall."]
    if hi["category"] != lo["category"]:
        parts.append(f"{hi['category']} has the most stock days ({fmt.days(hi['stock_days'])}) and "
                     f"{lo['category']} the fewest ({fmt.days(lo['stock_days'])}).")
    if none:
        verb = "shows" if none == 1 else "show"
        parts.append(f"{fmt.count(none)} of the {fmt.count(len(block['rows']))} bars {verb} no issuance in the period.")
    return " ".join(parts)


def insight_requests(row):
    if not row["total"]:
        return f"{row['label']} has no requests in this period."
    s = (f"{fmt.count(row['fulfilled'])} of {fmt.count(row['total'])} requests in {row['label']} are fulfilled, "
         f"{fmt.count(row['partial'])} partially sourced and {fmt.count(row['open'])} pending.")
    if row["fill_pct"] is not None:
        s += f" The fill rate is {fmt.pct(row['fill_pct'])}."
    return s


CLASS_KEYS = ("fast", "slow", "dead", "new_stock")


def _card(raw, comps, values, code):
    f = next(f for f in raw["factories"] if f["code"] == code)
    mv = raw["movement"][code]
    available = comps[code]["available"]
    
    klass = {k: {**mv[k], "share": calc.share(mv[k]["value"], available)} for k in CLASS_KEYS}
    return {
        "scope": code, "code": code, "name": f["name"],
        "stock_value": round(raw["stock_value"].get(code, 0.0), 2),
        "available": round(available, 2),
        "stock_days": values[code]["days_on_hand"]["value"],
        "turnover": values[code]["turnover"]["value"],
        **klass,
        "refs": {k: lists.reference_set(lists.rows_for(raw, k, code), k) for k in CLASS_KEYS},
    }


def build(raw, comps, values):

    scopes = metrics.scopes_of(raw)
    summary = raw["branch_summary"]
    out = {}
    for key, label, codes in raw["segments"]:
        blocks = {}
        table = []
        for scope in [key] + list(codes):
            scope_label, scope_codes = scopes[scope]
            purchases = purchase_block(raw, scope_codes)
            days = days_block(raw, scope_codes)
            rrow = request_row(scope, scope_label, scope_codes, summary, comps)
            blocks[scope] = {
                "label": scope_label,
                "purchases_vs_issuance": purchases,
                "categories": days,
                "requests": rrow,
                "refs": {
                    "partially_sourced": lists.reference_set(lists.rows_for(raw, "partially_sourced", scope),
                                                             "partially_sourced"),
                    "pending": lists.reference_set(lists.rows_for(raw, "pending", scope), "pending"),
                },
                "insights": {"purchases": insight_purchases(scope_label, purchases),
                             "days": insight_days(scope_label, days),
                             "requests": insight_requests(rrow)},
            }
            table.append(rrow)
        out[key] = {
            "key": key, "label": label, "codes": list(codes),
            "cards": [_card(raw, comps, values, c) for c in codes],
            "scopes": blocks,
            "request_table": table,
            "labels": {"partial": PARTIAL_LABEL, "open": PENDING_LABEL},
        }
    return out
