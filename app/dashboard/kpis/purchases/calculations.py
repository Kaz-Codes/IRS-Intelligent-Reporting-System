from collections import defaultdict

from app.dashboard.purchases.calculations import (
    STATUS_COMPLETED, STATUS_DELAYED, STATUS_PENDING,
)


def _ratio(part, whole, places=1):

    if not whole:
        return None
    return round(float(part) / float(whole) * 100, places)


def _basis(measurable, population, noun="purchase orders"):


    return {
        "measurable": measurable,
        "population": population,
        "noun": noun,
        "coverage_pct": _ratio(measurable, population),
    }


from app.dashboard.kpis.logistics.calculations import health, target_kind  # noqa: E402


ON_TIME_TARGET_PCT = 95.0


INTERNAL_LEG_TARGET_DAYS = 3


INTERNAL_LEG_TARGET_PCT = 80.0


def _series_key(prefix, name):


    return prefix + "_" + "".join(c if c.isalnum() else "_" for c in name)


def _branch_split(orders, bucket_of, buckets, measurable):


    labels = [label for label, _ in buckets]
    per = {}
    unstated = 0

    for order in orders:
        if not measurable(order):
            continue
        branch = order.get("branch")
        if not branch:
            unstated += 1
            continue
        band = bucket_of(order)
        if band is None:
            continue
        cell = per.setdefault(branch, {label: [0, 0.0] for label in labels})
        cell[band][0] += 1
        cell[band][1] += order.get("value") or 0.0

    rows = []
    for branch, cell in per.items():
        measured = sum(c for c, _ in cell.values())
        if not measured:
            continue
        row = {"branch": branch, "measured": measured,
               "value": round(sum(v for _, v in cell.values()), 2)}
        for label in labels:
            key = _series_key("band", label)
            count, value = cell[label]
            row[key] = _ratio(count, measured)
            
            
            row[f"{key}_count"] = count


            row[f"{key}_value"] = round(value, 2)
        rows.append(row)

    rows.sort(key=lambda r: -r["measured"])
    return {
        "bands": [{"name": label, "key": _series_key("band", label)}
                  for label in labels],
        "rows": rows,
        "unstated": unstated,
    }


def p01_on_time(orders, target_pct=ON_TIME_TARGET_PCT):


    counts = defaultdict(int)
    for order in orders:
        counts[order["status"]] += 1

    on_time = counts[STATUS_COMPLETED]
    delayed = counts[STATUS_DELAYED]
    pending = counts[STATUS_PENDING]
    purchased = on_time + delayed

    on_time_pct = _ratio(on_time, purchased)

    late_days = [o["days_late"] for o in orders if o["days_late"] is not None]

    return {
        "on_time_pct": on_time_pct,
        "delayed_pct": _ratio(delayed, purchased),
        "on_time": on_time,
        "delayed": delayed,
        "pending": pending,
        "measured": purchased,


        "avg_days_late": round(sum(late_days) / len(late_days), 1) if late_days else None,
        "target_pct": target_pct,
        "target_kind": target_kind(False),
        "health": health(on_time_pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "distribution": _late_buckets(orders),
        "by_branch": _branch_split(
            orders,
            bucket_of=lambda o: _bucket(o["days_late"] or 0, LATE_BUCKETS),
            buckets=LATE_BUCKETS,
            measurable=lambda o: o["status"] != STATUS_PENDING,
        ),
        "by_month": _monthly_rate(orders),
        "by_branch_month": _branch_monthly(orders),
        "basis": _basis(purchased, len(orders)),
    }


LATE_BUCKETS = [
    ("On time", 0),
    ("Within 7 days", 7),
    ("8-30 days", 30),
    ("31-60 days", 60),
    ("Over 60 days", None),
]


def _bucket(days, buckets):

    for label, high in buckets:
        if high is None or days <= high:
            return label
    return buckets[-1][0]


def _late_buckets(orders):


    counts = {label: 0 for label, _ in LATE_BUCKETS}
    for order in orders:
        if order["status"] == STATUS_PENDING:
            continue
        counts[_bucket(order["days_late"] or 0, LATE_BUCKETS)] += 1
    return [{"bucket": label, "orders": counts[label]} for label, _ in LATE_BUCKETS]


THIN_MONTH_ORDERS = 10


def _monthly_rate(orders):


    buckets = defaultdict(lambda: {"on_time": 0, "measured": 0})
    for order in orders:
        received = order.get("received_date")
        if received is None or order["status"] == STATUS_PENDING:
            continue
        key = f"{received.year:04d}-{received.month:02d}"
        buckets[key]["measured"] += 1
        if order["status"] == STATUS_COMPLETED:
            buckets[key]["on_time"] += 1

    return [{"month": month,
             "rate_pct": _ratio(v["on_time"], v["measured"]),
             "orders": v["measured"],
             "thin": v["measured"] < THIN_MONTH_ORDERS}
            for month, v in sorted(buckets.items())]


def branch_order(orders):


    totals = defaultdict(int)
    for order in orders:
        totals[order.get("branch") or "(not stated)"] += 1
    return [name for name, _ in sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))]


