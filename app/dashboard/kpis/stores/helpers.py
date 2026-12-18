from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import func, select, text

from app.dashboard import period as P
from app.dashboard.inventory import calculations as inv_calc
from app.dashboard.inventory import helpers as inv
from app.dashboard.inventory.serializers import serialize_rows
from app.dashboard.inventory.trend import UNCATEGORISED
from app.dashboard.kpis.stores import framework as fw
from app.dashboard.kpis.stores import card_lists
from app.dashboard.kpis.stores import requisitions as req
from app.dashboard.kpis.stores import rules
from app.dashboard.period import coverage as period_coverage
from app.dashboard.period import resolve_period, serialize_period
from app.dashboard.whole import helpers as whole
from app.loading.schemas.stores_schemas import (
    Issuance, PurchasesData, Stock, StoreRequisition,
)
from app.masters.models import Item

TOP_CATEGORIES = 10


def stock_rows(db):

    latest = inv.latest_issuance_date(db)
    consumption = inv.consumption_map(db, latest=latest)
    reorder_levels = inv.reorder_level_map(db)
    issuance, windows = inv.issuance_windows(db, latest=latest)
    purchase_map = inv.latest_purchase_map(db)
    stocks = inv.fetch_filtered_stock(db, None, None, None, None)
    return serialize_rows(stocks, consumption, reorder_levels, issuance,
                          purchase_map, windows["from_12m"])


def _factory_maps():
    names = {code: name for code, name in inv.FACTORY_COLUMNS}
    code_of_name = {name: code for code, name in names.items()}
    
    code_of_purchase = {pc: inv.STOCK_BRANCH_TO_FACTORY_CODE[name]
                        for pc, name in inv.PURCHASES_BRANCH_TO_STOCK_BRANCH.items()}
    return names, code_of_name, code_of_purchase


def issuance_aggregates(db, date_from, date_to, names):


    rows = db.execute(text("""
        select branch,
               count(*), coalesce(sum(total_price), 0),
               count(*) filter (where status is distinct from 'Issue'),
               coalesce(sum(total_price) filter (where status is distinct from 'Issue'), 0),
               count(*) filter (where nullif(btrim(job_number), '') is not null)
        from issuance
        where from_date between :f and :t and branch = any(:names)
        group by branch"""), {"f": date_from, "t": date_to, "names": names}).all()
    return {b: {"lines": int(n), "value": float(v), "hold_lines": int(h), "hold_value": float(hv),
                "traced_lines": int(j)}
            for b, n, v, h, hv, j in rows}


def category_figures(db, date_from, date_to, consumption, names, code_of_name):


    per = {c: defaultdict(lambda: {"available": 0.0, "consumed": 0.0}) for c in names}
    rows_by = {}
    for code, name in names.items():
        rows = inv.category_stock_rows(db, date_from, date_to, [name])
        rows_by[code] = rows
        for r in rows:
            per[code][r["category"] or UNCATEGORISED]["available"] += float(r["available"] or 0)

    cat = "coalesce(nullif(i.category, ''), :unc)"
    params = {"f": date_from, "t": date_to, "names": list(names.values()), "unc": UNCATEGORISED}
    if consumption.get("effective_days"):
        params.update(f=consumption["from"], t=consumption["to"])
        for branch, category, value in db.execute(text(f"""
                select x.branch, {cat}, coalesce(sum(x.total_price), 0)
                from issuance x left join items i on i.item_code = x.item_code
                where x.from_date between :f and :t and x.branch = any(:names)
                  and exists (select 1 from stock s
                              where s.item_code = x.item_code and s.branch = x.branch)
                group by 1, 2"""), params).all():
            per[code_of_name[branch]][category]["consumed"] += float(value)
    return {c: {k: dict(v) for k, v in d.items()} for c, d in per.items()}, rows_by


def purchase_vs_issuance(db, date_from, date_to, names, code_of_name, code_of_purchase):


    cat = func.coalesce(Item.category, UNCATEGORISED)
    out = defaultdict(lambda: defaultdict(lambda: {"purchased": 0.0, "issued": 0.0}))
    rows = db.execute(
        select(PurchasesData.branch, cat, func.coalesce(func.sum(PurchasesData.amount), 0))
        .select_from(PurchasesData)
        .join(Item, Item.item_code == PurchasesData.item_code, isouter=True)
        .where(PurchasesData.purchase.between(date_from, date_to))
        .where(PurchasesData.branch.in_(list(code_of_purchase)))
        .group_by(PurchasesData.branch, cat)).all()
    for branch, category, value in rows:
        out[code_of_purchase[branch]][category]["purchased"] += float(value)
    rows = db.execute(
        select(Issuance.branch, cat, func.coalesce(func.sum(Issuance.total_price), 0))
        .select_from(Issuance)
        .join(Item, Item.item_code == Issuance.item_code, isouter=True)
        .where(Issuance.from_date.between(date_from, date_to))
        .where(Issuance.branch.in_(names))
        .group_by(Issuance.branch, cat)).all()
    for branch, category, value in rows:
        out[code_of_name[branch]][category]["issued"] += float(value)
    return {c: dict(v) for c, v in out.items()}


