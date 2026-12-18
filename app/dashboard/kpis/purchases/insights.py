from app.dashboard.kpis import format as f


BRANCH_SPREAD_PP = 10.0


BUYER_LATE_SPREAD_PP = 10.0


BAND_VALUE_SHARE_PCT = 25.0


RECENT_MONTHS = 3
BASELINE_MONTHS = 6
TREND_MOVE_PP = 5.0


LEG_DOMINANT_PCT = 60.0


def _weighted(rows, value_key, weight_key="orders"):


    pairs = [(r[value_key], r[weight_key]) for r in rows
             if r.get(value_key) is not None and r.get(weight_key)]
    if not pairs:
        return None, 0
    weight = sum(w for _, w in pairs)
    return sum(v * w for v, w in pairs) / weight, weight


def _bands_of(split):

    return [(b["name"], b["key"]) for b in split["bands"]]


def branch_bands(p01, p04):
    out = []

    rows = p01["by_branch"]["rows"]
    bands = _bands_of(p01["by_branch"])
    if len(rows) > 1 and bands:
        good_key = bands[0][1]        
        ranked = sorted((r for r in rows if r.get(good_key) is not None),
                        key=lambda r: -r[good_key])
        if len(ranked) > 1:
            best, worst = ranked[0], ranked[-1]
            gap = best[good_key] - worst[good_key]
            if gap >= BRANCH_SPREAD_PP:
                out.append(
                    f"{best['branch']} is on time on {f.pct(best[good_key])} of its "
                    f"{f.count(best['measured'])} purchase orders and {worst['branch']} on "
                    f"{f.pct(worst[good_key])} of {f.count(worst['measured'])} — a "
                    f"{gap:.1f} point spread across {f.count(len(rows))} branches.")


    worst_band = bands[-1] if bands else None
    if worst_band:
        name, key = worst_band
        flagged = []
        for r in rows:
            value, total = r.get(f"{key}_value"), r.get("value")
            if not value or not total:
                continue
            share = value / total * 100
            if share >= BAND_VALUE_SHARE_PCT:
                flagged.append((share, r, value))
        for share, r, value in sorted(flagged, reverse=True, key=lambda t: t[0])[:1]:
            out.append(
                f"{f.money(value)} of {r['branch']}'s {f.money(r['value'])} sits in "
                f"purchase orders {name.lower()} — {share:.1f}% of that branch's spend on "
                f"{f.pct(r.get(key))} of its purchase orders.")

    legs = p04["by_branch"]["rows"]
    leg_bands = _bands_of(p04["by_branch"])
    if len(legs) > 1 and leg_bands:
        key = leg_bands[0][1]
        ranked = sorted((r for r in legs if r.get(key) is not None),
                        key=lambda r: -r[key])
        if len(ranked) > 1 and ranked[0][key] - ranked[-1][key] >= BRANCH_SPREAD_PP:
            out.append(
                f"On raising the order, {ranked[0]['branch']} clears "
                f"{p04['target_days']} days on {f.pct(ranked[0][key])} of its purchase orders "
                f"and {ranked[-1]['branch']} on {f.pct(ranked[-1][key])} — the leg the "
                "business controls, so the gap is its own.")

    return out


