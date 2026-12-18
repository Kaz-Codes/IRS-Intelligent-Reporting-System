from datetime import date

from app.dashboard.purchases import calculations as purchases_calc


from app.dashboard.purchases.calculations import unit_price
from app.dashboard.purchases import helpers as purchases_helpers
from app.dashboard.period import PURCHASES_DATE_DEFAULT, resolve_period, serialize_period


def _leg(start, end):


    if start is None or end is None:
        return None
    days = (end - start).days
    return days if days >= 0 else None


def _price_record(line):

    unit, base = unit_price(line)
    date_ = line.po_date or line.purchase or line.ppc_store
    return {
        "item_code": line.item_code,
        "item_name": line.item_name,


        "category": line.item.category if line.item else None,
        "supplier": line.supplier,
        "branch": line.branch,
        "uom": line.uom,
        "year": date_.year if date_ else None,
        "unit_price": unit,
        "base": base,
        "amount": float(line.amount) if line.amount is not None else None,
    }


def _spend_record(line):


    return {
        "supplier": (line.supplier
                     if purchases_calc.is_real_supplier(line.supplier) else None),
        "item_code": line.item_code,
        "item_name": line.item_name,


        "order_key": ("po", line.po_number.strip()) if line.po_number else ("row", line.id),
        "mop": line.mop,
        "branch": line.branch,
        "amount": float(line.amount) if line.amount is not None else 0.0,


        "status": purchases_calc.derive_status(line.purchase, line.required_d),
    }


def _order_record(lines):


    ppc = [l.ppc_store for l in lines if l.ppc_store]
    po = [l.po_date for l in lines if l.po_date]
    purchased = [l.purchase for l in lines if l.purchase]

    demand_date = min(ppc) if ppc else None
    po_date = min(po) if po else None
    
    
    received = max(purchased) if purchased and len(purchased) == len(lines) else None

    internal = _leg(demand_date, po_date)
    supplier = _leg(po_date, received)

    return {
        "po_number": lines[0].po_number,
        "status": purchases_calc.order_status(lines),
        "value": float(purchases_calc.order_value(lines)),
        "days_late": purchases_calc.order_days_late(lines),
        "demand_date": demand_date,
        "po_date": po_date,
        "received_date": received,
        
        
        "internal_days": internal,
        "supplier_days": supplier,
        "cycle_days": (internal + supplier
                       if internal is not None and supplier is not None else None),
        "branch": lines[0].branch,
        "sourcing_officer": lines[0].sourcing_o,


        "suppliers": sorted({l.supplier for l in lines
                             if purchases_calc.is_real_supplier(l.supplier)}),
    }


def gather(db, date_from=None, date_to=None, date_field=None,
           supplier=None, branch=None, sourcing_o=None,
           all_data=False, today=None):
    p_from, p_to, kind = resolve_period(date_from, date_to, all_data=all_data)


    today = today or date.today()


    field = date_field or PURCHASES_DATE_DEFAULT

    rows = purchases_helpers.fetch_filtered_consignments(
        db, supplier, branch, None, None, sourcing_o, None, None, None,
        p_from, p_to, field,
    )
    orders = purchases_calc.group_orders(rows)

    return {
        "period": serialize_period(p_from, p_to, kind),


        "coverage": purchases_helpers.source_coverage(db, p_from, p_to, field),
        "today": today,
        "date_field": field,
        "orders": [_order_record(lines) for lines in orders],


        "price_lines": [_price_record(line) for line in rows],


        "spend_lines": [_spend_record(line) for line in rows],
        "filters": {
            "date_field": field,
            "supplier": supplier or [],
            "branch": branch or [],
            "sourcing_o": sourcing_o or [],
            "all_data": bool(all_data),
        },
    }
