from datetime import date, timedelta
from decimal import Decimal

MONTH_TO_DATE = "month_to_date"
CUSTOM = "custom"
ALL_DATA = "all_data"


PURCHASES_DATE_DEFAULT = "purchase"


DEAD_STOCK_WINDOW_DAYS = 365


AGED_REQUEST_WARNING_DAYS = 3
AGED_REQUEST_CRITICAL_DAYS = 7


RUNNING_OUT_DAYS = 30


STOCK_DAYS_GOOD = (30, 90)
STOCK_DAYS_BAD_BELOW = 15
STOCK_DAYS_BAD_ABOVE = 180


FAST_SHARE_GOOD_MIN = 70
FAST_SHARE_BAD_BELOW = 40

SLOW_SHARE_GOOD_MAX = 5
SLOW_SHARE_BAD_ABOVE = 15

DEAD_SHARE_GOOD_MAX = 2
DEAD_SHARE_BAD_ABOVE = 5


TURNOVER_MIN = 8.0                    
DAYS_ON_HAND_MAX = 45                 
DEAD_STOCK_MAX_PCT = 10               
STOCKOUT_MAX_PCT = 1                  
HOLD_MAX_PCT = 0.5                    
TRACEABILITY_MIN_PCT = 95             
FILL_MIN_PCT = 97                     
ON_TIME_MIN_PCT = 80                  
RECEIVED_NOT_ISSUED_MAX_LINES = 0     
GRN_POSTING_MIN_PCT = 90              
LEAD_MEDIAN_MAX_DAYS = 7              
LEAD_TAIL_MAX_PCT = 5                 


GRN_POST_DAYS = 2                 
RECEIVED_NOT_ISSUED_DAYS = 7      
LEAD_TAIL_DAYS = 30               


REQUISITION_AGED_DAYS = 90

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


def resolve_period(date_from=None, date_to=None, today=None, all_data=False):


    today = today or date.today()

    if all_data:
        return None, None, ALL_DATA

    if date_from is None and date_to is None:
        return today.replace(day=1), today, MONTH_TO_DATE

    return (date_from or date.min, date_to or today, CUSTOM)


def period_label(start, end, kind):

    if kind == ALL_DATA:
        return "All data"

    if kind == MONTH_TO_DATE:
        return f"{MONTH_NAMES[start.month - 1]} {start.year} to date"

    if start == date.min:
        return f"Up to {end.isoformat()}"

    if start.year == end.year and start.month == end.month:
        if start.day == 1:
            return f"{MONTH_NAMES[start.month - 1]} {start.year}"

    return f"{start.isoformat()} to {end.isoformat()}"


def serialize_period(start, end, kind):
    return {
        "from": start if start not in (None, date.min) else None,
        "to": end,
        "kind": kind,
        "label": period_label(start, end, kind),
    }


DAY = "day"
WEEK = "week"
MONTH = "month"
QUARTER = "quarter"


def bucket_size(start, end):


    span = (end - start).days + 1

    if span <= 45:
        return DAY, 3
    if span <= 120:
        return WEEK, 7
    if span <= 1100:            
        return MONTH, 0
    return QUARTER, 0


def _month_start(d):
    return d.replace(day=1)


def _add_month(d):
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1)


def trend_buckets(start, end):

    kind, days = bucket_size(start, end)
    buckets = []

    if kind in (MONTH, QUARTER):
        step = 3 if kind == QUARTER else 1
        
        
        cursor = _month_start(start)
        if kind == QUARTER:
            cursor = cursor.replace(month=((cursor.month - 1) // 3) * 3 + 1)

        while cursor <= end:
            nxt = cursor
            for _ in range(step):
                nxt = _add_month(nxt)

            label = (f"Q{(cursor.month - 1) // 3 + 1} {cursor.year}"
                     if kind == QUARTER
                     else f"{MONTH_NAMES[cursor.month - 1][:3]} {cursor.year}")

            buckets.append((cursor, nxt - timedelta(days=1), label))
            cursor = nxt
        return buckets

    cursor = start
    while cursor <= end:
        last = min(cursor + timedelta(days=days - 1), end)
        
        label = (f"{cursor.day}–{last.day} {MONTH_NAMES[last.month - 1][:3]}"
                 if last != cursor
                 else f"{cursor.day} {MONTH_NAMES[cursor.month - 1][:3]}")
        buckets.append((cursor, last, label))
        cursor = last + timedelta(days=1)

    return buckets


def build_trend(start, end, dated_values):


    buckets = trend_buckets(start, end)
    totals = {b[0]: Decimal("0") for b in buckets}
    counts = {b[0]: 0 for b in buckets}

    edges = [b[0] for b in buckets]

    for when, amount in dated_values:
        if when is None or when < start or when > end:
            continue
        
        placed = None
        for edge in edges:
            if edge <= when:
                placed = edge
            else:
                break
        if placed is not None:
            totals[placed] += amount or Decimal("0")
            counts[placed] += 1

    kind, days = bucket_size(start, end)

    return {
        "granularity": kind,
        "bucket_days": days,
        "points": [
            {
                "bucket": b[0].isoformat(),
                "label": b[2],
                "value": totals[b[0]],
                "count": counts[b[0]],
            }
            for b in buckets
        ],
    }


def coverage(earliest, latest, rows_in_period, total_rows, date_field):


    return {
        "date_field": date_field,
        "earliest": earliest,
        "latest": latest,
        "rows_in_period": rows_in_period,
        "rows_total": total_rows,
        "is_empty": rows_in_period == 0,
        
        "latest_month": latest.replace(day=1) if latest else None,
    }
