from app.dashboard import period as P
from app.dashboard.kpis import format as fmt
from app.dashboard.kpis.version import KPIS_STORES_PAYLOAD_VERSION
from app.dashboard.kpis.stores import framework as fw
from app.dashboard.kpis.stores import lists, metrics, requisitions as req, rules, segments


TABS = ["executive"]


STANDARD_NAMES = [
    "TURNOVER_MIN", "DAYS_ON_HAND_MAX", "DEAD_STOCK_MAX_PCT", "STOCKOUT_MAX_PCT",
    "HOLD_MAX_PCT", "TRACEABILITY_MIN_PCT", "FILL_MIN_PCT",
    "ON_TIME_MIN_PCT", "RECEIVED_NOT_ISSUED_MAX_LINES", "GRN_POSTING_MIN_PCT",
    "LEAD_MEDIAN_MAX_DAYS", "LEAD_TAIL_MAX_PCT",
    "GRN_POST_DAYS", "RECEIVED_NOT_ISSUED_DAYS", "LEAD_TAIL_DAYS",
    "REQUISITION_AGED_DAYS",
]
TAB_SCOPE = {"executive": "GROUP", "foundries": "foundries", "machine_shops": "machine_shops"}
TOP_CATEGORIES = 10


def _exec_scopes(raw):


    return ["GROUP"] + [f["code"] for f in raw["factories"]]


def _tab_factories(raw, tab):
    if tab == "executive":
        return raw["factories"]
    codes = next(cs for k, _l, cs in raw["segments"] if k == tab)
    return [f for f in raw["factories"] if f["code"] in codes]


def _window(spec, raw):
    kind = spec["window"]
    base = fw.WINDOW_TEXT[kind]
    if kind == fw.PERIOD:
        return {"kind": kind, "text": f"{base}: {raw['period']['label']}"}
    return {"kind": kind, "text": base}


def _window_detail(key, raw):
    latest = raw.get("latest_issuance")
    lp = raw.get("latest_prepare")
    if key in ("dead_stock", "fast_stockout"):
        return f"3 and 12 months to {latest}"
    if key == "received_not_issued":
        return f"All time, aged to the latest requisition date ({lp})"
    return None


def _movement(raw):
    per = {}
    for f in raw["factories"]:
        per[f["code"]] = raw["movement"][f["code"]]
    scopes = {}
    for scope, (_label, codes) in metrics.scopes_of(raw).items():
        if scope not in _exec_scopes(raw):
            continue
        scopes[scope] = {k: {"count": sum(per[c][k]["count"] for c in codes),
                             "value": round(sum(per[c][k]["value"] for c in codes), 2)}
                         for k in ("fast", "slow", "dead")}
    return scopes


def _purchase_issuance(raw, scope_codes):
    cats = {}
    for code in scope_codes:
        for cat, v in (raw["purchase_vs_issuance"].get(code) or {}).items():
            e = cats.setdefault(cat, {"purchased": 0.0, "issued": 0.0})
            e["purchased"] += v["purchased"]
            e["issued"] += v["issued"]
    rows = [{"category": c, "purchased": round(v["purchased"], 2), "issued": round(v["issued"], 2),
             "net": round(v["purchased"] - v["issued"], 2)} for c, v in cats.items()]
    rows.sort(key=lambda r: (-max(r["purchased"], r["issued"]), r["category"]))
    return {"rows": rows[:TOP_CATEGORIES], "categories_total": len(rows),
            "purchased_total": round(sum(r["purchased"] for r in rows), 2),
            "issued_total": round(sum(r["issued"] for r in rows), 2)}


def _branch(raw, values):
    summary = raw["branch_summary"]
    scopes = metrics.scopes_of(raw)
    rows = []
    for scope, (label, codes) in scopes.items():
        if scope not in _exec_scopes(raw):
            continue
        s = req.roll_up(summary["units"], codes)
        rows.append({"scope": scope, "label": label, "total_requests": s["total"],
                     "fulfilled": s["fulfilled"], "partial": s["partial"], "open": s["open"],
                     "fill_pct": values[scope]["fill_rate"]["value"], "aged": s["aged_open"]})
    return {"rows": rows, "aged_label": req.AGED_LABEL,
            "excluded_unmapped": summary["excluded_unmapped"],
            "excluded_rejected": summary["excluded_rejected"],
            "latest_prepare_date": raw.get("latest_prepare"),
            "note": ("Five factory branches only; Corporate Office Central and Northstar Brothers (Pvt) Ltd. "
                     "are excluded. One row is one request. Pending = quantity still owed (pending quantity "
                     "above zero), Fulfilled otherwise; StoreRejected is left out.")}


def _sv(entry, label):
    return next(x["value"] for x in entry["support"] if x["label"] == label)


def _headline(values):
    g = values["GROUP"]
    return [
        {"label": "Available value and days on hand",
         "main": {"value": _sv(g["turnover"], "Available value"), "kind": "money"},
         "support": [{"label": "Days on hand", "value": g["days_on_hand"]["value"], "kind": "days"}]},
        {"label": "Dead stock",
         "main": {"value": _sv(g["dead_stock"], "Dead stock value"), "kind": "money"},
         "support": [{"label": "Of available value", "value": g["dead_stock"]["value"], "kind": "pct"},
                     {"label": "Positions", "value": _sv(g["dead_stock"], "Dead positions"), "kind": "count"}]},
        {"label": "On-time material availability",
         "main": {"value": g["on_time_availability"]["value"], "kind": "pct"},
         "support": [g["on_time_availability"]["support"][0]]},
        {"label": "Received, not issued",
         "main": {"value": g["received_not_issued"]["value"], "kind": "lines"},
         "support": [g["received_not_issued"]["support"][0]]},
    ]