def branch_trend(p01):
    out = []
    split = p01["by_branch_month"]
    rows = split["rows"]
    overall = next((s for s in split["series"] if s["overall"]), None)
    if not overall or len(rows) < RECENT_MONTHS + BASELINE_MONTHS:
        return out

    key = overall["key"]
    recent = rows[-RECENT_MONTHS:]
    baseline = rows[-(RECENT_MONTHS + BASELINE_MONTHS):-RECENT_MONTHS]

    def rate(window):
        pairs = [(r[key], r[f"{key}_count"]) for r in window
                 if r.get(key) is not None and r.get(f"{key}_count")]
        if not pairs:
            return None
        weight = sum(w for _, w in pairs)
        return sum(v * w for v, w in pairs) / weight

    now, before = rate(recent), rate(baseline)
    if now is not None and before is not None and abs(now - before) >= TREND_MOVE_PP:
        direction = "risen" if now > before else "fallen"
        out.append(
            f"On-time delivery has {direction} from {f.pct(round(before, 1))} over "
            f"{baseline[0]['month']} to {baseline[-1]['month']} to "
            f"{f.pct(round(now, 1))} over the last {RECENT_MONTHS} months.")


    movers = []
    for s in split["series"]:
        if s["overall"]:
            continue
        k = s["key"]
        now_b, before_b = None, None
        for window, slot in ((recent, "now"), (baseline, "before")):
            pairs = [(r[k], r[f"{k}_count"]) for r in window
                     if r.get(k) is not None and r.get(f"{k}_count")]
            if pairs:
                weight = sum(w for _, w in pairs)
                value = sum(v * w for v, w in pairs) / weight
                if slot == "now":
                    now_b = value
                else:
                    before_b = value
        if now_b is not None and before_b is not None:
            movers.append((now_b - before_b, s["name"], before_b, now_b))
    if movers:
        move, name, was, is_ = min(movers, key=lambda t: t[0])
        if move <= -TREND_MOVE_PP:
            out.append(
                f"{name} moved furthest — {f.pct(round(was, 1))} to "
                f"{f.pct(round(is_, 1))} over the same window.")

    sparse = [s["name"] for s in split["series"] if s["sparse"]]
    if sparse:
        out.append(
            f"{', '.join(sparse)} {'carries' if len(sparse) == 1 else 'carry'} too few "
            f"measurable months to read as a trend — {f.count(split['min_months'])} "
            f"months of {split['thin_orders']}+ purchase orders is the bar — so "
            f"{'its' if len(sparse) == 1 else 'their'} panel is noise, not a shape.")

    return out


def cycle_legs(p04):
    out = []
    rows = p04["by_month"]
    if not rows:
        return out

    internal, weight = _weighted(rows, "internal_mean")
    supplier, _ = _weighted(rows, "supplier_mean")
    if internal is not None and supplier is not None and (internal + supplier):
        cycle = internal + supplier
        share = internal / cycle * 100
        if share >= LEG_DOMINANT_PCT:
            out.append(
                f"Of a {cycle:.1f} day cycle, {internal:.1f} days is internal — "
                f"{share:.0f}% of the time is spent turning a demand into a purchase "
                f"order, against {supplier:.1f} days waiting on the supplier, over "
                f"{f.count(weight)} purchase orders carrying both legs.")
        elif 100 - share >= LEG_DOMINANT_PCT:
            out.append(
                f"Of a {cycle:.1f} day cycle, {supplier:.1f} days is spent waiting on "
                f"the supplier — {100 - share:.0f}% — against {internal:.1f} days "
                f"raising the order, over {f.count(weight)} purchase orders carrying both legs.")

    solid = [r for r in rows if not r["thin"]]
    if len(solid) >= RECENT_MONTHS + BASELINE_MONTHS:
        now, _ = _weighted(solid[-RECENT_MONTHS:], "internal_mean")
        before, _ = _weighted(
            solid[-(RECENT_MONTHS + BASELINE_MONTHS):-RECENT_MONTHS], "internal_mean")
        if now is not None and before is not None and before:
            move = now - before
            if abs(move) >= 1:
                out.append(
                    f"The internal leg has moved from {before:.1f} to {now:.1f} days "
                    f"over the last {RECENT_MONTHS} months against the "
                    f"{BASELINE_MONTHS} before them.")

    axis = p04.get("legs_axis") or {}
    if axis.get("clipped"):
        out.append(
            f"{f.count(axis['clipped'])} months run past the {axis['max']} day axis — "
            f"the longest {axis['clipped_max']:.0f} days — and are drawn clipped. They "
            "are the thin months, where a handful of purchase orders set the figure.")

    return out


EXCESS_CONCENTRATION_PCT = 40.0


IMPLAUSIBLE_SPREAD = 5.0


def price_variance(p05):
    out = []

    if p05["excess"] and p05["scope_spend"]:
        out.append(
            f"{f.money(p05['excess'])} was paid above the middle price for the same "
            f"item — {p05['excess_pct']}% of {f.money(p05['scope_spend'])}, over "
            f"over {f.count(p05['item_years'])} item-years bought "
            f"{p05['min_lines']}+ times in a year.")


    if p05.get("top_share") and p05["top_share"] >= EXCESS_CONCENTRATION_PCT:
        out.append(
            f"{f.pct(p05['top_share'])} of it sits in {p05['top_category']}. Where that "
            "is a traded commodity the price moves on its own, so part of this is the "
            "market rather than overpayment — excluding commodity categories is a rule "
            "nobody has set yet, so nothing is excluded here.")

    return out


