from sqlalchemy import text

from app.dashboard.inventory import helpers as inv
from app.dashboard.kpis.format import money
from app.dashboard.references import clamp, paginate

PAGE_SIZE = 25


def _scope(codes):
    names = {code: name for code, name in inv.FACTORY_COLUMNS}
    code_of_purchase = {pc: inv.STOCK_BRANCH_TO_FACTORY_CODE[n]
                        for pc, n in inv.PURCHASES_BRANCH_TO_STOCK_BRANCH.items()}
    return ([names[c] for c in codes],
            [pc for pc, fc in code_of_purchase.items() if fc in codes],
            names, code_of_purchase)


def page(db, key, codes, date_from, date_to, page_no=None, page_size=None, search=None):

    if key not in ("purchases", "issuance"):
        raise KeyError(key)
    page_no, size = clamp(page_no or 1, page_size or PAGE_SIZE)
    branch_names, pcodes, names, code_of_purchase = _scope(codes)
    term = (search or "").strip()
    params = {"f": date_from, "t": date_to, "like": f"%{term}%", "lim": size,
              "off": (page_no - 1) * size}
    if key == "issuance":
        params["b"] = branch_names
        where = ("from_date between :f and :t and branch = any(:b)"
                 + (" and (ref_no ilike :like or item_name ilike :like)" if term else ""))
        total = db.execute(text(f"select count(*) from issuance where {where}"), params).scalar()
        rows = db.execute(text(f"""
            select id, ref_no, item_name, branch, from_date, status, total_price
            from issuance where {where}
            order by total_price desc nulls last, id limit :lim offset :off"""), params).all()
        code_of_name = {n: c for c, n in names.items()}
        items = [{"id": f"issuance-{r.id}", "reference": r.ref_no or "—", "detail": r.item_name,
                  "meta": f"{names[code_of_name[r.branch]]} · {r.status or 'no status'} · {r.from_date}",
                  "badge": money(r.total_price or 0)} for r in rows]
    else:
        params["b"] = pcodes
        where = ("purchase between :f and :t and branch = any(:b)"
                 + (" and (ref_no ilike :like or item_name ilike :like or supplier ilike :like)" if term else ""))
        total = db.execute(text(f"select count(*) from purchases_data where {where}"), params).scalar()
        rows = db.execute(text(f"""
            select id, ref_no, item_name, branch, purchase, supplier, amount
            from purchases_data where {where}
            order by amount desc nulls last, id limit :lim offset :off"""), params).all()
        items = [{"id": f"purchases-{r.id}", "reference": r.ref_no or "—", "detail": r.item_name,
                  "meta": f"{names[code_of_purchase[r.branch]]} · {r.supplier or 'no supplier'} · {r.purchase}",
                  "badge": money(r.amount or 0)} for r in rows]
    return paginate(items, page_no, size, total=int(total), unit="line")


def embedded(db, date_from, date_to, factories):

    out = {}
    scopes = {"GROUP": [f["code"] for f in factories], **{f["code"]: [f["code"]] for f in factories}}
    for scope, codes in scopes.items():
        out[scope] = {k: page(db, k, codes, date_from, date_to) for k in ("purchases", "issuance")}
    return out
