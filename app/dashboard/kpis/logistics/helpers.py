from datetime import date

from sqlalchemy import select

from app.dashboard.logistics import calculations as logistics_calc
from app.dashboard.logistics import helpers as logistics_helpers
from app.logistics import helpers as logistics_lib
from app.dashboard.period import resolve_period, serialize_period
from app.loading.schemas.transporter_ledger_schema import TransporterLedger
from app.trucking.models import TruckingInvoice


def _trip_record(job):


    vehicles = [v for v in job.vehicles if not v.is_deleted]

    gross = sum(float(v.gross_weight) for v in vehicles if v.gross_weight)
    actual = sum(float(v.actual_freight) for v in vehicles if v.actual_freight)


    comp_q = comp_a = 0.0
    for v in vehicles:
        q, a = logistics_calc.comparable_freight(v)
        if q and a:
            comp_q += float(q)
            comp_a += float(a)

    placement = None
    if job.execution_date and job.dispatch_note_date:
        placement = (job.execution_date - job.dispatch_note_date).days


    types = {v.vehicle_type for v in vehicles if v.vehicle_type}
    vehicle_type = types.pop() if len(types) == 1 else None

    return {
        "id": job.id,
        "reference": job.reference_no,
        "movement_type": job.movement_type,
        "transporter": job.transporter_name,
        "vehicle_type": vehicle_type,
        "execution_date": job.execution_date,
        "dispatch_note_date": job.dispatch_note_date,
        "placement_days": placement,
        "gross_weight": gross or None,
        "actual_freight": actual or None,
        "comparable_quoted": comp_q or None,
        "comparable_actual": comp_a or None,
        "vehicles": len(vehicles),
        "consignment_lines": job.consignment_lines,
        "bill_status": job.bill_builty_status,
        "payment_term": job.payment_term,


        "delivered": bool(vehicles) and all(
            (v.tracking_status or "") == "Delivered" for v in vehicles),
    }


def _shipment_record(order):


    return {
        "id": order.id,
        "status": order.current_status,
        
        "hub_arrival_date": order.hub_arrival_date,
        "port_in_date": order.port_in_date,
        "cut_off_date": order.cut_off_date,
        "cc_docs_date": order.cc_docs_date,
        "etd_sailing_date": order.etd_sailing_date,
        "cro_arrival_date": order.cro_arrival_date,
        "actual_arrival_date": order.actual_arrival_date,
        
        "hub_dwell_days": logistics_lib.hub_dwell_days(order),
        "port_in_to_sail_days": logistics_lib.port_in_to_sail_days(order),
        "docs_lead_days": logistics_lib.docs_lead_days(order),
        "transit_days": logistics_lib.transit_time_days(order),
        "arrival_delay_days": logistics_lib.arrival_delay_days(order),
        "cycle_days": logistics_lib.export_cycle_days(order),


        "gross_weight": float(logistics_calc.order_gross_weight(order)) or None,
        "packages": logistics_lib.total_package_count(
            [p for p in order.packages if not p.is_deleted]),
        
        "container_detention": order.container_detention,
        "port_return_charges": order.port_return_charges,
        "dumping_freight": order.dumping_freight,
        "trucking_lhr_to_khi": order.trucking_lhr_to_khi,
        "hub_container_movement": order.hub_container_movement,
    }


def _packing_line_record(package):


    batch = package.consignment
    return {
        "id": package.id,
        "batch_id": package.consignment_id,
        "packages": logistics_lib.package_count(package),
        "net_weight": (float(package.box_net_weight)
                       if package.box_net_weight is not None else None),
        "gross_weight": (float(package.box_gross_weight)
                         if package.box_gross_weight is not None else None),
        "packing_date": batch.packing_date,
        "target_packing_date": batch.target_packing_date,
        "actual_rfd_date": batch.actual_rfd_date,
        "first_rfd_date": batch.first_rfd_date,


        "packing_status": package.line_packing_status or batch.packing_status,
        "rfd_slip_days": logistics_lib.rfd_lateness_days(batch),
        "material_delay_days": logistics_lib.packing_material_mfg_delay_days(batch),
        "on_time_days": logistics_lib.on_time_packing_days(batch),
        "pack_to_gate_days": logistics_lib.pack_to_gate_days(batch),
    }


def _packing_batch_record(batch, packages):


    return {
        "id": batch.id,
        "packing_date": batch.packing_date,
        "target_packing_date": batch.target_packing_date,
        "actual_rfd_date": batch.actual_rfd_date,
        "first_rfd_date": batch.first_rfd_date,
        "packing_status": batch.packing_status,
        "packages": packages,
        "rfd_slip_days": logistics_lib.rfd_lateness_days(batch),
        "material_delay_days": logistics_lib.packing_material_mfg_delay_days(batch),
        "on_time_days": logistics_lib.on_time_packing_days(batch),
        "pack_to_gate_days": logistics_lib.pack_to_gate_days(batch),
        "packing_cost": (float(batch.packing_cost)
                         if batch.packing_cost is not None else None),
        "quoted_packing_cost": (float(batch.quoted_packing_cost)
                                if batch.quoted_packing_cost is not None else None),
    }


