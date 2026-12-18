from collections import defaultdict
from datetime import date
from decimal import Decimal

from sqlalchemy import and_, func

from app.loading.schemas.stores_schemas import PurchasesData


STATUS_PENDING = "Pending"
STATUS_COMPLETED = "On Time"
STATUS_DELAYED = "Delayed"
PURCHASE_STATUSES = [STATUS_PENDING, STATUS_COMPLETED, STATUS_DELAYED]


def derive_status(purchase, required_d):
    if purchase is None:
        return STATUS_PENDING
    if required_d is not None and required_d < purchase:
        return STATUS_DELAYED
    return STATUS_COMPLETED


def days_overdue(purchase, required_d):
    if purchase is not None and required_d is not None and required_d < purchase:
        return (purchase - required_d).days
    return None


def _amount(row):
    return row.amount or Decimal("0")


def counts_in_value(row, branch_filtered=False):


    key = supplier_key(row.supplier)
    if key in NON_SUPPLIERS:
        return False
    return branch_filtered or key not in IN_HOUSE_SUPPLIERS


def total_value(rows, branch_filtered=False):


    total = Decimal("0")
    for row in rows:
        if counts_in_value(row, branch_filtered):
            total += _amount(row)
    return total


NON_SUPPLIERS = {"import (hq1)"}


IN_HOUSE_SUPPLIERS = {"blueforge engineering pvt ltd"}


def supplier_key(name):

    return (name or "").strip().lower()


def is_in_house(name):
    return supplier_key(name) in IN_HOUSE_SUPPLIERS


def counts_in_value_sql(branch_filtered=False):

    key = func.coalesce(func.lower(func.trim(PurchasesData.supplier)), "")
    clause = key.notin_(sorted(NON_SUPPLIERS))
    if not branch_filtered:
        clause = and_(clause, key.notin_(sorted(IN_HOUSE_SUPPLIERS)))
    return clause


def is_real_supplier(name):


    return bool(name) and supplier_key(name) not in NON_SUPPLIERS


def group_orders(rows):

    orders = {}

    for row in rows:
        key = ("po", row.po_number.strip()) if row.po_number else ("row", row.id)
        orders.setdefault(key, []).append(row)

    return list(orders.values())


def order_status(lines):


    if any(line.purchase is None for line in lines):
        return STATUS_PENDING

    if any(line.required_d is not None and line.required_d < line.purchase
           for line in lines):
        return STATUS_DELAYED

    return STATUS_COMPLETED


def order_value(lines):
    return sum((_amount(line) for line in lines), Decimal("0"))


def line_days_late(line):

    if line.purchase is None or line.required_d is None:
        return None
    days = (line.purchase - line.required_d).days
    return days if days > 0 else None


def order_days_late(lines):


    late = [d for d in (line_days_late(line) for line in lines) if d is not None]
    return (sum(late) / len(late)) if late else None


def purchase_population(branch_filtered=False):


    from app.dashboard.purchases.helpers import EXCLUDED_BRANCHES
    return {
        "in_house": "included" if branch_filtered else "excluded",
        "in_house_suppliers": sorted(IN_HOUSE_SUPPLIERS),
        "non_suppliers": sorted(NON_SUPPLIERS),
        "excluded_branches": list(EXCLUDED_BRANCHES),
    }


def purchase_totals(rows, orders, branch_filtered=False):


    return {
        "value": total_value(rows, branch_filtered),
        "orders": len(orders),
    }


def value_by_branch(rows, orders):


    per = {}
    unstated = {"value": Decimal("0"), "orders": set()}

    for row in rows:
        name = row.branch
        cell = per.setdefault(name, {"value": Decimal("0"),
                                     "orders": set()}) if name else unstated
        cell["value"] += _amount(row)


    shared = 0
    for lines in orders:
        branches = {line.branch for line in lines}
        if len({b for b in branches if b}) > 1:
            shared += 1
        key = ("po", lines[0].po_number.strip()) if lines[0].po_number else ("row", lines[0].id)
        for branch in branches:
            cell = per.get(branch) if branch else unstated
            if cell is not None:
                cell["orders"].add(key)

    total = sum((cell["value"] for cell in per.values()), Decimal("0")) + unstated["value"]

    def shape(name, cell):
        return {
            "branch": name,
            "value": cell["value"],
            "value_pct": _ratio(cell["value"], total),
            "orders": len(cell["orders"]),
        }

    return {
        "rows": sorted((shape(name, cell) for name, cell in per.items()),
                       key=lambda r: -r["value"]),
        "unstated": shape(None, unstated) if unstated["orders"] else None,
        
        
        "shared_orders": shared,
    }


