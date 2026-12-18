from app.dashboard.purchases.calculations import derive_status as purchase_status
from app.dashboard.inventory.calculations import (
    derive_stock_status, derive_reorder_status,
)
from app.dashboard.logistics.calculations import (
    total_logistics_cost, cost_per_kg, shipment_stage,
)
from app.reports.helpers import reorder_levels_for
from app.imports.demand_dates import line_required_date, line_requisition_date
from app.imports.order_view import (
    line_category, line_hs_code, line_item_code,
    line_item_master, line_item_name, line_job_number,
    line_mo_number, line_reference_number, line_requisition_type,
    line_effective_unit_price, line_unit_price, line_uom, order_branch_name,
    order_currency, order_exchange_rate, order_incoterm,
    order_origin, order_payment_instrument, reference_label,
    order_supplier_name, order_type,
)


ROW_KEYS = [
    "type", "ref", "item", "supplier", "branch", "category", "status",
    "value", "date",
    
    "po_number", "bill_no", "dc_no", "mop", "sourcing_officer", "quantity",
    "required_date", "ppc_store", "item_code", "specification", "po_date",
    
    "country", "mode_of_shipment", "hs_code", "unit_of_measurement",
    "unit_price", "batch_no", "requisition_type", "reference_number",
    "job_number", "mo_number", "elc", "alc", "eta_works",
    
    "clearing_agent", "loading_port", "delivery_port", "incoterm",
    "currency", "consignment_type", "works", "etd", "gd_number",
    "gd_filing_date", "gate_out_date", "exchange_rate", "payment_instrument",
    "gross_weight",
    
    "specs", "stock_qty", "hold_qty", "reorder_level", "reorder_status", "rank",
    
    "unit_weight", "net_weight", "first_rfd_date", "actual_rfd_date",
    
    
    "customer", "pod", "stage", "shipping_line", "cost_per_kg",
    "order_type", "department", "shipment_mode", "origin_city",
    "origin_province", "batch_label", "pol", "booking_no",
    "etd_sailing_date", "cro_arrival_date", "actual_arrival_date",
    "packing_cost", "transportation_charges", "container_detention",
    "insurance", "trucking_lhr_to_khi", "fumigation_cost", "lashing",
    "hub_charges", "hub_container_movement", "custom_clearance_charges",
    "port_charges", "dhl_charges", "sea_air_freight", "fob_charges",
    "lolo_yard_charges", "dump_at_yard", "dumping_freight", "weighment_charges", "loading_unloading_charges", "port_return_charges", "port_storage_charges",
]


def _base(report_type):
    row = {key: None for key in ROW_KEYS}
    row["type"] = report_type
    return row


def _line_value_pkr(ci, c):


    rate = order_exchange_rate(c)
    if ci.quantity is None or line_effective_unit_price(ci) is None or rate is None:
        return None
    return ci.quantity * line_effective_unit_price(ci) * rate


def _serialize_purchase(p):
    row = _base("purchases")
    row.update({
        "ref": p.ref_no,
        "item": p.item_name,
        "item_code": p.item_code,
        "specification": p.specification,
        "supplier": p.supplier,
        "branch": p.branch,
        "category": p.item.category if p.item else None,
        "status": purchase_status(p.purchase, p.required_d),
        "value": p.amount,
        "date": p.purchase,
        "po_number": p.po_number,
        "po_date": p.po_date,
        "bill_no": p.bill_no,
        "dc_no": p.dc_no,
        "mop": p.mop,
        "sourcing_officer": p.sourcing_o,
        "quantity": p.qty,
        "required_date": p.required_d,
        "ppc_store": p.ppc_store,
    })
    return row


def _serialize_import(ci):


    c = ci.consignment
    row = _base("imports")
    row.update({
        
        
        "ref": reference_label(c),
        "item": line_item_name(ci),
        "item_code": line_item_code(ci),
        "supplier": order_supplier_name(c),
        "branch": order_branch_name(c),
        "category": line_category(ci) if line_item_master(ci) else None,
        "status": c.current_status,
        "value": _line_value_pkr(ci, c),


        "date": line_requisition_date(ci),
        "required_date": line_required_date(ci),
        "country": order_origin(c),
        "mode_of_shipment": c.mode_of_shipment,
        "hs_code": line_hs_code(ci),
        "quantity": ci.quantity,
        "unit_of_measurement": line_uom(ci),
        "unit_price": line_unit_price(ci),
        "batch_no": ci.batch_no,
        "requisition_type": line_requisition_type(ci),
        "reference_number": line_reference_number(ci),
        "job_number": line_job_number(ci),
        "mo_number": line_mo_number(ci),
        "elc": ci.elc,
        "alc": ci.alc,


        "eta_works": ci.eta_works or c.eta_works,
        "clearing_agent": c.clearing_agent.name if c.clearing_agent else None,
        "loading_port": c.loading_port.name if c.loading_port else None,
        "delivery_port": c.delivery_port.name if c.delivery_port else None,
        "incoterm": order_incoterm(c),
        "currency": order_currency(c),
        "consignment_type": order_type(c),
        
        "works": order_branch_name(c),
        "po_date": c.po_date,
        "etd": c.etd,
        "gd_number": c.gd_number,
        "gd_filing_date": c.gd_filing_date,
        "gate_out_date": c.gate_out_date,
        "exchange_rate": order_exchange_rate(c),
        "payment_instrument": order_payment_instrument(c),
        "gross_weight": ci.gross_weight,
    })
    return row