BRANCH_MIN_MEASURABLE_MONTHS = 6


def _branch_monthly(orders, min_months=BRANCH_MIN_MEASURABLE_MONTHS,
                    thin=THIN_MONTH_ORDERS):


    per = defaultdict(lambda: defaultdict(lambda: [0, 0, 0.0]))
    months = set()

    for order in orders:
        received = order.get("received_date")
        if received is None or order["status"] == STATUS_PENDING:
            continue
        month = f"{received.year:04d}-{received.month:02d}"
        months.add(month)
        branch = order.get("branch") or "(not stated)"
        value = order.get("value") or 0.0
        for bucket in (per[branch][month], per["__all__"][month]):
            bucket[1] += 1
            bucket[2] += value
            if order["status"] == STATUS_COMPLETED:
                bucket[0] += 1

    drawn = []
    for branch, by_month in per.items():
        if branch == "__all__":
            continue
        measurable = sum(1 for cell in by_month.values() if cell[1] >= thin)
        total = sum(cell[1] for cell in by_month.values())
        value = sum(cell[2] for cell in by_month.values())
        drawn.append((branch, total, measurable, value))


    drawn.sort(key=lambda t: (-t[1], t[0]))   

    series = [{"name": "All branches", "key": "br_all", "overall": True,
               "orders": sum(v[1] for v in per["__all__"].values()),
               "value": round(sum(v[2] for v in per["__all__"].values()), 2),
               "months": sum(1 for v in per["__all__"].values() if v[1] >= thin),
               "sparse": False}]
    series += [{"name": branch, "key": _series_key("br", branch),
                "overall": False, "orders": total, "value": round(value, 2),
                "months": measurable,
                
                
                "sparse": measurable < min_months}
               for branch, total, measurable, value in drawn]

    rows = []
    for month in sorted(months):
        row = {"month": month}
        for entry in series:
            source = "__all__" if entry["overall"] else entry["name"]
            on, n, value = per[source].get(month, (0, 0, 0.0))
            if not n:
                continue          
            row[entry["key"]] = _ratio(on, n)
            row[f"{entry['key']}_count"] = n
            
            
            row[f"{entry['key']}_value"] = round(value, 2)
            row[f"{entry['key']}_thin"] = n < thin
        rows.append(row)

    return {
        "series": series,
        "rows": rows,
        "min_months": min_months,
        "thin_orders": thin,
    }