def _ratio(part, whole, places=1):

    if not whole:
        return None
    return round(float(part) / float(whole) * 100, places)


def unit_price(line):


    amount = float(line.amount) if line.amount is not None else None
    price = float(line.unit_price) if line.unit_price is not None else None
    qty = float(line.qty) if line.qty is not None else None
    weight = float(line.weight) if line.weight is not None else None
    if amount is None or price is None:
        return None, None


    if qty and abs(price * qty - amount) < 1:
        base = qty
    elif weight and abs(price * weight - amount) < 1:
        base = weight
    else:
        return None, None
    return amount / base, base


def _line_month(line, date_field):


    primary = "po_date" if date_field == "po_date" else "purchase"
    other = "purchase" if primary == "po_date" else "po_date"
    when = getattr(line, primary, None) or getattr(line, other, None)
    return f"{when.year:04d}-{when.month:02d}" if when else None


def _series_key(name, prefix="b_"):


    return prefix + "".join(c if c.isalnum() else "_" for c in str(name))


OVERALL_KEY = "all_branches"


def value_by_branch_month(rows, orders, date_field=None):


    value = defaultdict(lambda: defaultdict(Decimal))
    order_keys = defaultdict(lambda: defaultdict(set))
    months = set()
    undated = 0

    for line in rows:
        month = _line_month(line, date_field)
        if month is None:
            undated += 1
            continue
        months.add(month)
        for who in (line.branch, OVERALL_KEY):
            value[who][month] += _amount(line)


    for group in orders:
        key = ("po", group[0].po_number.strip()) if group[0].po_number else ("row", group[0].id)
        for line in group:
            month = _line_month(line, date_field)
            if month is None:
                continue
            order_keys[line.branch][month].add(key)
            order_keys[OVERALL_KEY][month].add(key)

    months = sorted(months)
    names = sorted((b for b in value if b != OVERALL_KEY),
                   key=lambda b: -sum(value[b].values()))

    def series(name, overall):
        own = value[name]
        return {
            "branch": "All branches" if overall else name,
            "key": OVERALL_KEY if overall else _series_key(name),
            "overall": overall,
            "value": sum(own.values()),
            "orders": len({k for m in order_keys[name].values() for k in m}),


            "peak": max(own.values()) if own else Decimal("0"),
            
            "months": sum(1 for v in own.values() if v),
        }

    rows_out = []
    for month in months:
        row = {"month": month}
        for name in [OVERALL_KEY] + names:
            key = OVERALL_KEY if name == OVERALL_KEY else _series_key(name)


            if month in value[name]:
                row[key] = value[name][month]
                row[f"{key}_orders"] = len(order_keys[name][month])
        rows_out.append(row)

    return {
        "months": months,
        "series": ([series(OVERALL_KEY, True)]
                   + [series(name, False) for name in names]),
        "rows": rows_out,


        "undated_records": undated,
    }


CATEGORY_ITEMS_SHOWN = 25


def _item_identity(line):


    return {
        "item_code": line.item_code,
        "item": line.item_name,
        "specification": line.specification,
        "material": line.material,
        "standard": line.standard,
        "uom": line.uom,
    }


def _collect_items(rows):


    per = {}
    for line in rows:
        code = line.item_code
        if not code:
            continue
        cell = per.get(code)
        if cell is None:
            cell = per[code] = {**_item_identity(line), "quantity": Decimal("0"),
                                "value": Decimal("0"),
                                "orders": set(), "suppliers": set()}


        for field in ("item", "specification", "material", "standard", "uom"):
            if not cell[field]:
                cell[field] = getattr(line, field if field != "item" else "item_name", None)
        cell["quantity"] += line.qty if line.qty is not None else Decimal("0")
        cell["value"] += _amount(line)
        cell["orders"].add(("po", line.po_number.strip()) if line.po_number
                           else ("row", line.id))
        if is_real_supplier(line.supplier):
            cell["suppliers"].add(line.supplier)
    return per