def _first_90(raw, values):
    g = values["GROUP"]
    dead_n, dead_value = _sv(g["dead_stock"], "Dead positions"), _sv(g["dead_stock"], "Dead stock value")
    rni = g["received_not_issued"]["value"]
    hold, hold_value = _sv(g["issuance_on_hold"], "Lines on hold"), _sv(g["issuance_on_hold"], "Value on hold")
    return [
        {"step": 1, "title": "Review dead stock",
         "text": f"Review the {fmt.count(dead_n)} dead stock positions worth {fmt.money(dead_value)}."},
        {"step": 2, "title": "Clear the backlog",
         "text": (f"{fmt.count(rni)} requests have been received and not issued for over "
                  f"{P.RECEIVED_NOT_ISSUED_DAYS} days, and {fmt.count(hold)} issue lines worth "
                  f"{fmt.money(hold_value)} are on hold.")},
        {"step": 3, "title": "Track monthly",
         "text": f"Review the {fmt.count(len(rules.KEYS))} KPIs on this page at the monthly review."},
        {"step": 4, "title": "Review and reset targets", "text": "Review and reset the targets after two quarters."},
    ]


def _factory_cards(raw, comps, values):


    order = [f["code"] for f in raw["factories"]]
    cards = []
    for code in order + ["GROUP"]:
        codes = order if code == "GROUP" else [code]
        v = values[code]
        cards.append({
            "scope": code, "code": code,
            "name": "Group" if code == "GROUP" else next(f["name"] for f in raw["factories"] if f["code"] == code),
            "available": round(sum(comps[c]["available"] for c in codes), 2),
            "stock_days": v["days_on_hand"]["value"],
            "turnover": v["turnover"]["value"],
            "purchases": round(sum(raw["purchases"].get(c, 0) for c in codes), 2),
            "issued": round(sum((raw["issuance"].get(c) or {}).get("value", 0) for c in codes), 2),
            "issued_lines": int(sum((raw["issuance"].get(c) or {}).get("lines", 0) for c in codes)),
            "refs": raw["card_lists"][code],
        })
    return cards


def assemble(raw):
    comps = metrics.compute_components(raw)
    values = metrics.all_scope_values(raw, comps)
    scopes = metrics.scopes_of(raw)
    factories = raw["factories"]

    kpis = []
    for key in rules.KEYS:
        spec = fw.KPIS[key]
        insights, refs = {}, {}
        for tab in TABS:
            scope = TAB_SCOPE[tab]
            insights[tab] = metrics.card_insight(key, scope, scopes[scope][0], values,
                                                 _tab_factories(raw, tab), rules.TARGET_TEXT[key])
            if key in lists.KEYS:
                rs = lists.reference_set(lists.rows_for(raw, key, scope), key)
                refs[tab] = rs if rs["total"] else None
        kpis.append({
            "key": key, "pillar": spec["pillar"], "name": spec["name"],
            "description": spec["description"], "formula": spec["formula"], "unit": spec["unit"],
            "target": rules.TARGET_TEXT[key],
            "window": {**_window(spec, raw), "detail": _window_detail(key, raw)},
            "cadence": spec["cadence"][0], "owner": spec["cadence"][1], "source": spec["source"],
            "values": {scope: values[scope][key] for scope in _exec_scopes(raw)},
            "insights": insights, "refs": refs,
        })

    movement_scopes = _movement(raw)
    movement_refs = {tab: {k: lists.reference_set(lists.rows_for(raw, k, TAB_SCOPE[tab]), k)
                           for k in ("fast", "slow", "dead")} for tab in TABS}
    purchase = {tab: _purchase_issuance(raw, scopes[TAB_SCOPE[tab]][1]) for tab in TABS}

    return {
        "payload_version": KPIS_STORES_PAYLOAD_VERSION,
        "period": raw["period"], "coverage": raw["coverage"],
        "effective_days": raw["effective_days"],
        "latest_issuance": raw["latest_issuance"], "latest_prepare": raw["latest_prepare"],
        "factories": factories,
        "segments": [{"key": k, "label": l, "codes": list(c)} for k, l, c in raw["segments"]],
        "scopes": {s: {"label": l, "codes": c} for s, (l, c) in scopes.items() if s in _exec_scopes(raw)},
        "segment_tabs": segments.build(raw, comps, values),
        "pillars": fw.PILLARS,
        "factory_cards": _factory_cards(raw, comps, values),
        "kpis": kpis,
        "headline": _headline(values),
        "stock_value": raw["stock_value_total"],
        "movement": {"scopes": movement_scopes, "refs": movement_refs, "windows": fw.MOVEMENT_WINDOWS},
        "purchase_vs_issuance": purchase,
        "branch_by_factory": _branch(raw, values),
        "data_sources": raw["data_sources"],
        "first_90_days": _first_90(raw, values),
        "reference_page_size": lists.PAGE_SIZE,
        "standards": {k: getattr(P, k) for k in STANDARD_NAMES},
        "targets": rules.TARGET_TEXT,
        "basis": {
            "available": "Values are available value, except the Total stock value on the Foundries and Machine Shops factory cards, which is the whole stock held.",
            "positions": "An item is a stock position: one item at one branch.",
            "status": "On target / Off target is judged on the published, rounded value.",
        },
    }