def supplier_spread(p06):
    out = []

    if p06["measured"]:
        out.append(
            f"{f.pct(p06['within_pct'])} of item-years bought from more than one "
            f"supplier stay within {p06['limit']:g}x — comparing each supplier's own "
            f"median price, over {f.count(p06['measured'])} comparable item-years. "
            f"{f.count(p06['single_supplier'])} more had a single supplier and nothing "
            "to compare against at all.")

    extreme = next((r["item_years"] for r in p06.get("distribution") or []
                    if r["bucket"].startswith("Over")), 0)
    if extreme and p06.get("worst"):
        worst = p06["worst"][0]
        out.append(
            f"{f.count(extreme)} item-years exceed {IMPLAUSIBLE_SPREAD:g}x, the widest "
            f"{worst['spread']:,.0f}x on {worst['label']} — {worst['dearest']} at "
            f"{f.money(worst['dearest_price'])} against {worst['cheapest']} at "
            f"{f.money(worst['cheapest_price'])}. A gap that large is usually one item "
            "code covering more than one product, or a mis-keyed price — checked "
            "against units and specifications, and neither explains it, so it is a "
            "question for the data before it is one for the supplier.")

    return out


def purchases(block):

    p01, p04 = block["p01_on_time"], block["p04_cycle_time"]
    return {
        "branch_bands": branch_bands(p01, p04),
        "branch_trend": branch_trend(p01),
        "cycle_legs": cycle_legs(p04),
    }


RANK_GAP = 3


ITEM_CONCENTRATION_PCT = 25.0


def supplier_concentration(p08):
    out = []
    if not p08["suppliers"]:
        return out

    ladder = {r["rank"]: r for r in p08["concentration"]}
    five, ten = ladder.get(5), ladder.get(10)
    out.append(
        f"{p08['top_name']} alone is {f.pct(p08['top_pct'])} of attributed spend — "
        f"{f.money(p08['top_spend'])} of {f.money(p08['total_spend'])} across "
        f"{f.count(p08['suppliers'])} suppliers"
        + (f", and the five largest are {f.pct(five['spend_pct'])}" if five else "")
        + (f" and the ten largest {f.pct(ten['spend_pct'])}." if ten else "."))


    busiest = p08.get("top_by_orders")
    if busiest and busiest != p08["top_name"]:
        value_rows = {r["supplier"]: r for r in p08["top_by_value_rows"]}
        out.append(
            f"By ORDERS the biggest supplier is somebody else: {busiest}, on "
            f"{f.count(p08['top_by_orders_count'])} purchase orders against the "
            f"{f.count(p08['top_orders'])} that {p08['top_name']} appears on"
            + ("" if busiest in value_rows
               else f" — and {busiest} does not appear in the top ten by value at all")
            + ". Money and workload sit with different suppliers, which is why "
              "both charts are here.")

    if p08["shared_orders"]:
        out.append(
            f"{f.count(p08['shared_orders'])} purchase orders name more than one "
            "supplier, so a supplier's order count is the orders it APPEARS on and "
            "the per-supplier counts do not add up to the order total. The top-N "
            "shares above count each order once.")

    return out


def single_source(p09):
    out = []
    if not p09["single_items"] and not p09["multi_items"]:
        return out

    out.append(
        f"{f.pct(p09['exposure_pct'])} of attributable spend — "
        f"{f.money(p09['single_spend'])} — sits on item codes that have only ever "
        f"been bought from one supplier. {f.count(p09['single_items'])} of "
        f"{f.count(p09['single_items'] + p09['multi_items'])} item codes have never "
        f"had a second source, across {f.count(p09['sole_suppliers'])} suppliers.")

    items = p09.get("top_items") or []
    if items and (items[0]["spend_pct"] or 0) >= ITEM_CONCENTRATION_PCT:
        top = items[0]
        out.append(
            f"One item carries most of it: {top['item']} from {top['supplier']}, "
            f"{f.money(top['spend'])} — {f.pct(top['spend_pct'])} of the whole "
            "exposure. Read this KPI as that purchase first and as a supplier-base "
            "risk second.")


    sole = p09.get("top_suppliers") or []
    if len(sole) > 1:
        widest = max(sole, key=lambda r: r["items"])
        if widest["supplier"] != sole[0]["supplier"]:
            out.append(
                f"{widest['supplier']} is the sole source of the most ITEMS — "
                f"{f.count(widest['items'])} codes over {f.count(widest['orders'])} "
                f"purchase orders, worth {f.money(widest['spend'])} — while "
                f"{sole[0]['supplier']} holds the most MONEY on "
                f"{f.count(sole[0]['items'])}. Breadth and exposure are different "
                "risks and need different answers.")

    return out