def resolve_window(db, date_from=None, date_to=None):


    p_from, p_to, kind = resolve_period(date_from, date_to)
    bounds_from, _bounds_to = whole.issuance_bounds(db)
    q_from = bounds_from if (p_from == date.min and bounds_from) else p_from
    return p_from, p_to, kind, q_from


def gather(db, date_from=None, date_to=None):
    p_from, p_to, kind, q_from = resolve_window(db, date_from, date_to)

    names, code_of_name, code_of_purchase = _factory_maps()
    
    
    factories = [{"code": code, "name": names[code], "segment": key}
                 for key, _label, codes in inv.SEGMENTS for code in codes]
    name_list = list(names.values())
    latest = inv.latest_issuance_date(db)

    
    by_branch = {b: float(a) for b, a, _n in whole.stock_by_branch(db)}
    consumption = whole.consumption_by_branch_for_period(db, q_from, p_to)
    available = {c: by_branch.get(n, 0.0) for c, n in names.items()}
    consumed = {c: float(consumption["by_branch"].get(n, 0) or 0) for c, n in names.items()}
    stock_value_total, _a, _i = whole.stock_totals(db)

    
    pipeline_rows = stock_rows(db)
    movement_counts = {r["branch"]: r for r in inv_calc.movement_by_branch(pipeline_rows)}
    movement_values = whole.movement_value_by_factory(db)
    stock = db.execute(
        select(Stock.item_code, Stock.item_name, Stock.branch, Stock.available_qty,
               Stock.available_amount, Stock.stock_qty_amount)).all()
    
    
    movement_of = {(r["item_code"], r["branch"]): r["movement"] for r in pipeline_rows}
    positions = {c: [] for c in names}
    stock_value = {c: 0.0 for c in names}      
    for item_code, item_name, branch, aq, aa, sa in stock:
        code = code_of_name.get(branch)
        if code is None:
            continue
        stock_value[code] += float(sa or 0)
        positions[code].append({"item_code": item_code, "item_name": item_name,
                                "available_qty": aq, "available_amount": aa,
                                "movement": movement_of.get((item_code, branch))})

    movement = {}
    class_rows = {c: {"Fast moving": [], "Slow moving": [], "Dead": [], rules.NEW_STOCK_CLASS: []} for c in names}
    for r in pipeline_rows:
        code = code_of_name.get(r["branch"])
        klass = inv_calc.movement_class(r)
        if code and not klass and rules.is_new_stock(r):
            klass = rules.NEW_STOCK_CLASS      
        if code and klass:
            class_rows[code][klass].append({
                "item_code": r["item_code"], "item_name": r["item"],
                "available_amount": r["available_amount"]})
    for c, n in names.items():
        mc, mv = movement_counts.get(n) or {}, movement_values.get(n) or {}
        movement[c] = {
            "fast": {"count": int(mc.get("fast") or 0), "value": float(mv.get(inv_calc.MOVE_FAST) or 0)},
            "slow": {"count": int(mc.get("slow") or 0), "value": float(mv.get(inv_calc.MOVE_SLOW) or 0)},
            "dead": {"count": int(mc.get("dead") or 0), "value": float(mv.get(inv_calc.MOVE_DEAD) or 0)},
            "new_stock": rules.new_stock_summary(class_rows[c][rules.NEW_STOCK_CLASS]),
        }

    
    agg = issuance_aggregates(db, q_from, p_to, name_list)
    issuance = {c: agg.get(n, {}) for c, n in names.items()}
    hold_rows = {c: [] for c in names}
    for r in db.execute(text("""
            select branch, item_code, item_name, ref_no, from_date, quantity, total_price, status,
                   description
            from issuance
            where from_date between :f and :t and branch = any(:names)
              and status is distinct from 'Issue'
            order by total_price desc nulls last"""),
            {"f": q_from, "t": p_to, "names": name_list}).all():
        row = {"item_code": r.item_code, "item_name": r.item_name, "ref_no": r.ref_no,
               "date": r.from_date, "quantity": r.quantity, "value": float(r.total_price or 0),
               "status": r.status, "description": r.description}
        hold_rows[code_of_name[r.branch]].append(row)

    
    latest_prepare = db.execute(select(func.max(StoreRequisition.prepare_date))).scalar()
    earliest_p, _latest_p, total_requests = db.execute(
        select(func.min(StoreRequisition.prepare_date), func.max(StoreRequisition.prepare_date),
               func.count())).one()
    ref_purchase = dict(db.execute(
        select(PurchasesData.ref_no, func.max(PurchasesData.purchase))
        .where(PurchasesData.ref_no.isnot(None)).group_by(PurchasesData.ref_no)).all())

    requests = {c: [] for c in names}
    rq_rows = db.execute(
        select(StoreRequisition.branch, StoreRequisition.ref_no, StoreRequisition.item_code,
               StoreRequisition.item_name, StoreRequisition.status, StoreRequisition.req_quantity,
               StoreRequisition.pending_quantity, StoreRequisition.prepare_date,
               StoreRequisition.stock_in_date, StoreRequisition.original_required_date)
        .where(StoreRequisition.prepare_date.between(q_from, p_to))).all()
    summary_rows = []
    for branch, ref_no, item_code, item_name, status, rq, pq, prep, sin, orig in rq_rows:
        summary_rows.append((branch, status, prep, pq))
        code = code_of_name.get(branch)
        if code is None or req.bucket(status, pq) is None:
            continue
        requests[code].append({"ref_no": ref_no, "item_code": item_code, "item_name": item_name,
                               "status": status, "req": rq, "pending": pq, "prepare": prep,
                               "stock_in": sin, "orig_required": orig,
                               "purchase_date": ref_purchase.get(ref_no)})

    received = {c: [] for c in names}
    for branch, ref_no, item_name, status, sin in db.execute(
            select(StoreRequisition.branch, StoreRequisition.ref_no, StoreRequisition.item_name,
                   StoreRequisition.status, StoreRequisition.stock_in_date)
            .where(StoreRequisition.status.in_(["InStock", "PartialInStock"]))
            .where(StoreRequisition.stock_in_date.isnot(None))).all():
        code = code_of_name.get(branch)
        if code:
            received[code].append({"ref_no": ref_no, "item_name": item_name,
                                   "status": status, "stock_in": sin})

    
    lead = {c: [] for c in names}
    lead_tail = {c: [] for c in names}
    for branch, ref_no, item_name, purchase, ppc in db.execute(
            select(PurchasesData.branch, PurchasesData.ref_no, PurchasesData.item_name,
                   PurchasesData.purchase, PurchasesData.ppc_store)
            .where(PurchasesData.purchase.between(q_from, p_to))
            .where(PurchasesData.branch.in_(list(code_of_purchase)))
            .where(PurchasesData.ppc_store.isnot(None))).all():
        code = code_of_purchase[branch]
        diff = (purchase - ppc).days
        lead[code].append(diff)
        if diff > P.LEAD_TAIL_DAYS:
            lead_tail[code].append({"ref_no": ref_no, "item_name": item_name, "diff": diff,
                                   "purchase": purchase, "ppc": ppc})

    
    purchases = {c: float(sum(float(v or 0) for _d, v in inv.purchases_by_day(db, q_from, p_to, [n])))
                 for c, n in names.items()}

    
    categories, category_rows = category_figures(db, q_from, p_to, consumption, names, code_of_name)

    
    purchases_p = db.execute(
        select(func.count(), func.coalesce(func.sum(PurchasesData.amount), 0))
        .where(PurchasesData.purchase.between(q_from, p_to))
        .where(PurchasesData.branch.in_(list(code_of_purchase)))).one()
    data_sources = [
        {"label": "Stock lines", "table": "stock", "window": "Today's snapshot; it does not follow the period", "lines": sum(len(v) for v in positions.values()),
         "with_available": sum(1 for v in positions.values() for p in v if float(p["available_qty"] or 0) > 0),
         "value": float(sum(available.values()))},
        {"label": "Issuance lines", "table": "issuance", "window": "Dated inside the period, by issue date",
         "lines": sum(i.get("lines", 0) for i in issuance.values()),
         "value": sum(i.get("value", 0) for i in issuance.values())},
        {"label": "Requisition lines", "table": "store_requisition",
         "window": "Prepared inside the period, by prepare date; StoreRejected left out",
         "lines": sum(len(v) for v in requests.values()), "value": None},
        {"label": "Purchase lines", "table": "purchases_data",
         "window": "Dated inside the period, by purchase date; the factory branch codes only", "lines": int(purchases_p[0]),
         "value": float(purchases_p[1])},
    ]

    return {
        "period": serialize_period(p_from, p_to, kind),
        "coverage": whole.issuance_coverage(db, p_from, p_to),
        "window": {"from": q_from, "to": p_to},
        "effective_days": consumption["effective_days"],
        "latest_issuance": latest,
        "latest_prepare": latest_prepare,
        "stock_value_total": float(stock_value_total),
        "factories": factories,
        "segments": list(inv.SEGMENTS),
        "available": available, "consumed": consumed,
        "positions": positions, "stock_value": stock_value,
        "categories": categories, "category_rows": category_rows,
        "period_days": (p_to - q_from).days + 1,
        "issuance": issuance, "hold_rows": hold_rows,
        "requests": requests, "received": received,
        "lead": lead, "lead_tail": lead_tail,
        "purchases": purchases, "window_codes": list(code_of_purchase),
        "card_lists": card_lists.embedded(db, q_from, p_to, factories),
        "movement": movement, "class_rows": class_rows,
        "purchase_vs_issuance": purchase_vs_issuance(db, q_from, p_to, name_list, code_of_name, code_of_purchase),
        "branch_summary": req.summarise(summary_rows, {n: c for c, n in names.items()}, latest_prepare),
        "requests_coverage": period_coverage(earliest_p, latest_prepare, len(rq_rows), total_requests,
                                             "prepare_date"),
        "data_sources": data_sources,
    }