def top_item(rows):


    per = _collect_items(rows)
    if not per:
        return None

    total_value = sum((cell["value"] for cell in per.values()), Decimal("0"))
    code = max(per, key=lambda c: (per[c]["quantity"], per[c]["value"]))
    cell = per[code]

    return {
        **{k: cell[k] for k in ("item_code", "item", "specification",
                                "material", "standard", "uom")},
        "quantity": cell["quantity"],
        "value": cell["value"],
        "value_pct": _ratio(cell["value"], total_value),
        "orders": len(cell["orders"]),
        "suppliers": len(cell["suppliers"]),
        
        
        "items_in_period": len(per),
        
        
        "top_by_value": _top_by_value(per),
    }


def _top_by_value(per):

    if not per:
        return None
    code = max(per, key=lambda c: per[c]["value"])
    cell = per[code]
    return {"item_code": code, "item": cell["item"],
            "value": cell["value"], "quantity": cell["quantity"]}


def top_item_by_month(rows, date_field=None):


    per = defaultdict(lambda: defaultdict(lambda: {"quantity": Decimal("0"),
                                                   "value": Decimal("0"),
                                                   "orders": set()}))
    identity = {}
    for line in rows:
        code = line.item_code
        month = _line_month(line, date_field)
        if not code or month is None:
            continue
        cell = per[month][code]
        cell["quantity"] += line.qty if line.qty is not None else Decimal("0")
        cell["value"] += _amount(line)
        cell["orders"].add(("po", line.po_number.strip()) if line.po_number
                           else ("row", line.id))
        if code not in identity:
            identity[code] = _item_identity(line)

    out = []
    for month in sorted(per):
        items = per[month]
        code = max(items, key=lambda c: (items[c]["quantity"], items[c]["value"]))
        out.append({
            "month": month,
            **identity[code],
            "quantity": items[code]["quantity"],
            "value": items[code]["value"],
            "orders": len(items[code]["orders"]),
            
            
            "items": len(items),
        })


    return {
        "rows": out,
        "units": sorted({r["uom"] for r in out if r["uom"]}),
        "items": len({r["item_code"] for r in out}),
    }


def _priceable(line, date_field):


    if not _amount(line):
        return None
    price, base = unit_price(line)
    if price is None or not base:
        return None
    month = _line_month(line, date_field)
    if month is None:
        return None
    qty = float(line.qty) if line.qty is not None else 0.0
    kind = "quantity" if (qty and abs(base - qty) < 0.001) else "weight"
    key = ("po", line.po_number.strip()) if line.po_number else ("row", line.id)
    return month, kind, _amount(line), base, key, (line.supplier or "").strip()


