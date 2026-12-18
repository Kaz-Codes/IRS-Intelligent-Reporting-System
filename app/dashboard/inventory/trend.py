from datetime import date, timedelta
from decimal import Decimal

from app.dashboard.stock_runway import days_of_stock as value_days_of_stock


DAILY_MAX_DAYS = 31
WEEKLY_MAX_DAYS = 120


def granularity_for(start, end):

    span = (end - start).days + 1
    if span <= DAILY_MAX_DAYS:
        return "daily"
    if span <= WEEKLY_MAX_DAYS:
        return "weekly"
    return "monthly"


def _month_start(d):
    return date(d.year, d.month, 1)


def _next_month(d):
    return date(d.year + 1, 1, 1) if d.month == 12 else date(d.year, d.month + 1, 1)


def build_buckets(start, end):


    gran = granularity_for(start, end)
    buckets = []

    if gran == "daily":
        day = start
        while day <= end:
            buckets.append((day, day))
            day += timedelta(days=1)
        return gran, buckets

    if gran == "weekly":
        
        cursor = start - timedelta(days=start.weekday())
        while cursor <= end:
            stop = cursor + timedelta(days=6)
            buckets.append((max(cursor, start), min(stop, end)))
            cursor = stop + timedelta(days=1)
        return gran, buckets

    cursor = _month_start(start)
    while cursor <= end:
        stop = _next_month(cursor) - timedelta(days=1)
        buckets.append((max(cursor, start), min(stop, end)))
        cursor = _next_month(cursor)
    return gran, buckets


def _in_coverage(bucket_start, bucket_end, cov):


    lo, hi = cov
    if lo is None or hi is None:
        return False
    return not (bucket_end < lo or bucket_start > hi)


def trend_payload(start, end, purchase_rows, issuance_rows,
                  purchase_coverage, issuance_coverage):


    gran, buckets = build_buckets(start, end)

    def fold(rows):
        totals = {}
        for when, amount in rows:
            if when is None or amount is None:
                continue
            totals[when] = totals.get(when, Decimal("0")) + Decimal(str(amount))
        return totals

    purchased, issued = fold(purchase_rows), fold(issuance_rows)

    out = []
    for b_start, b_end in buckets:
        day = b_start
        p_sum = i_sum = Decimal("0")
        while day <= b_end:
            p_sum += purchased.get(day, Decimal("0"))
            i_sum += issued.get(day, Decimal("0"))
            day += timedelta(days=1)
        out.append({
            "start": b_start.isoformat(),
            "end": b_end.isoformat(),
            "purchases": float(p_sum) if _in_coverage(b_start, b_end, purchase_coverage) else None,
            "issued": float(i_sum) if _in_coverage(b_start, b_end, issuance_coverage) else None,
        })


    return {
        "granularity": gran,
        "buckets": out,
        "totals": {
            "purchases": float(sum((Decimal(str(b["purchases"])) for b in out
                                    if b["purchases"] is not None), Decimal("0"))),
            "issued": float(sum((Decimal(str(b["issued"])) for b in out
                                 if b["issued"] is not None), Decimal("0"))),
        },
        "coverage": {
            "purchases": {"min": purchase_coverage[0].isoformat() if purchase_coverage[0] else None,
                          "max": purchase_coverage[1].isoformat() if purchase_coverage[1] else None},
            "issuance": {"min": issuance_coverage[0].isoformat() if issuance_coverage[0] else None,
                         "max": issuance_coverage[1].isoformat() if issuance_coverage[1] else None},
        },
    }


UNCATEGORISED = "Uncategorised"
OTHERS = "Others"


def top_categories(rows, period_days, limit=5):


    agg = {}
    for row in rows:
        name = row.get("category") or UNCATEGORISED
        entry = agg.setdefault(name, {
            "quantity": Decimal("0"), "amount": Decimal("0"),
            "available": Decimal("0"), "issued": Decimal("0"), "units": set(),
        })
        entry["quantity"] += Decimal(str(row.get("quantity") or 0))
        entry["amount"] += Decimal(str(row.get("amount") or 0))
        entry["available"] += Decimal(str(row.get("available") or 0))
        entry["issued"] += Decimal(str(row.get("issued_in_period") or 0))
        if row.get("unit"):
            entry["units"].add(row["unit"])

    ranked = sorted(agg.items(), key=lambda kv: kv[1]["amount"], reverse=True)
    head, tail = ranked[:limit], ranked[limit:]

    def block(name, entry, member_count, is_others):
        return {
            "name": name,
            "quantity": float(entry["quantity"]),


            "mixed_units": len(entry["units"]) > 1,
            "amount": float(entry["amount"]),


            "available": float(entry["available"]),
            "stock_days": value_days_of_stock(entry["available"], entry["issued"],
                                              period_days),


            "issued_in_period": float(entry["issued"]),
            "is_others": is_others,
            "member_count": member_count,
        }

    out = [block(name, entry, 1, False) for name, entry in head]


    if tail:
        merged = {"quantity": Decimal("0"), "amount": Decimal("0"),
                  "available": Decimal("0"), "issued": Decimal("0"),
                  "units": set()}
        for _name, entry in tail:
            merged["quantity"] += entry["quantity"]
            merged["amount"] += entry["amount"]
            merged["available"] += entry["available"]
            merged["issued"] += entry["issued"]
            merged["units"] |= entry["units"]
        out.append(block(OTHERS, merged, len(tail), True))

    return {
        "categories": out,
        "total_amount": float(sum((Decimal(str(c["amount"])) for c in out),
                                  Decimal("0"))),
    }
