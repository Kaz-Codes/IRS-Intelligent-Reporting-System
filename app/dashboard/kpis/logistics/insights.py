from app.dashboard.kpis import format as f


CONCENTRATION_FLAG = 60.0


def transport(block):
    out = []

    cost = block["t01_cost_per_kg"]
    flows = {k: v for k, v in cost["by_movement"].items() if v}
    if len(flows) > 1:
        dearest = max(flows.items(), key=lambda kv: kv[1]["per_kg"])
        cheapest = min(flows.items(), key=lambda kv: kv[1]["per_kg"])
        if cheapest[1]["per_kg"]:
            times = dearest[1]["per_kg"] / cheapest[1]["per_kg"]
            out.append(
                f"{dearest[0]} freight costs PKR {dearest[1]['per_kg']:,.2f} per kg, "
                f"{times:.1f}x {cheapest[0]} at PKR {cheapest[1]['per_kg']:,.2f}.")

    savings = block["t02_savings"]["overall"]
    if savings:
        out.append(
            f"{f.money(savings['saved'])} saved against quotes on "
            f"{f.count(savings['trips'])} trips ({f.pct(savings['saved_pct'])}); "
            f"{f.count(savings['over_quote'])} came in over quote.")

    conc = block["t04_concentration"]["by_movement"]
    worst = [(k, v) for k, v in conc.items()
             if v and v["top_share"] and v["top_share"] >= CONCENTRATION_FLAG]
    for flow, v in sorted(worst, key=lambda kv: -kv[1]["top_share"])[:2]:
        out.append(
            f"{f.pct(v['top_share'])} of {flow} freight goes to {v['top_name']} — "
            f"one of {f.count(v['transporters'])} carriers on that flow.")

    place = block["t07_placement"]
    if place["measured"]:
        out.append(
            f"{f.pct(place['within_pct'])} of trucks were placed within "
            f"{place['target_days']} day of the dispatch note, over "
            f"{f.count(place['measured'])} trips that record both dates.")
    if place["negative"]:
        out.append(
            f"{f.count(place['negative'])} trips show execution BEFORE their own "
            "dispatch note — a date-entry fault, not a fast placement, so they "
            "are excluded rather than counted as on time.")

    cut = block["t08_cutoff"]
    if cut["measured"]:
        sentence = (f"{f.pct(cut['on_time_pct'])} of export containers were gated in by "
                    f"the cut-off, over {f.count(cut['measured'])} batches.")
        if cut["same_day"]:
            sentence += (f" {f.count(cut['same_day'])} arrived ON the cut-off date, "
                         "leaving no buffer.")
        out.append(sentence)

    extra = block["t03_extra_charges"]
    if extra["pct"] is None and extra["haulage"]:
        out.append(
            f"No detention, port-return or dumping charge is recorded against "
            f"{f.money(extra['haulage'])} of haulage, so the extra-charge rate "
            "cannot be measured — it is not zero.")

    return out


VARIANCE_MIN_BATCHES = 20


DWELL_DROP_PP = 15.0


DWELL_RECENT_MONTHS = 6
DWELL_BASELINE_MONTHS = 12


def packing(block):
    out = []


    dwell = block["p08_pack_to_gate"]
    months = [m for m in dwell["by_month"] if m["within_pct"] is not None]
    if len(months) >= DWELL_RECENT_MONTHS + DWELL_BASELINE_MONTHS:
        recent = months[-DWELL_RECENT_MONTHS:]
        baseline = months[-(DWELL_RECENT_MONTHS + DWELL_BASELINE_MONTHS):
                          -DWELL_RECENT_MONTHS]

        def weighted(window):
            lines = sum(m["measured"] for m in window)
            return (sum(m["within_pct"] * m["measured"] for m in window) / lines
                    if lines else None)

        was, now = weighted(baseline), weighted(recent)
        if was is not None and now is not None and was - now >= DWELL_DROP_PP:
            missed = sum(1 for m in recent if m["within_pct"] < dwell["target_pct"])
            out.append(
                f"Pack-to-gate-out has fallen from {f.pct(was)} over "
                f"{baseline[0]['month']}–{baseline[-1]['month']} to {f.pct(now)} "
                f"over {recent[0]['month']}–{recent[-1]['month']}, missing the "
                f"{f.pct(dwell['target_pct'])} target in {f.count(missed)} of "
                f"those {f.count(len(recent))} months — packing is not the "
                f"constraint, the yard is.")

    tare = block["p07_tare_ratio"]
    if tare["over_threshold"]:
        out.append(
            f"{f.count(tare['over_threshold'])} packing line(s) carry more than "
            f"{f.pct(tare['threshold_pct'])} tare against an overall "
            f"{f.pct(tare['tare_pct'])} — the packaging on those lines is worth "
            f"a design review, not the average.")

    backlog = block["p05_backlog"]
    if backlog["without_rfd"]:
        out.append(
            f"{f.count(backlog['without_rfd'])} of "
            f"{f.count(backlog['open'])} open lines carry no Actual RFD date, "
            f"so they cannot be scheduled or counted as late.")

    cost = block["p09_cost_per_package"]
    comparable = cost["variance_basis"]["measurable"]
    if cost["variance_pct"] is not None and comparable < VARIANCE_MIN_BATCHES:
        out.append(
            f"Cost variance is measured over {f.count(comparable)} batch(es) "
            f"carrying both a quote and an actual — too few to read as a "
            f"figure about packing spend as a whole.")

    rfd = block["p01_rfd_adherence"]
    packing_rate = block["p04_on_time_packing"]
    if (rfd["on_time_pct"] is not None and packing_rate["on_time_pct"] is not None
            and rfd["on_time_pct"] < packing_rate["on_time_pct"]):
        out.append(
            f"Packing keeps its own commitment more often than the commitment "
            f"itself is kept — {f.pct(packing_rate['on_time_pct'])} packed on "
            f"time against {f.pct(rfd['on_time_pct'])} released on time. The "
            f"slippage starts upstream of packing.")

    return out