def item_price_series(rows, item_code, date_field=None, month=None):


    lines = [l for l in rows if l.item_code == item_code]
    if not lines:
        return None

    identity = {}
    for line in lines:
        for field, value in _item_identity(line).items():
            if not identity.get(field):
                identity[field] = value

    all_orders, quantity, value = set(), Decimal("0"), Decimal("0")
    for line in lines:
        all_orders.add(("po", line.po_number.strip()) if line.po_number
                       else ("row", line.id))
        quantity += line.qty if line.qty is not None else Decimal("0")
        value += _amount(line)

    priced = [(r, l) for l, r in ((l, _priceable(l, date_field)) for l in lines)
              if r]
    counts = defaultdict(int)
    for r, _l in priced:
        counts[r[1]] += 1
    basis = max(counts, key=counts.get) if counts else None
    used = [r for r, _l in priced if r[1] == basis]
    used_lines = [l for r, l in priced if r[1] == basis]

    
    months = defaultdict(lambda: [Decimal("0"), 0.0, set()])
    by_month_supplier = defaultdict(
        lambda: defaultdict(lambda: [Decimal("0"), 0.0, set()]))


    overall = defaultdict(lambda: [Decimal("0"), 0.0, set(), set()])
    
    
    orders_in_month = defaultdict(lambda: [Decimal("0"), 0.0, None])

    for row, line in zip(used, used_lines):
        month_of, _kind, amount, base, key, supplier = row
        name = supplier or "(not recorded)"
        for cell in (months[month_of], by_month_supplier[month_of][name]):
            cell[0] += amount
            cell[1] += base
            cell[2].add(key)
        if month is None or month_of == month:
            own = overall[name]
            own[0] += amount
            own[1] += base
            own[2].add(key)
            own[3].add(month_of)
        if month is not None and month_of == month:
            cell = orders_in_month[(key, name)]
            cell[0] += amount
            cell[1] += base
            when = getattr(line, "purchase", None) or getattr(line, "po_date", None)
            if when and (cell[2] is None or when > cell[2]):
                cell[2] = when

    def rate(cell):
        return round(float(cell[0]) / cell[1], 4) if cell[1] else None

    points = []


    for each, cell in sorted(months.items()):
        if not cell[1]:
            continue
        sellers = sorted(
            ({"supplier": name,
              "price": rate(c),
              "spend": c[0],
              "orders": len(c[2])}
             for name, c in by_month_supplier[each].items()),
            key=lambda r: -r["spend"])
        points.append({
            "month": each,
            "price": rate(cell),


            "orders": len(cell[2]),
            "suppliers": sellers,
        })

    purchases = sorted(
        ({"order": key[1] if key[0] == "po" else None,
          "supplier": name,
          "date": cell[2],
          "price": rate(cell),
          "spend": cell[0],
          "base": round(cell[1], 3)}
         for (key, name), cell in orders_in_month.items()),
        key=lambda r: (r["date"] or date.min, -r["spend"]))


    prices = ([p["price"] for p in purchases if p["price"] is not None]
              if month is not None
              else [p["price"] for p in points if p["price"] is not None])
    sellers = sorted(
        ({"supplier": name,
          "price": rate(c),
          "spend": c[0],
          "orders": len(c[2]),
          "months": len(c[3])}
         for name, c in overall.items()),
        key=lambda r: -r["spend"])


    rated = [s for s in sellers if s["price"] is not None]
    spread = None
    if len(rated) > 1:
        low = min(rated, key=lambda s: s["price"])
        high = max(rated, key=lambda s: s["price"])
        spread = {
            "cheapest": low["supplier"], "cheapest_price": low["price"],
            "dearest": high["supplier"], "dearest_price": high["price"],
            "ratio": round(high["price"] / low["price"], 2) if low["price"] else None,
        }

    scoped = [r for r in used if month is None or r[0] == month]

    return {
        **identity,
        "quantity": quantity,
        "value": value,
        
        
        "scope_month": month,
        
        "purchases": purchases,
        
        
        "basis": basis,
        "points": points,
        "suppliers": sellers,
        "spread": spread,
        "low": min(prices) if prices else None,
        "high": max(prices) if prices else None,
        "latest": points[-1]["price"] if points else None,
        "months": len(points),
        "orders_used": len({k for _m, _k, _a, _b, k, _s in scoped}),


        "orders_excluded": (
            len(all_orders - {k for _m, _k, _a, _b, k, _s in used})
            if month is None else


            len({("po", l.po_number.strip()) if l.po_number else ("row", l.id)
                 for l in lines if _line_month(l, date_field) == month}
                - {k for _m, _k, _a, _b, k, _s in scoped})),
    }


