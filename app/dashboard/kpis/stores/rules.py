from statistics import median

from app.dashboard import period as P
from app.dashboard.inventory.calculations import MOVE_FAST, holds_available


KEYS = [
    "turnover", "days_on_hand", "dead_stock", "fast_stockout",
    "issuance_on_hold", "issue_traceability",
    "fill_rate", "on_time_availability", "received_not_issued",
    "grn_posting", "lead_time",
]


NEW_STOCK_CLASS = "New stock"


def is_new_stock(position):

    return holds_available(position) and position.get("movement") is None


def new_stock_summary(positions):

    return {"count": len(positions),
            "value": round(sum(float(p["available_amount"] or 0) for p in positions), 2)}


def pct(part, whole, digits=1):

    if not whole:
        return None
    return round(float(part) / float(whole) * 100, digits)


def med(values, digits=1):
    values = [v for v in values if v is not None]
    return round(float(median(values)), digits) if values else None


def is_fast_mover(movement):


    return movement == MOVE_FAST


BUCKETS = [("0–3", 0, 3), ("4–7", 4, 7), ("8–15", 8, 15), ("16–30", 16, 30), ("31–90", 31, 90)]
OVER_90 = ">90"
BUCKET_LABELS = [b[0] for b in BUCKETS] + [OVER_90]


def age_bucket(age):


    age = max(0, int(age))
    for label, lo, hi in BUCKETS:
        if lo <= age <= hi:
            return label
    return OVER_90


def request_age(latest_prepare, stock_in):


    return max(0, (latest_prepare - stock_in).days)


def available_on_time(stock_in, original_required):

    return stock_in <= original_required


def grn_on_time(stock_in, purchase_date, days=P.GRN_POST_DAYS):


    return (stock_in - purchase_date).days <= days


TARGET_TEXT = {
    "turnover": f"≥ {P.TURNOVER_MIN:.1f}x",
    "days_on_hand": f"≤ {P.DAYS_ON_HAND_MAX} days",
    "dead_stock": f"≤ {P.DEAD_STOCK_MAX_PCT}%",
    "fast_stockout": f"≤ {P.STOCKOUT_MAX_PCT}%",
    "issuance_on_hold": f"≤ {P.HOLD_MAX_PCT}%",
    "issue_traceability": f"≥ {P.TRACEABILITY_MIN_PCT}%",
    "fill_rate": f"≥ {P.FILL_MIN_PCT}%",
    "on_time_availability": f"≥ {P.ON_TIME_MIN_PCT}%",
    "received_not_issued": f"{P.RECEIVED_NOT_ISSUED_MAX_LINES} lines over {P.RECEIVED_NOT_ISSUED_DAYS} days",
    "grn_posting": f"≥ {P.GRN_POSTING_MIN_PCT}%",
    "lead_time": f"≤ {P.LEAD_MEDIAN_MAX_DAYS} days median, and tail ≤ {P.LEAD_TAIL_MAX_PCT}%",
}


def _round(v, digits=1):
    return None if v is None else round(float(v), digits)


def _at_least(value, target):
    if value is None:
        return None, None
    v = _round(value)
    return v >= target, (None if v >= target else round(target - v, 1))


def _at_most(value, target):
    if value is None:
        return None, None
    v = _round(value)
    return v <= target, (None if v <= target else round(v - target, 1))


GAP_UNIT = {"turnover": "x", "days_on_hand": "days", "received_not_issued": "lines"}


def evaluate(key, m):


    unit = GAP_UNIT.get(key, "pts")
    if key == "turnover":
        ok, gap = _at_least(m.get("turnover"), P.TURNOVER_MIN)
    elif key == "days_on_hand":
        ok, gap = _at_most(m.get("days"), P.DAYS_ON_HAND_MAX)
    elif key == "dead_stock":
        ok, gap = _at_most(m.get("dead_pct"), P.DEAD_STOCK_MAX_PCT)
    elif key == "fast_stockout":
        ok, gap = _at_most(m.get("stockout_pct"), P.STOCKOUT_MAX_PCT)
    elif key == "issuance_on_hold":
        ok, gap = _at_most(m.get("hold_pct"), P.HOLD_MAX_PCT)
    elif key == "issue_traceability":
        ok, gap = _at_least(m.get("traceable_pct"), P.TRACEABILITY_MIN_PCT)
    elif key == "fill_rate":
        ok, gap = _at_least(m.get("fill_pct"), P.FILL_MIN_PCT)
    elif key == "on_time_availability":
        ok, gap = _at_least(m.get("on_time_pct"), P.ON_TIME_MIN_PCT)
    elif key == "received_not_issued":
        lines = m.get("lines")
        ok, gap = (None, None) if lines is None else (
            lines <= P.RECEIVED_NOT_ISSUED_MAX_LINES,
            None if lines <= P.RECEIVED_NOT_ISSUED_MAX_LINES else lines - P.RECEIVED_NOT_ISSUED_MAX_LINES)
    elif key == "grn_posting":
        ok, gap = _at_least(m.get("grn_pct"), P.GRN_POSTING_MIN_PCT)
    elif key == "lead_time":
        a, ga = _at_most(m.get("median_days"), P.LEAD_MEDIAN_MAX_DAYS)
        b, gb = _at_most(m.get("tail_pct"), P.LEAD_TAIL_MAX_PCT)
        if a is None or b is None:
            ok, gap = None, None
        else:
            ok = a and b
            gap = ga if ga is not None else gb          
            unit = "days" if ga is not None else "pts"
    else:
        return None, None, None
    if ok is None:
        return None, None, None
    return ("on_target" if ok else "off_target"), gap, unit
