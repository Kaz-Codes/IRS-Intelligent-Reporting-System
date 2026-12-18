from decimal import Decimal

NOT_STARTED = "Not started"
PARTLY_PACKED = "Partly packed"
FULLY_PACKED = "Fully packed"
PACKING_PROGRESS_VALUES = (NOT_STARTED, PARTLY_PACKED, FULLY_PACKED)


def _item_key(value):

    text = str(value or "")
    if text.startswith("jobitem-"):
        text = text[len("jobitem-"):]
    return int(text) if text.isdigit() else None


def _dec(value):
    if value is None or value == "":
        return Decimal("0")
    try:
        return Decimal(str(value))
    except Exception:
        return Decimal("0")


def compute(items, package_allocations):


    allocated = {}
    for allocations in package_allocations:
        for allocation in allocations or []:
            key = _item_key(allocation.get("itemId"))
            if key is not None:
                allocated[key] = allocated.get(key, Decimal("0")) + _dec(allocation.get("quantity"))

    outstanding = []
    jobs = set()
    for item in items:
        quantity = _dec(item["quantity"])
        if quantity <= 0:
            continue
        done = allocated.get(item["id"], Decimal("0"))
        if done < quantity:
            jobs.add(item["job_id"])
            outstanding.append({
                "job_no": item["job_no"],
                "component": item["component"],
                "item_name": item["item_name"],
                "quantity": float(quantity),
                "remaining": float(quantity - done),
            })

    if not package_allocations:
        progress = NOT_STARTED
    elif outstanding:
        progress = PARTLY_PACKED
    else:
        progress = FULLY_PACKED

    return {
        "packing_progress": progress,
        "unallocated_items": len(outstanding),
        "unallocated_jobs": len(jobs),
        "packing_outstanding": outstanding,
    }


def recompute(db, order_group_id):
    from sqlalchemy import select
    from app.logistics.models import (
        LogisticsOrderGroup, LogisticsConsignment, LogisticsJob, LogisticsJobItem, LogisticsPackage,
    )

    db.flush()      
    rows = db.execute(
        select(LogisticsJobItem.id, LogisticsJob.id, LogisticsJob.job_no, LogisticsJob.component_detail,
               LogisticsJobItem.item_name, LogisticsJobItem.quantity)
        .join(LogisticsJob, LogisticsJob.id == LogisticsJobItem.job_id)
        .where(LogisticsJob.order_group_id == order_group_id,
               LogisticsJob.is_deleted == False, LogisticsJobItem.is_deleted == False)
        .order_by(LogisticsJob.id, LogisticsJobItem.id)
    ).all()
    items = [{"id": i, "job_id": j, "job_no": no, "component": comp, "item_name": name, "quantity": qty}
             for i, j, no, comp, name, qty in rows]
    allocations = db.execute(
        select(LogisticsPackage.allocations)
        .join(LogisticsConsignment, LogisticsConsignment.id == LogisticsPackage.consignment_id)
        .where(LogisticsConsignment.order_group_id == order_group_id,
               LogisticsConsignment.is_deleted == False, LogisticsPackage.is_deleted == False)
    ).scalars().all()

    group = db.get(LogisticsOrderGroup, order_group_id)
    for column, value in compute(items, list(allocations)).items():
        setattr(group, column, value)


def refresh_all(conn):

    import json
    from collections import Counter, defaultdict

    with conn.cursor() as cur:
        cur.execute("""
            SELECT j.order_group_id, i.id, j.id, j.job_no, j.component_detail, i.item_name, i.quantity
            FROM logistics_job_items i JOIN logistics_jobs j ON j.id = i.job_id
            WHERE NOT j.is_deleted AND NOT i.is_deleted
            ORDER BY j.id, i.id""")
        items = defaultdict(list)
        for gid, iid, jid, no, comp, name, qty in cur.fetchall():
            items[gid].append({"id": iid, "job_id": jid, "job_no": no, "component": comp,
                               "item_name": name, "quantity": qty})
        cur.execute("""
            SELECT c.order_group_id, p.allocations
            FROM logistics_packages p JOIN logistics_consignments c ON c.id = p.consignment_id
            WHERE NOT p.is_deleted AND NOT c.is_deleted""")
        allocations = defaultdict(list)
        for gid, alloc in cur.fetchall():
            allocations[gid].append(alloc if isinstance(alloc, list) else json.loads(alloc or "[]"))
        cur.execute("SELECT id FROM logistics_order_groups")
        group_ids = [r[0] for r in cur.fetchall()]

        spread = Counter()
        for gid in group_ids:
            f = compute(items.get(gid, []), allocations.get(gid, []))
            spread[f["packing_progress"]] += 1
            cur.execute("""
                UPDATE logistics_order_groups
                SET packing_progress = %s, unallocated_items = %s, unallocated_jobs = %s,
                    packing_outstanding = %s
                WHERE id = %s""",
                (f["packing_progress"], f["unallocated_items"], f["unallocated_jobs"],
                 json.dumps(f["packing_outstanding"]), gid))
    conn.commit()
    return dict(spread)