def category_month_items(rows, category, month=None, date_field=None):


    per = defaultdict(lambda: {"spend": Decimal("0"), "quantity": Decimal("0"),
                               "orders": set(), "suppliers": set(),
                               "identity": {}})
    for line in rows:
        if _line_category(line) != category:
            continue
        if month is not None and _line_month(line, date_field) != month:
            continue
        if not line.item_code:
            continue
        cell = per[line.item_code]
        for field, value in _item_identity(line).items():
            if not cell["identity"].get(field):
                cell["identity"][field] = value
        cell["spend"] += _amount(line)
        cell["quantity"] += line.qty if line.qty is not None else Decimal("0")
        cell["orders"].add(("po", line.po_number.strip()) if line.po_number
                           else ("row", line.id))
        if line.supplier and line.supplier.strip():
            cell["suppliers"].add(line.supplier.strip())

    total = sum((c["spend"] for c in per.values()), Decimal("0"))
    return sorted(
        ({**cell["identity"],
          "spend": cell["spend"],
          "spend_pct": _ratio(cell["spend"], total),
          "quantity": cell["quantity"],
          "orders": len(cell["orders"]),
          "suppliers": len(cell["suppliers"])}
         for cell in per.values()),
        key=lambda r: -r["spend"])


CATEGORY_PANELS_DEFAULT = 6


OVERALL_CATEGORY_KEY = "all_categories"


UNCATEGORISED = "(not recorded)"


def _line_category(line):
    return (line.item.category if line.item and line.item.category
            else UNCATEGORISED)


def value_by_category_month(rows, orders, date_field=None,
                            shown=CATEGORY_PANELS_DEFAULT):


    value = defaultdict(lambda: defaultdict(Decimal))
    order_keys = defaultdict(lambda: defaultdict(set))
    months = set()
    undated = 0
    uncategorised = 0

    for line in rows:
        category = _line_category(line)
        if category == UNCATEGORISED:
            uncategorised += 1
        month = _line_month(line, date_field)
        if month is None:
            undated += 1
            continue
        months.add(month)
        for who in (category, OVERALL_CATEGORY_KEY):
            value[who][month] += _amount(line)


    for group in orders:
        key = (("po", group[0].po_number.strip()) if group[0].po_number
               else ("row", group[0].id))
        for line in group:
            month = _line_month(line, date_field)
            if month is None:
                continue
            order_keys[_line_category(line)][month].add(key)
            order_keys[OVERALL_CATEGORY_KEY][month].add(key)

    months = sorted(months)
    names = sorted((c for c in value if c != OVERALL_CATEGORY_KEY),
                   key=lambda c: -sum(value[c].values()))

    def series(name, overall, rank):
        own = value[name]
        return {
            "category": "All categories" if overall else name,
            "key": (OVERALL_CATEGORY_KEY if overall
                    else _series_key(name, "c_")),
            "overall": overall,


            "rank": rank,
            "value": sum(own.values()),
            "orders": len({k for m in order_keys[name].values() for k in m}),
            "peak": max(own.values()) if own else Decimal("0"),
            "months": sum(1 for v in own.values() if v),
        }

    rows_out = []
    for month in months:
        row = {"month": month}
        for name in [OVERALL_CATEGORY_KEY] + names:
            key = (OVERALL_CATEGORY_KEY if name == OVERALL_CATEGORY_KEY
                   else _series_key(name, "c_"))


            if month in value[name]:
                row[key] = value[name][month]
                row[f"{key}_orders"] = len(order_keys[name][month])
        rows_out.append(row)

    return {
        "months": months,
        "series": ([series(OVERALL_CATEGORY_KEY, True, 0)]
                   + [series(name, False, i + 1)
                      for i, name in enumerate(names)]),
        "rows": rows_out,
        
        
        "shown": shown,
        "categories": len(names),


        "uncategorised_records": uncategorised,
        "undated_records": undated,
    }


def category_month_suppliers(rows, category, month=None, date_field=None):


    per = defaultdict(lambda: {"spend": Decimal("0"), "orders": set()})
    total = Decimal("0")

    for line in rows:
        if _line_category(line) != category:
            continue
        if month is not None and _line_month(line, date_field) != month:
            continue
        name = (line.supplier or "").strip() or "(not recorded)"
        cell = per[name]
        cell["spend"] += _amount(line)
        cell["orders"].add(("po", line.po_number.strip()) if line.po_number
                           else ("row", line.id))
        total += _amount(line)

    return sorted(
        ({"supplier": name,
          "spend": cell["spend"],


          "spend_pct": _ratio(cell["spend"], total),
          "orders": len(cell["orders"])}
         for name, cell in per.items()),
        key=lambda r: -r["spend"])
