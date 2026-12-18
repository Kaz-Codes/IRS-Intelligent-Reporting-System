from app.dashboard.kpis.purchases.calculations import _ratio

GOOD, WARN, BAD = "good", "normal", "bad"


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


def _p01(block):

    rows = [
        ("On time", block["on_time"], None, GOOD),
        ("Delayed", block["delayed"], None, BAD),
    ]
    measured = block["measured"]
    if block["pending"]:


        rows.append(("Not yet purchased", block["pending"], None, None))
        measured += block["pending"]
    return _strip("orders", measured, rows)


def _p02(block):


    money = _money

    rows = [
        ("On time", None, money(block["on_time_value"]), GOOD),
        ("Delayed", None, money(block["delayed_value"]), BAD),
    ]
    if block["pending_value"]:
        rows.append(("Not yet purchased", None, money(block["pending_value"]), None))


    total = block["measured_value"] + block["pending_value"]
    if not total:
        return None
    rows = [(label, None, value, status) for label, _, value, status in rows]
    strip = _strip("orders", block["measured"], rows)
    if strip:
        for row, amount in zip(strip["rows"], [block["on_time_value"],
                                               block["delayed_value"],
                                               block["pending_value"]]):
            row["pct"] = _ratio(amount, total)
    return strip


def _p04(block):

    buckets = {r["bucket"]: r["orders"] for r in block.get("distribution") or []}
    if not buckets:
        return None
    labels = list(buckets)


    rows = [(labels[0], buckets[labels[0]], None, GOOD)]
    for label in labels[1:-1]:
        rows.append((label, buckets[label], None, WARN))
    if len(labels) > 1:
        rows.append((labels[-1], buckets[labels[-1]], None, BAD))
    return _strip("orders", sum(buckets.values()), rows)


def _p05(block):


    cats = block.get("by_category") or []
    if not cats:
        return None
    total = block.get("excess") or 0
    named = sum(c["excess"] for c in cats)
    rows = [(c["label"], None, f"PKR {c['excess']/1e6:,.1f}m", None) for c in cats[:4]]
    rest = total - named
    if rest > 1:
        rows.append(("Other categories", None, f"PKR {rest/1e6:,.1f}m", None))


    strip = _strip("item-years", block.get("item_years") or 0, rows,
                   kind="composition")
    if strip:


        for row, c in zip(strip["rows"], cats[:4]):
            row["pct"] = c["share"]
        if rest > 1:
            strip["rows"][-1]["pct"] = _ratio(rest, total)
    return strip


def _p06(block):

    buckets = {r["bucket"]: r["item_years"] for r in block.get("distribution") or []}
    if not buckets:
        return None
    labels = list(buckets)
    rows = [(labels[0], buckets[labels[0]], None, GOOD),
            (labels[1], buckets[labels[1]], None, GOOD)]
    for label in labels[2:]:
        rows.append((label, buckets[label], None, BAD))
    return _strip("item-years", sum(buckets.values()), rows)


def _money(amount):
    return f"PKR {amount/1e6:,.1f}m" if amount else None


def _p08(block):


    rows_in = block.get("top_by_value_rows") or []
    suppliers = block.get("suppliers") or 0
    if not rows_in or not suppliers:
        return None

    bands, seen = [], 0
    for label, take in (("Largest supplier", 1), ("Next 4", 4), ("Next 5", 5)):
        chunk = rows_in[seen:seen + take]
        if not chunk:
            break
        bands.append((label, len(chunk),
                      _money(sum(r["spend"] for r in chunk)),
                      sum(r["spend_pct"] or 0 for r in chunk)))
        seen += len(chunk)

    rest = suppliers - seen
    if rest > 0:
        rest_spend = (block["total_spend"]
                      - sum(r["spend"] for r in rows_in[:seen]))
        bands.append((f"The other {rest:,}", rest, _money(rest_spend),
                      _ratio(rest_spend, block["total_spend"])))

    strip = _strip("suppliers", suppliers,
                   [(l, c, v, None) for l, c, v, _ in bands], kind="composition")
    if strip:


        for row, (_, _, _, pct) in zip(strip["rows"], bands):
            row["pct"] = round(pct, 1) if pct is not None else None
    return strip


def _p09(block):

    rows = [
        ("Two or more suppliers", block["multi_items"],
         _money(block["multi_spend"]), GOOD),
        ("Single supplier", block["single_items"],
         _money(block["single_spend"]), BAD),
    ]
    measured = block["multi_items"] + block["single_items"]
    if block["unattributed_items"]:


        rows.append(("No supplier recorded", block["unattributed_items"],
                     _money(block["unattributed_spend"]), None))
        measured += block["unattributed_items"]
    return _strip("item codes", measured, rows)


def _p11(block):


    rows_in = block.get("rows") or []
    orders = sum(r["orders"] for r in rows_in)
    if not rows_in or not orders:
        return None

    named = rows_in[:4]
    bands = [(r["officer"], r["orders"], _money(r["spend"]), None) for r in named]
    rest = rows_in[4:]
    if rest:
        bands.append((f"The other {len(rest):,}",
                      sum(r["orders"] for r in rest),
                      _money(sum(r["spend"] for r in rest)), None))
    return _strip("orders", orders, bands, kind="composition")


def _p12(block):

    rows_in = block.get("rows") or []
    if not rows_in:
        return None

    ordered = ([r for r in rows_in if r["mode"] == "On Advance"]
               + [r for r in rows_in if r["mode"] != "On Advance"])
    bands = [(r["mode"], r["orders"], _money(r["spend"]), None) for r in ordered]
    strip = _strip("orders", sum(r["orders"] for r in rows_in), bands,
                   kind="composition")
    if strip:


        for row, r in zip(strip["rows"], ordered):
            row["pct"] = r["spend_pct"]
    return strip


BUILDERS = {
    "delivery": {
        "p01_on_time": _p01,
        "p02_on_time_value": _p02,
        "p04_cycle_time": _p04,
    },
    "cost": {
        "p05_price_variance": _p05,
        "p06_supplier_spread": _p06,
    },
    "supplier_base": {
        "p08_concentration": _p08,
        "p09_single_source": _p09,
    },
    "process": {
        "p11_buyer_load": _p11,
        "p12_payment_mode": _p12,
    },
}


def attach(tab, block):


    for key, build in BUILDERS.get(tab, {}).items():
        if key in block:
            block[key]["bands"] = build(block[key])
    return block