def p02_on_time_value(orders, target_pct=ON_TIME_TARGET_PCT):


    on_time_value = delayed_value = pending_value = 0.0
    for order in orders:
        value = order["value"] or 0.0
        if order["status"] == STATUS_COMPLETED:
            on_time_value += value
        elif order["status"] == STATUS_DELAYED:
            delayed_value += value
        else:
            pending_value += value

    purchased_value = on_time_value + delayed_value
    on_time_pct = _ratio(on_time_value, purchased_value)

    measured = sum(1 for o in orders if o["status"] != STATUS_PENDING)

    return {
        "on_time_pct": on_time_pct,
        "delayed_pct": _ratio(delayed_value, purchased_value),
        "on_time_value": round(on_time_value, 2),
        "delayed_value": round(delayed_value, 2),
        "pending_value": round(pending_value, 2),
        "measured_value": round(purchased_value, 2),
        "measured": measured,
        "target_pct": target_pct,
        "target_kind": target_kind(False),
        "health": health(on_time_pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "basis": _basis(measured, len(orders)),
    }


def p04_cycle_time(orders,
                   target_days=INTERNAL_LEG_TARGET_DAYS,
                   target_pct=INTERNAL_LEG_TARGET_PCT):


    internal = [o["internal_days"] for o in orders if o["internal_days"] is not None]
    supplier = [o["supplier_days"] for o in orders if o["supplier_days"] is not None]
    cycle = [o["cycle_days"] for o in orders if o["cycle_days"] is not None]

    within = sum(1 for d in internal if d <= target_days)
    within_pct = _ratio(within, len(internal))

    return {
        "within_pct": within_pct,
        "within": within,
        "over": len(internal) - within,
        "measured": len(internal),
        "target_days": target_days,
        "target_pct": target_pct,
        "target_kind": target_kind(False),
        "health": health(within_pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        
        "internal": _leg_block(internal, len(orders), "internal"),
        "supplier": _leg_block(supplier, len(orders), "supplier"),
        "cycle": _leg_block(cycle, len(orders), "cycle"),
        "distribution": _internal_buckets(internal, target_days),
        "legs_axis": _legs_axis(_legs_by_month(orders), target_days),
        "by_branch": _branch_split(
            orders,
            bucket_of=lambda o: _bucket(o["internal_days"], _leg_bands(target_days)),
            buckets=_leg_bands(target_days),
            measurable=lambda o: o["internal_days"] is not None,
        ),
        "by_month": _legs_by_month(orders),
        "basis": _basis(len(internal), len(orders)),
    }


def _leg_block(days, population, name):


    if not days:
        return {"name": name, "mean_days": None, "median_days": None,
                "p90_days": None, "measured": 0,
                "basis": _basis(0, population)}
    ordered = sorted(days)
    mid = len(ordered) // 2
    median = (ordered[mid] if len(ordered) % 2
              else (ordered[mid - 1] + ordered[mid]) / 2)
    return {
        "name": name,
        "mean_days": round(sum(days) / len(days), 1),
        "median_days": round(median, 1),
        "p90_days": ordered[min(int(len(ordered) * 0.9), len(ordered) - 1)],
        "measured": len(days),
        "basis": _basis(len(days), population),
    }


def _leg_bands(target_days):


    return [
        (f"Within {target_days} days", target_days),
        (f"{target_days + 1}-7 days", 7),
        ("8-30 days", 30),
        ("Over 30 days", None),
    ]


def _internal_buckets(days, target_days):

    buckets = _leg_bands(target_days)
    counts = {label: 0 for label, _ in buckets}
    for d in days:
        counts[_bucket(d, buckets)] += 1
    return [{"bucket": label, "orders": counts[label]} for label, _ in buckets]


def _legs_axis(rows, target_days):


    def legs(row):
        return [v for v in (row["internal_mean"], row["supplier_mean"])
                if v is not None]

    solid = [v for row in rows if not row["thin"] for v in legs(row)]
    every = [v for row in rows for v in legs(row)]
    if not every:
        return {"max": None, "clipped": 0, "clipped_max": None}


    basis = max(solid) if solid else max(every)
    ceiling = max(basis * 1.15, target_days * 1.5)
    step = 5 if ceiling <= 50 else 10
    ceiling = int(step * (int(ceiling / step) + 1))

    clipped = [v for v in every if v > ceiling]
    return {
        "max": ceiling,
        "clipped": sum(1 for row in rows if any(v > ceiling for v in legs(row))),
        "clipped_max": max(clipped) if clipped else None,
    }


def _legs_by_month(orders, thin=THIN_MONTH_ORDERS):


    buckets = defaultdict(lambda: {"internal": [], "supplier": []})
    for order in orders:
        date_ = order.get("po_date") or order.get("demand_date")
        if date_ is None:
            continue
        
        if order["internal_days"] is None or order["supplier_days"] is None:
            continue
        key = f"{date_.year:04d}-{date_.month:02d}"
        buckets[key]["internal"].append(order["internal_days"])
        buckets[key]["supplier"].append(order["supplier_days"])

    def mean(values):
        return round(sum(values) / len(values), 1) if values else None

    rows = []
    for month, v in sorted(buckets.items()):
        measured = len(v["internal"])
        if not measured:
            continue
        rows.append({
            "month": month,
            
            "internal_mean": mean(v["internal"]),
            "supplier_mean": mean(v["supplier"]),
            "cycle_mean": round((mean(v["internal"]) or 0)
                                + (mean(v["supplier"]) or 0), 1),
            "orders": measured,


            "thin": measured < thin,
        })
    return rows


MIN_LINES_PER_ITEM_YEAR = 5


PRICE_EXCESS_TARGET_PCT = 1.0


SPREAD_LIMIT = 2.0


SPREAD_TARGET_PCT = 100.0


def _item_years(lines):

    groups = defaultdict(list)
    for line in lines:
        if (line.get("unit_price") is None or not line.get("base")
                or not line.get("item_code") or line.get("year") is None):
            continue
        groups[(line["item_code"], line["year"])].append(line)
    return {k: v for k, v in groups.items() if len(v) >= MIN_LINES_PER_ITEM_YEAR}


def _median(values):
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2


def p05_price_variance(lines, target_pct=PRICE_EXCESS_TARGET_PCT):


    groups = _item_years(lines)

    scope_spend = 0
    excess = 0.0
    by_category = defaultdict(float)
    by_item = defaultdict(float)

    for (code, _year), rows in groups.items():
        median = _median([r["unit_price"] for r in rows])
        for r in rows:
            scope_spend += r["amount"] or 0.0
            gap = (r["unit_price"] - median) * r["base"]
            if gap > 0:
                excess += gap
                by_category[r["category"] or "(not stated)"] += gap
                by_item[(code, r["item_name"])] += gap

    pct = _ratio(excess, scope_spend, places=2) if scope_spend else None

    cats = sorted(by_category.items(), key=lambda kv: -kv[1])
    items = sorted(by_item.items(), key=lambda kv: -kv[1])

    return {
        "excess": round(excess, 2),
        "excess_pct": pct,


        "scope_spend": round(scope_spend, 2),
        "item_years": len(groups),
        "min_lines": MIN_LINES_PER_ITEM_YEAR,
        "target_pct": target_pct,
        "target_kind": target_kind(True),
        "health": health(pct, target_pct, ceiling=True,
                         render=lambda v: f"{v:,.2f}%"),
        "by_category": [{"label": name, "excess": round(value, 2),
                         "share": _ratio(value, excess)}
                        for name, value in cats[:8]],
        "top_items": [{"code": code, "label": name or code,
                       "excess": round(value, 2)}
                      for (code, name), value in items[:8]],
        
        
        "top_category": cats[0][0] if cats else None,
        "top_share": _ratio(cats[0][1], excess) if cats else None,


        "basis": _basis(len(groups), len(groups), "item-years"),
    }


def p06_supplier_spread(lines, limit=SPREAD_LIMIT, target_pct=SPREAD_TARGET_PCT):


    groups = _item_years(lines)

    within = over = 0
    spreads = []
    worst = []
    single = 0

    for (code, year), rows in groups.items():
        by_supplier = defaultdict(list)
        for r in rows:
            if r["supplier"]:
                by_supplier[r["supplier"]].append(r["unit_price"])
        if len(by_supplier) < 2:
            single += 1
            continue


        medians = {sup: _median(prices) for sup, prices in by_supplier.items()}
        cheapest = min(medians.items(), key=lambda kv: kv[1])
        dearest = max(medians.items(), key=lambda kv: kv[1])
        if not cheapest[1]:
            continue

        spread = dearest[1] / cheapest[1]
        spreads.append(spread)
        if spread > limit:
            over += 1
            worst.append({
                "code": code, "label": rows[0]["item_name"] or code,
                "year": str(year), "spread": round(spread, 2),
                "suppliers": len(medians),
                "spend": round(sum(r["amount"] or 0.0 for r in rows), 2),


                "dearest": dearest[0],
                "dearest_price": round(dearest[1], 2),
                "cheapest": cheapest[0],
                "cheapest_price": round(cheapest[1], 2),
            })
        else:
            within += 1

    measured = within + over
    within_pct = _ratio(within, measured)

    buckets = [("Within 1.5x", 1.5), (f"1.5-{limit:g}x", limit),
               (f"{limit:g}-5x", 5.0), ("Over 5x", None)]
    counts = {label: 0 for label, _ in buckets}
    for spread in spreads:
        counts[_bucket(spread, buckets)] += 1

    return {
        "within_pct": within_pct,
        "within": within,
        "over": over,
        "measured": measured,
        "single_supplier": single,
        "limit": limit,
        "target_pct": target_pct,
        "target_kind": target_kind(False),
        "health": health(within_pct, target_pct, ceiling=False,
                         render=lambda v: f"{v:,.1f}%"),
        "distribution": [{"bucket": label, "item_years": counts[label]}
                         for label, _ in buckets],
        "worst": sorted(worst, key=lambda w: -w["spread"])[:8],
        "basis": _basis(measured, len(groups), "item-years"),
    }


TOP_SUPPLIER_TARGET_PCT = 20.0


CONCENTRATION_RANKS = (1, 5, 10, 20)


SINGLE_SOURCE_TARGET_PCT = 15.0


TOP_ROWS = 10


def _share_of_orders(ranked, order_sets, total_orders, n):


    if not total_orders:
        return None
    seen = set()
    for name, _ in ranked[:n]:
        seen |= order_sets[name]
    return _ratio(len(seen), total_orders)


def p08_supplier_concentration(lines, target_pct=TOP_SUPPLIER_TARGET_PCT):


    spend = defaultdict(float)
    order_sets = defaultdict(set)
    every_order = set()
    unattributed = 0.0

    for line in lines:
        name = line.get("supplier")
        if not name:
            unattributed += line.get("amount") or 0.0
            continue
        spend[name] += line.get("amount") or 0.0
        order_sets[name].add(line["order_key"])
        every_order.add(line["order_key"])

    total_spend = sum(spend.values())
    total_orders = len(every_order)
    by_value = sorted(spend.items(), key=lambda kv: -kv[1])
    by_orders = sorted(((n, len(s)) for n, s in order_sets.items()),
                       key=lambda kv: -kv[1])

    def row(name, value, orders):
        return {
            "supplier": name,
            "spend": round(value, 2),
            "spend_pct": _ratio(value, total_spend),
            "orders": orders,


            "orders_pct": _ratio(orders, total_orders),
        }

    top_value = [row(n, v, len(order_sets[n])) for n, v in by_value[:TOP_ROWS]]
    top_orders = [row(n, spend[n], c) for n, c in by_orders[:TOP_ROWS]]

    concentration = [
        {"rank": n,
         "spend_pct": _ratio(sum(v for _, v in by_value[:n]), total_spend),
         "orders_pct": _share_of_orders(by_orders, order_sets, total_orders, n)}
        for n in CONCENTRATION_RANKS
    ]
    top_pct = concentration[0]["spend_pct"] if concentration else None

    return {
        "top_pct": top_pct,
        "top_name": by_value[0][0] if by_value else None,
        "top_spend": round(by_value[0][1], 2) if by_value else 0.0,
        
        
        "top_orders_pct": _ratio(len(order_sets[by_value[0][0]]), total_orders)
                          if by_value else None,


        "top_orders": len(order_sets[by_value[0][0]]) if by_value else 0,
        "top_by_orders": by_orders[0][0] if by_orders else None,
        "top_by_orders_count": by_orders[0][1] if by_orders else 0,
        "suppliers": len(spend),
        "total_spend": round(total_spend, 2),
        "total_orders": total_orders,
        
        
        "unattributed_spend": round(unattributed, 2),


        "shared_orders": sum(1 for key in every_order
                             if sum(1 for s in order_sets.values() if key in s) > 1),
        "concentration": concentration,
        "top_by_value_rows": top_value,
        "top_by_orders_rows": top_orders,
        "target_pct": target_pct,
        "target_kind": target_kind(True),
        "health": health(top_pct, target_pct, ceiling=True,
                         render=lambda v: f"{v:,.1f}%"),
        "basis": _basis(len(spend), len(spend), "suppliers"),
    }


def p09_single_source(lines, target_pct=SINGLE_SOURCE_TARGET_PCT):


    suppliers_of = defaultdict(set)
    spend_of = defaultdict(float)
    orders_of = defaultdict(set)
    names = {}

    for line in lines:
        code = line.get("item_code")
        if not code:
            continue
        spend_of[code] += line.get("amount") or 0.0
        if line.get("item_name") and code not in names:
            names[code] = line["item_name"]
        if line.get("supplier"):
            suppliers_of[code].add(line["supplier"])
            orders_of[code].add(line["order_key"])

    single = {c for c, s in suppliers_of.items() if len(s) == 1}
    multi = {c for c, s in suppliers_of.items() if len(s) > 1}
    unattributed = {c for c in spend_of if not suppliers_of.get(c)}

    single_spend = sum(spend_of[c] for c in single)
    multi_spend = sum(spend_of[c] for c in multi)
    attributable = single_spend + multi_spend
    exposure = _ratio(single_spend, attributable)


    sole = defaultdict(lambda: {"items": set(), "orders": set(), "spend": 0.0})
    for line in lines:
        code = line.get("item_code")
        if code in single and line.get("supplier"):
            cell = sole[line["supplier"]]
            cell["items"].add(code)
            cell["orders"].add(line["order_key"])
            cell["spend"] += line.get("amount") or 0.0

    sole_rows = sorted(
        ({"supplier": name,
          "items": len(cell["items"]),
          "orders": len(cell["orders"]),
          "spend": round(cell["spend"], 2),
          "spend_pct": _ratio(cell["spend"], single_spend),
          
          
          "item_names": [names.get(c, c) for c in
                         sorted(cell["items"], key=lambda c: -spend_of[c])[:4]]}
         for name, cell in sole.items()),
        key=lambda r: -r["spend"])

    only_supplier = {c: next(iter(suppliers_of[c])) for c in single}
    item_rows = sorted(
        ({"code": c,
          "item": names.get(c, c),
          "supplier": only_supplier[c],
          "spend": round(spend_of[c], 2),
          "spend_pct": _ratio(spend_of[c], single_spend),
          "orders": len(orders_of[c])}
         for c in single),
        key=lambda r: -r["spend"])

    return {
        "exposure_pct": exposure,
        "single_spend": round(single_spend, 2),
        "multi_spend": round(multi_spend, 2),
        "single_items": len(single),
        "multi_items": len(multi),
        "unattributed_items": len(unattributed),
        "unattributed_spend": round(sum(spend_of[c] for c in unattributed), 2),
        "sole_suppliers": len(sole),
        "depth": [
            {"label": "Single supplier", "items": len(single),
             "spend": round(single_spend, 2), "pct": exposure},
            {"label": "Two or more suppliers", "items": len(multi),
             "spend": round(multi_spend, 2),
             "pct": _ratio(multi_spend, attributable)},
        ],
        "top_suppliers": sole_rows[:TOP_ROWS],
        "top_items": item_rows[:TOP_ROWS],
        "target_pct": target_pct,
        "target_kind": target_kind(True),
        "health": health(exposure, target_pct, ceiling=True,
                         render=lambda v: f"{v:,.1f}%"),
        "basis": _basis(len(single) + len(multi), len(spend_of), "item codes"),
    }


ADVANCE_TARGET_PCT = 20.0

ADVANCE_MODE = "On Advance"


LATE_RED_PCT = 50.0
LATE_AMBER_PCT = 20.0


def _late_health(late_pct):


    if late_pct is None:
        return None
    if late_pct >= LATE_RED_PCT:
        status, verdict = "bad", "well above"
    elif late_pct >= LATE_AMBER_PCT:
        status, verdict = "normal", "above"
    else:
        status, verdict = "good", "below"
    return {
        "status": status,


        "detail": (f"{late_pct:,.1f}% of this officer's purchased orders ran "
                   f"late — {verdict} the {LATE_AMBER_PCT:,.0f}% mark "
                   f"(under {LATE_AMBER_PCT:,.0f}% good, "
                   f"{LATE_AMBER_PCT:,.0f}–{LATE_RED_PCT:,.0f}% watch, "
                   f"{LATE_RED_PCT:,.0f}% and over at risk)."),
    }


def p11_buyer_load(orders):


    per = defaultdict(lambda: {"orders": 0, "spend": 0.0,
                               "suppliers": set(), "late": 0, "judged": 0})
    for order in orders:
        cell = per[order.get("sourcing_officer")]
        cell["orders"] += 1
        cell["spend"] += order.get("value") or 0.0
        cell["suppliers"].update(order.get("suppliers") or ())
        if order["status"] != STATUS_PENDING:
            cell["judged"] += 1
            if order["status"] == STATUS_DELAYED:
                cell["late"] += 1

    total_spend = sum(c["spend"] for c in per.values())
    rows = sorted(
        ({"officer": name or "Not recorded",
          "stated": bool(name),
          "orders": c["orders"],
          "spend": round(c["spend"], 2),
          "spend_pct": _ratio(c["spend"], total_spend),
          "suppliers": len(c["suppliers"]),


          "late_pct": _ratio(c["late"], c["judged"]),
          "late_health": _late_health(_ratio(c["late"], c["judged"])),
          "judged": c["judged"]}
         for name, c in per.items()),
        key=lambda r: -r["spend"])

    top = rows[0] if rows else None
    return {
        "top_name": top["officer"] if top else None,
        "top_pct": top["spend_pct"] if top else None,
        "top_orders": top["orders"] if top else 0,
        "officers": len(per),
        "total_spend": round(total_spend, 2),
        "rows": rows,


        "target_pct": None,
        "target_kind": None,
        "health": None,
        "basis": _basis(len(orders), len(orders)),
    }


def p12_payment_mode(lines, target_pct=ADVANCE_TARGET_PCT):


    per = defaultdict(lambda: {"orders": set(), "spend": 0.0,
                               "late": 0, "judged": 0})
    every_order = set()
    shared = defaultdict(set)
    for line in lines:
        cell = per[line.get("mop")]
        key = line["order_key"]
        cell["orders"].add(key)
        every_order.add(key)
        shared[key].add(line.get("mop"))
        cell["spend"] += line.get("amount") or 0.0


    seen = defaultdict(set)
    for line in lines:
        mode, key = line.get("mop"), line["order_key"]
        if key in seen[mode]:
            continue
        seen[mode].add(key)
        if line["status"] != STATUS_PENDING:
            per[mode]["judged"] += 1
            if line["status"] == STATUS_DELAYED:
                per[mode]["late"] += 1

    total_spend = sum(c["spend"] for c in per.values())
    rows = sorted(
        ({"mode": name or "Not recorded",
          "stated": bool(name),
          "orders": len(c["orders"]),
          "spend": round(c["spend"], 2),
          "spend_pct": _ratio(c["spend"], total_spend),
          "order_pct": _ratio(len(c["orders"]), len(every_order)),
          "late_pct": _ratio(c["late"], c["judged"]),
          "judged": c["judged"]}
         for name, c in per.items()),
        key=lambda r: -r["spend"])

    advance = next((r for r in rows if r["mode"] == ADVANCE_MODE), None)
    advance_pct = advance["spend_pct"] if advance else None

    return {
        "advance_pct": advance_pct,
        "advance_spend": advance["spend"] if advance else 0.0,
        "advance_orders": advance["orders"] if advance else 0,
        "advance_order_pct": advance["order_pct"] if advance else None,
        "advance_late_pct": advance["late_pct"] if advance else None,
        "total_spend": round(total_spend, 2),
        "modes": len(per),
        "rows": rows,


        "other_rows": [r for r in rows if r["mode"] != ADVANCE_MODE],
        "other_pct": _ratio(total_spend - (advance["spend"] if advance else 0.0),
                            total_spend),
        "target_pct": target_pct,
        "target_kind": target_kind(True),
        "health": health(advance_pct, target_pct, ceiling=True,
                         render=lambda v: f"{v:,.1f}%"),
        
        
        "shared_orders": sum(1 for m in shared.values() if len(m) > 1),
        "basis": _basis(len(every_order), len(every_order)),
    }