def _packing_batches(packages):

    counts, batches = {}, {}
    for package in packages:
        batch = package.consignment
        if batch is None:
            continue
        batches[batch.id] = batch
        counts[batch.id] = counts.get(batch.id, 0) + logistics_lib.package_count(package)
    return [_packing_batch_record(b, counts[b.id])
            for b in sorted(batches.values(), key=lambda b: b.id)]


def _bill_record(bill):

    return {
        "id": bill.id,
        "transporter": bill.transporter_name,
        "bill_submission": bill.bill_submission,
        "payment_date": bill.payment_date,
        "payment_status": bill.payment_status,
        "freight": float(bill.freight) if bill.freight is not None else None,
        "amount": float(bill.amount) if bill.amount is not None else None,
    }


def _invoice_record(invoice):


    return {
        "id": f"invoice-{invoice.id}",
        "transporter": None,
        "bill_submission": invoice.bill_submission,
        "payment_date": invoice.payment_date,
        "payment_status": invoice.payment_status,
        "freight": None,
        "amount": float(invoice.amount) if invoice.amount is not None else None,
    }


SCOPE_ALL = "all"
SCOPE_FOB = "fob"
SCOPE_OTHER = "other"
SHIPMENT_SCOPES = (SCOPE_ALL, SCOPE_FOB, SCOPE_OTHER)


def _is_fob(order):


    group = order.order_group
    return bool(group) and (group.incoterm or "").strip().upper() == "FOB"


def _in_scope(order, scope):


    if scope not in (SCOPE_FOB, SCOPE_OTHER):
        return True
    return _is_fob(order) if scope == SCOPE_FOB else not _is_fob(order)


def gather(db, date_from=None, date_to=None, movement_type=None,
           transporter=None, all_data=False, today=None,
           shipment_scope=None):
    p_from, p_to, kind = resolve_period(date_from, date_to, all_data=all_data)


    today = today or date.today()

    jobs = logistics_helpers.fetch_filtered_trucking(
        db, movement_type, None, None, transporter, None, None, None,
        p_from, p_to, None,
    )
    orders = logistics_helpers.fetch_filtered_orders(
        db, None, None, None, None, None, None, None, p_from, p_to, None,
    )


    scoped = [o for o in orders if _in_scope(o, shipment_scope)]


    packages = logistics_helpers.fetch_filtered_packages(
        db, None, None, None, None, None, None, None, None, p_from, p_to, None,
    )


    open_packages = logistics_helpers.fetch_packages(db)

    all_jobs = logistics_helpers.fetch_trucking(db)

    return {
        "period": serialize_period(p_from, p_to, kind),
        "coverage": logistics_helpers.transport_coverage(db, p_from, p_to, None),
        "trips": [_trip_record(j) for j in jobs],
        "shipments": [_shipment_record(o) for o in orders],
        "shipment_scope": [_shipment_record(o) for o in scoped],
        "packing_lines": [_packing_line_record(p) for p in packages],
        "packing_batches": _packing_batches(packages),
        
        
        "packing_open": [_packing_line_record(p) for p in open_packages],


        "packing_coverage": logistics_helpers.packing_coverage(
            db, p_from, p_to, None),


        "shipments_coverage": logistics_helpers.shipments_coverage(
            db, p_from, p_to, None, scope=shipment_scope),


        "bills": (
            [_bill_record(b) for b in
             db.execute(select(TransporterLedger)).scalars().all()]
            + [_invoice_record(i) for i in
               db.execute(select(TruckingInvoice).where(
                   TruckingInvoice.is_deleted.is_(False))).scalars().all()]
        ),
        "today": today,
        "filters": {
            "movement_type": movement_type or [],
            "transporter": transporter or [],
            "shipment_scope": (shipment_scope
                               if shipment_scope in SHIPMENT_SCOPES
                               else SCOPE_ALL),
        },


        "shipment_scope_counts": {
            SCOPE_ALL: len(orders),
            SCOPE_FOB: sum(1 for o in orders if _is_fob(o)),
            SCOPE_OTHER: sum(1 for o in orders if not _is_fob(o)),


            "unstated": sum(
                1 for o in orders
                if not (o.order_group and (o.order_group.incoterm or "").strip())
            ),
        },
        "options": {
            "movement_types": sorted({j.movement_type for j in all_jobs if j.movement_type}),
            "transporters": sorted({j.transporter_name for j in all_jobs if j.transporter_name}),
        },
    }
