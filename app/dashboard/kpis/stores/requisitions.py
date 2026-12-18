from statistics import median

from app.dashboard.period import REQUISITION_AGED_DAYS

PARTIAL_STATUSES = frozenset({
    "Partial Issued", "PartialInStock", "PartialGatePass",
    "VCPartialDelivered", "PartialShiftingPlan",
})
EXCLUDED_STATUSES = frozenset({"StoreRejected"})

FULFILLED, PARTIAL, OPEN = "fulfilled", "partial", "open"


AGED_LABEL = f"Not fully issued, over {REQUISITION_AGED_DAYS} days"

LIKELY_STALE_STATUSES = ("InStock", "GatePass", "Partial Issued")


def is_pending(pending_quantity):

    return pending_quantity is not None and float(pending_quantity) > 0


def bucket(status, pending_quantity):


    if status in EXCLUDED_STATUSES:
        return None
    if not is_pending(pending_quantity):
        return FULFILLED
    if status in PARTIAL_STATUSES:
        return PARTIAL
    return OPEN


def _pct(part, whole):
    return round(part / whole * 100, 1) if whole else None


def summarise(rows, branch_to_code, latest, aged_days=REQUISITION_AGED_DAYS):


    units = {}
    unmapped = 0
    rejected = 0
    status_counts = {}

    for branch, status, prepared, pending in rows:
        code = branch_to_code.get(branch)
        if code is None:
            unmapped += 1
            continue
        b = bucket(status, pending)
        if b is None:
            rejected += 1
            continue
        u = units.setdefault(code, {
            "total": 0, FULFILLED: 0, PARTIAL: 0, OPEN: 0,
            "ages": [], "aged_by_status": {},
        })
        u["total"] += 1
        u[b] += 1
        status_counts[(status, b)] = status_counts.get((status, b), 0) + 1

        if b != FULFILLED and prepared is not None and latest is not None:
            age = (latest - prepared).days
            u["ages"].append(age)
            if age > aged_days:
                u["aged_by_status"][status] = u["aged_by_status"].get(status, 0) + 1

    out = {}
    for code, u in units.items():
        out[code] = finish(u)

    return {
        "units": out,
        "excluded_unmapped": unmapped,
        "excluded_rejected": rejected,
        "statuses": sorted(
            ({"status": s, "bucket": b, "count": n} for (s, b), n in status_counts.items()),
            key=lambda r: (-r["count"], r["status"])),
    }


def finish(u):

    total = u["total"]
    aged_by_status = u["aged_by_status"]
    aged = sum(aged_by_status.values())
    return {
        "total": total,
        "fulfilled": u[FULFILLED],
        "partial": u[PARTIAL],
        "open": u[OPEN],
        "fulfil_pct": _pct(u[FULFILLED], total),
        "partial_pct": _pct(u[PARTIAL], total),
        "open_pct": _pct(u[OPEN], total),
        "aged_open": aged,
        "median_open_age": (round(float(median(u["ages"])), 1) if u["ages"] else None),
        "aged_by_status": sorted(
            ({"status": s, "count": n} for s, n in aged_by_status.items()),
            key=lambda r: (-r["count"], r["status"])),
        
        "_ages": list(u["ages"]),
        "_aged_by_status": dict(aged_by_status),
    }


def roll_up(units, codes):


    u = {"total": 0, FULFILLED: 0, PARTIAL: 0, OPEN: 0, "ages": [], "aged_by_status": {}}
    for code in codes:
        s = units.get(code)
        if not s:
            continue
        u["total"] += s["total"]
        u[FULFILLED] += s["fulfilled"]
        u[PARTIAL] += s["partial"]
        u[OPEN] += s["open"]
        u["ages"].extend(s["_ages"])
        for st, n in s["_aged_by_status"].items():
            u["aged_by_status"][st] = u["aged_by_status"].get(st, 0) + n
    return finish(u)


def aged_mostly_stale(stats):


    aged = stats.get("aged_open") or 0
    if not aged:
        return False
    stale = sum(r["count"] for r in stats["aged_by_status"]
                if r["status"] in LIKELY_STALE_STATUSES)
    return stale * 2 > aged
