from app.dashboard.kpis.logistics import bands
from app.dashboard.kpis.logistics import calculations as calc
from app.dashboard.kpis.logistics import insights

TABS = [


    ("shipments", "Shipments"),
    ("packing", "Packing"),
    ("transport", "Transport"),
]


BUILT = {"shipments", "transport", "packing"}


def _transport(raw):
    trips, shipments, bills = raw["trips"], raw["shipments"], raw["bills"]

    block = {
        "t01_cost_per_kg": calc.t01_cost_per_kg(trips),
        "t02_savings": calc.t02_savings(trips),
        "t03_extra_charges": calc.t03_extra_charges(shipments),
        "t04_concentration": calc.t04_concentration(trips),
        "t07_placement": calc.t07_placement(trips),
        "t08_cutoff": calc.t08_cutoff_compliance(shipments),
        "t12_bill_compliance": calc.t12_bill_compliance(trips),
        "t14_payment_cycle": calc.t14_payment_cycle(bills, today=raw["today"]),
        "trips": len(trips),
        "shipments": len(shipments),
    }


    bands.attach("transport", block)
    block["insights"] = insights.transport(block)
    return block


def _packing(raw):


    batches, lines = raw["packing_batches"], raw["packing_lines"]

    block = {
        "p01_rfd_adherence": calc.p01_rfd_adherence(lines),
        "p02_material_readiness": calc.p02_material_readiness(lines),
        "p04_on_time_packing": calc.p04_on_time_packing(lines),
        "p05_backlog": calc.p05_backlog(raw["packing_open"], raw["today"]),
        "p06_throughput": calc.p06_throughput(lines),
        "p07_tare_ratio": calc.p07_tare_ratio(lines),
        "p08_pack_to_gate": calc.p08_pack_to_gate(lines),
        "p09_cost_per_package": calc.p09_cost_per_package(batches),
        "batches": len(batches),
        "lines": len(lines),
    }


    bands.attach("packing", block)
    block["insights"] = insights.packing(block)
    return block


def _shipments(raw):


    shipments = raw["shipment_scope"]

    block = {
        "e01_hub_dwell": calc.e01_hub_dwell(shipments),
        "e02_cutoff": calc.e02_cutoff_compliance(shipments),
        "e03_port_in_to_sail": calc.e03_port_in_to_sail(shipments),
        "e08_docs_lead": calc.e08_docs_lead(shipments),
        "e04_transit": calc.e04_transit_time(shipments),
        "e05_arrival_adherence": calc.e05_arrival_adherence(shipments),
        "e06_cycle": calc.e06_export_cycle(shipments),
        "e09_throughput": calc.e09_throughput(shipments),
        "shipments": len(shipments),


        "scope": raw["filters"]["shipment_scope"],
        "scope_counts": raw["shipment_scope_counts"],
    }


    bands.attach("shipments", block)
    block["insights"] = insights.shipments(block)
    return block


def assemble(raw):
    return {
        "period": raw["period"],
        "coverage": raw["coverage"],
        "filters": raw["filters"],
        "options": raw["options"],
        "packing_coverage": raw["packing_coverage"],
        "shipments_coverage": raw["shipments_coverage"],
        "tabs": [{"key": k, "label": l, "built": k in BUILT} for k, l in TABS],
        "shipments": _shipments(raw),
        "transport": _transport(raw),
        "packing": _packing(raw),
    }