def _serialize_inventory(s, reorder_levels):
    item = s.item
    key = (s.item_code, s.branch)
    reorder_level = reorder_levels.get(key)
    if reorder_level is None:
        reorder_level = s.reorder_level

    row = _base("inventory")
    row.update({
        "ref": s.item_code,
        "item": s.item_name,
        "branch": s.branch,
        "category": item.category if item else None,
        "specs": item.default_specification if item else None,
        "status": derive_stock_status(s.available_qty, reorder_level),
        "value": s.available_qty,
        "stock_qty": s.stock_qty,
        "hold_qty": s.hold_qty,
        "reorder_level": reorder_level,
        "reorder_status": derive_reorder_status(s.available_qty, reorder_level),
        "rank": s.rank,
    })
    return row


def _serialize_logistics(li, o):


    job = li.job
    group = job.order_group
    row = _base("logistics")
    row.update({
        "ref": group.mo_no,
        "item": li.item_name,
        "job_number": job.job_no,
        "quantity": li.quantity,
        "unit_weight": li.unit_weight,
        "net_weight": li.net_weight,


        "first_rfd_date": o.first_rfd_date,
        "actual_rfd_date": o.actual_rfd_date,
        "customer": group.customer_name,
        "country": group.origin_country,
        "origin_city": group.origin_city,
        "origin_province": group.origin_province,
        "order_type": group.order_type,
        "department": group.department,
        "shipment_mode": group.shipment_mode,
        "batch_label": o.batch_label,
        "incoterm": group.incoterm,
        "pol": o.pol,
        "pod": o.pod,
        "shipping_line": o.shipping_line,
        "clearing_agent": o.clearing_agent,
        "booking_no": o.booking_no,
        "status": o.current_status,
        "stage": shipment_stage(o),
        "value": total_logistics_cost(o),
        "cost_per_kg": cost_per_kg(o),
        "date": o.port_in_date,
        "etd_sailing_date": o.etd_sailing_date,
        "cro_arrival_date": o.cro_arrival_date,
        "actual_arrival_date": o.actual_arrival_date,
        "gate_out_date": o.gate_out_date,
        "packing_cost": o.packing_cost,
        "transportation_charges": o.transportation_charges,
        "container_detention": o.container_detention,
        "insurance": o.insurance,
        "trucking_lhr_to_khi": o.trucking_lhr_to_khi,
        "fumigation_cost": o.fumigation_cost,
        "lashing": o.lashing,
        "hub_charges": o.hub_charges,
        "hub_container_movement": o.hub_container_movement,
        "custom_clearance_charges": o.custom_clearance_charges,
        "port_charges": o.port_charges,
        "dhl_charges": o.dhl_charges,
        "sea_air_freight": o.sea_air_freight,
        "fob_charges": o.fob_charges,
        "lolo_yard_charges": o.lolo_yard_charges,
        "dump_at_yard": o.dump_at_yard,
        "dumping_freight": o.dumping_freight,
        "weighment_charges": o.weighment_charges,
        "loading_unloading_charges": o.loading_unloading_charges,
        "port_return_charges": o.port_return_charges,
        "port_storage_charges": o.port_storage_charges,
    })
    return row


def serialize_rows(db, report_type, objs):
    if report_type == "purchases":
        return [_serialize_purchase(o) for o in objs]
    if report_type == "imports":
        return [_serialize_import(o) for o in objs]
    if report_type == "logistics":
        return [_serialize_logistics(li, o) for li, o in objs]
    if report_type == "inventory":
        reorder_levels = reorder_levels_for(db, [o.item_code for o in objs])
        return [_serialize_inventory(o, reorder_levels) for o in objs]
    return []


def serialize_saved(saved):
    return {
        "id": saved.id,
        "name": saved.name,
        "types": saved.types or [],
        "columns": saved.columns or [],
        "filters": saved.filters or {},
        "created_by": saved.created_by.username if saved.created_by else None,
        "created_by_id": saved.created_by_id,
        "created_at": saved.created_at,
        "updated_at": saved.updated_at,
    }