BUYER_CONCENTRATION_PCT = 25.0


MODE_LATE_GAP_PP = 10.0


def buyer_load(p11):
    out = []
    rows = p11.get("rows") or []
    if not rows:
        return out

    if (p11["top_pct"] or 0) >= BUYER_CONCENTRATION_PCT:
        top = rows[0]
        busiest = max(rows, key=lambda r: r["orders"])
        out.append(
            f"{top['officer']} controls {f.pct(top['spend_pct'])} of the book — "
            f"{f.money(top['spend'])} over {f.count(top['orders'])} purchase orders — while "
            f"{busiest['officer']} raises the most purchase orders, {f.count(busiest['orders'])}, "
            f"for {f.money(busiest['spend'])}. Load and authority are not the same "
            f"thing, and {f.count(p11['officers'])} officers share this book.")

    judged = [r for r in rows if r["late_pct"] is not None and r["judged"] >= 50]
    if len(judged) > 1:
        worst = max(judged, key=lambda r: r["late_pct"])
        best = min(judged, key=lambda r: r["late_pct"])
        if worst["late_pct"] - best["late_pct"] >= BUYER_LATE_SPREAD_PP:
            out.append(
                f"Late rates run from {f.pct(best['late_pct'])} ({best['officer']}) to "
                f"{f.pct(worst['late_pct'])} ({worst['officer']}) over officers with at "
                "least 50 purchase orders — the same orders, the same suppliers, and "
                "a gap of "
                f"{worst['late_pct'] - best['late_pct']:,.1f} points. This table "
                "carries no target: the deck sets none, and there is no level at "
                "which a buyer's share of the book is right or wrong.")

    return out


def payment_mode(p12):
    out = []
    rows = p12.get("rows") or []
    if not rows:
        return out

    if p12["advance_pct"] is not None:
        out.append(
            f"{f.pct(p12['advance_pct'])} of spend — {f.money(p12['advance_spend'])} — "
            f"is paid before the goods arrive, on only {f.pct(p12['advance_order_pct'])} "
            "of the purchase orders. It is an EXPOSURE, not a failure: advance terms are normal "
            "and often unavoidable. What the figure says is how much of the book is "
            "committed under them.")

    judged = [r for r in rows if r["late_pct"] is not None and r["judged"] >= 100]
    advance = next((r for r in judged if r["mode"] == "On Advance"), None)
    others = [r for r in judged if r["mode"] != "On Advance"]
    if advance and others:
        best = min(others, key=lambda r: r["late_pct"])
        if advance["late_pct"] - best["late_pct"] >= MODE_LATE_GAP_PP:
            out.append(
                f"Advance-paid purchase orders run late {f.pct(advance['late_pct'])} of the time "
                f"against {best['mode'].lower()}'s {f.pct(best['late_pct'])}. Almost "
                "certainly because advance terms are what imports are bought on, which "
                "carry their own lead times — nothing here says the payment mode caused "
                "the delay. It is a question worth asking, not an answer.")

    return out


def cost_block(block):

    return {
        "price_variance": price_variance(block["p05_price_variance"]),
        "supplier_spread": supplier_spread(block["p06_supplier_spread"]),
    }


def supplier_block(block):

    return {
        "concentration": supplier_concentration(block["p08_concentration"]),
        "single_source": single_source(block["p09_single_source"]),
    }


def process_block(block):

    return {
        "buyer_load": buyer_load(block["p11_buyer_load"]),
        "payment_mode": payment_mode(block["p12_payment_mode"]),
    }
