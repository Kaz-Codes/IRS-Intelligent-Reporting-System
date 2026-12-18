from app.dashboard import period as P
from app.dashboard.kpis.format import money
from app.dashboard.kpis.stores import metrics, requisitions as req, rules
from app.dashboard.references import paginate, search_filter

PAGE_SIZE = 25


KEYS = {
    "dead_stock": "position", "fast_stockout": "position",
    "issuance_on_hold": "line",
    "fill_rate": "request", "on_time_availability": "request", "received_not_issued": "request",
    "grn_posting": "request", "lead_time": "line",
    "fast": "position", "slow": "position", "dead": "position", "new_stock": "position",
    
    "partially_sourced": "request", "pending": "request",
}

CARD_KEYS = {"purchases": "line", "issuance": "line"}


def _row(rid, reference, detail, meta, badge):
    return {"id": rid, "reference": reference or "—", "detail": detail, "meta": meta, "badge": badge}


def _names(raw):
    return {f["code"]: f["name"] for f in raw["factories"]}


def rows_for(raw, key, scope):

    if key not in KEYS:
        raise KeyError(key)
    codes = metrics.scopes_of(raw)[scope][1]
    names = _names(raw)
    latest_prepare = raw.get("latest_prepare")
    out = []

    if key in ("dead_stock", "fast", "slow", "dead", "new_stock"):
        klass = {"dead_stock": "Dead", "dead": "Dead", "fast": "Fast moving", "slow": "Slow moving",
                 "new_stock": rules.NEW_STOCK_CLASS}[key]
        for code in codes:
            for p in raw["class_rows"][code][klass]:
                out.append((float(p["available_amount"] or 0), _row(
                    f"{code}-{p['item_code']}", p["item_code"], p["item_name"], names[code],
                    money(p["available_amount"]))))
    elif key == "fast_stockout":
        for code in codes:
            for p in raw["positions"][code]:
                if rules.is_fast_mover(p["movement"]) and float(p["available_qty"] or 0) <= 0:
                    out.append((0.0, _row(f"{code}-{p['item_code']}", p["item_code"], p["item_name"],
                                          names[code], "fast moving · nothing available")))
    elif key == "issuance_on_hold":
        for code in codes:
            for i, r in enumerate(raw["hold_rows"][code]):
                meta = f"{names[code]} · {r['status'] or 'no status'} · {r['date']}"
                out.append((r["value"], _row(f"{code}-{key}-{i}-{r['ref_no']}", r["ref_no"], r["item_name"], meta,
                                             money(r["value"]))))
    elif key in ("fill_rate", "on_time_availability", "grn_posting"):
        for code in codes:
            for i, r in enumerate(raw["requests"][code]):
                if key == "fill_rate" and float(r["pending"] or 0) != 0:   
                    badge = f"{float(r['pending']):g} pending of {float(r['req'] or 0):g}"
                    sort = abs(float(r["pending"]))
                elif key == "on_time_availability" and r["stock_in"] is not None and r["orig_required"] is not None \
                        and not rules.available_on_time(r["stock_in"], r["orig_required"]):
                    late = (r["stock_in"] - r["orig_required"]).days
                    badge, sort = f"{late} days late", late
                elif key == "grn_posting" and r["stock_in"] is not None and r.get("purchase_date") is not None \
                        and not rules.grn_on_time(r["stock_in"], r["purchase_date"]):
                    d = (r["stock_in"] - r["purchase_date"]).days
                    badge, sort = f"{d} days after purchase", d
                else:
                    continue
                out.append((sort, _row(f"{code}-{key}-{i}-{r['ref_no']}", r["ref_no"], r["item_name"],
                                       f"{names[code]} · {r['status']}", badge)))
    elif key in ("partially_sourced", "pending"):
        want = req.PARTIAL if key == "partially_sourced" else req.OPEN
        for code in codes:
            for i, r in enumerate(raw["requests"][code]):
                if req.bucket(r["status"], r["pending"]) == want:
                    pend = float(r["pending"] or 0)
                    out.append((pend, _row(f"{code}-{key}-{i}-{r['ref_no']}", r["ref_no"], r["item_name"],
                                           f"{names[code]} · {r['status']}",
                                           f"{pend:g} pending of {float(r['req'] or 0):g}")))
    elif key == "received_not_issued":
        for code in codes:
            for i, r in enumerate(raw["received"][code]):
                age = rules.request_age(latest_prepare, r["stock_in"])
                if age > P.RECEIVED_NOT_ISSUED_DAYS:
                    out.append((age, _row(f"{code}-rni-{i}-{r['ref_no']}", r["ref_no"], r["item_name"],
                                          f"{names[code]} · {r['status']}", f"{age} days since stock-in")))
    elif key == "lead_time":
        for code in codes:
            for i, r in enumerate(raw["lead_tail"][code]):
                out.append((r["diff"], _row(f"{code}-lead-{i}-{r['ref_no']}", r["ref_no"], r["item_name"],
                                            names[code], f"{r['diff']} days")))

    out.sort(key=lambda t: -t[0])
    return [r for _s, r in out]


def reference_set(rows, key, page=None, page_size=None, search=None):
    rows = search_filter(rows, search)
    return paginate(rows, page or 1, page_size or PAGE_SIZE, unit=KEYS[key])