SAME_DAY_SHARE_PCT = 25.0


LEG_DRIFT_PP = 15.0


LEG_RECENT_MONTHS = 3
LEG_BASELINE_MONTHS = 6


TREND_MIN_MONTHS = LEG_RECENT_MONTHS + LEG_BASELINE_MONTHS


def _drift(series, key="rate_pct"):


    points = [m for m in series if m.get(key) is not None]
    if len(points) < TREND_MIN_MONTHS:
        return None
    recent = points[-LEG_RECENT_MONTHS:]
    baseline = points[-(LEG_RECENT_MONTHS + LEG_BASELINE_MONTHS):
                      -LEG_RECENT_MONTHS]

    def window(rows):
        n = sum(r["measured"] for r in rows)
        if not n:
            return None
        return {
            "value": sum(r[key] * r["measured"] for r in rows) / n,
            "from": rows[0]["month"], "to": rows[-1]["month"], "measured": n,
        }

    was, now = window(baseline), window(recent)
    if was is None or now is None:
        return None
    return was, now, len(points)


def shipments(block):
    out = []


    cut = block["e02_cutoff"]
    on_time = cut["on_time"]
    if (cut["on_time_pct"] is not None and on_time
            and 100 * cut["same_day"] / on_time >= SAME_DAY_SHARE_PCT):
        out.append(
            f"{f.pct(cut['on_time_pct'])} of shipments made the port cut-off, "
            f"but {f.count(cut['same_day'])} of those {f.count(on_time)} gated "
            f"in on the deadline itself — "
            f"{f.pct(100 * cut['same_day'] / on_time)} of every shipment that "
            "passed, with nothing in hand if one truck is late.")


    for key, name in (("e01_hub_dwell", "HUB dwell"),
                      ("e03_port_in_to_sail", "Port-in to sailing")):
        leg = block[key]
        drift = _drift(leg["by_month"])
        if not drift:
            continue
        was, now, months = drift
        
        
        if was["value"] - now["value"] >= LEG_DRIFT_PP:
            out.append(
                f"{name} within {f.count(leg['target_days'])} days has fallen "
                f"from {f.pct(was['value'])} over {was['from']}–{was['to']} to "
                f"{f.pct(now['value'])} over {now['from']}–{now['to']}, against a "
                f"target of {f.pct(leg['target_pct'])}. "
                f"{f.count(months)} months carry a figure.")


    legs = block["e06_cycle"].get("legs")
    if legs and legs["rows"]:
        biggest = max(legs["rows"], key=lambda r: r["mean_days"])
        own = legs["rows"][0]
        out.append(
            f"The average shipping cycle is {f.days(legs['mean_days'])} days, "
            f"{f.pct(biggest['share_pct'])} of it {biggest['leg'].lower()}. "
            f"The leg inside this team's control is {own['leg'].lower()} at "
            f"{f.days(own['mean_days'])} days "
            f"({f.pct(own['share_pct'])}).")


    arr = block["e05_arrival_adherence"]
    if (arr["on_time_pct"] is not None
            and arr["on_time_pct"] < arr["target_pct"]):
        out.append(
            f"{f.pct(arr['on_time_pct'])} of shipments landed by the date the "
            f"carrier promised, against a target of {f.pct(arr['target_pct'])}; "
            f"{f.count(arr['late'])} were late and the slowest tenth by "
            f"{f.days(arr['p90_days'])} days or more. Part of that gap is the "
            "CRO date never being revised when a line reschedules.")


    docs = block["e08_docs_lead"]
    drift = _drift(docs["by_month"])
    if drift:
        was, now, _ = drift
        if was["value"] - now["value"] >= LEG_DRIFT_PP:
            out.append(
                f"Customs papers cleared {f.count(docs['lead_days'])} days "
                f"ahead on {f.pct(now['value'])} of shipments over "
                f"{now['from']}–{now['to']}, against {f.pct(was['value'])} over "
                f"{was['from']}–{was['to']} — read that with the sailing wait "
                "above, since the same gap widens when a vessel slips as when "
                "the paperwork improves.")

    return out
