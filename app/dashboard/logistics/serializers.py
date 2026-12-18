from app.dashboard.logistics.calculations import (
    destinations,
    shipments_kpis, cost_breakdown, total_logistics_cost,
    packing_kpis, packing_cost_kpis,
    package_gross_weight, packing_by_works, packing_cost_per_kg,
    packing_on_time_trend,
    transport_kpis, transport_status, TRANSPORT_STATUSES, freight_by_movement,
    MOVEMENT_INBOUND, MOVEMENT_OUTBOUND, MOVEMENT_INTRAFACTORY,
    trucking_monthly, trucking_savings_monthly, bilty_split,
    count_split,
    dispatch_kpis, dispatch_by_segment, container_type_usage, customer_delays,
    DELIVERED, PACKED, TRANSPORT_DELIVERED, TRANSPORT_IN_PROGRESS,
)
from app.enums import LogisticsStatus
from app.dashboard.logistics import references as refs


def serialize_shipments(orders, coverage=None, notes=None, undated=None,
                        batches_ever_by_group=None):
    return {
        "kpis": shipments_kpis(orders),


        "coverage": coverage,
        "data_notes": notes or [],
        "references": refs.shipment_sets(
            orders, DELIVERED, undated=undated,
            batches_ever_by_group=batches_ever_by_group),


        "status_split": count_split(orders, lambda o: o.current_status,
                                    order=[s.value for s in LogisticsStatus],


                                    amount_fn=total_logistics_cost),
        "destinations": destinations(orders),
        "cost_breakdown": cost_breakdown(orders),

        
        "dispatch_kpis": dispatch_kpis(orders),
        "dispatch_by_segment": dispatch_by_segment(orders),
        "container_type_usage": container_type_usage(orders),
        "customer_delays": customer_delays(orders),
    }


def _order_field(package, field):


    order = package.consignment
    return getattr(order.order_group, field) if order else None


def serialize_packing(packages, coverage=None, notes=None, packed_lines=None,
                      batches_ever_by_group=None):


    return {
        "kpis": packing_kpis(packages, packed_lines),
        "coverage": coverage,
        "data_notes": notes or [],
        "references": refs.packing_sets(
            packages, PACKED, batches_ever_by_group=batches_ever_by_group,
            packed_lines=packed_lines),
        
        "packing_cost_kpis": packing_cost_kpis(packages),
        
        "status_split": count_split(packages, lambda p: p.consignment.packing_status if p.consignment else None),
        "by_category": count_split(packages, lambda p: _order_field(p, "department"),
                                   amount_fn=package_gross_weight),
        "by_business_type": count_split(packages, lambda p: _order_field(p, "order_type"),
                                        amount_fn=package_gross_weight),
        
        
        "on_time_trend": packing_on_time_trend(packages),
        
        
        "by_works": packing_by_works(packages),
        "cost_per_kg_by_works": packing_cost_per_kg(packages),
    }


def serialize_transport(jobs, coverage=None, notes=None):
    return {
        "kpis": transport_kpis(jobs),
        "coverage": coverage,
        "data_notes": notes or [],
        "references": refs.transport_sets(
            jobs, transport_status, TRANSPORT_DELIVERED, TRANSPORT_IN_PROGRESS,
            inbound=MOVEMENT_INBOUND, outbound=MOVEMENT_OUTBOUND, intrafactory=MOVEMENT_INTRAFACTORY,
        ),
        "status_split": count_split(jobs, transport_status, order=TRANSPORT_STATUSES),
        "by_movement_type": count_split(jobs, lambda j: j.movement_type),
        "freight_by_movement": freight_by_movement(jobs),
        "by_transporter": count_split(jobs, lambda j: j.transporter_name)[:8],


        "by_payment_status": count_split(jobs, lambda j: j.payment_term or "Not stated"),
        
        
        "bilty_status": bilty_split(jobs),
        
        
        "by_month": trucking_monthly(jobs),
        
        
        "savings_by_month": trucking_savings_monthly(jobs),


    }
