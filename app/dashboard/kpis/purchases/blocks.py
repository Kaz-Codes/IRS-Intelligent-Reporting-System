from app.dashboard.kpis.purchases import bands
from app.dashboard.kpis.purchases import insights
from app.dashboard.kpis.purchases import calculations as calc
from app.dashboard.purchases import calculations as purchases_calc


def _delivery(raw):


    orders = raw["orders"]

    block = {
        "p01_on_time": calc.p01_on_time(orders),
        "p02_on_time_value": calc.p02_on_time_value(orders),
        "p04_cycle_time": calc.p04_cycle_time(orders),
        "orders": len(orders),


        "branch_order": calc.branch_order(orders),
    }


    bands.attach("delivery", block)


    block["insights"] = insights.purchases(block)
    return block


def _cost(raw):


    lines = raw["price_lines"]

    block = {
        "p05_price_variance": calc.p05_price_variance(lines),
        "p06_supplier_spread": calc.p06_supplier_spread(lines),
    }
    bands.attach("cost", block)
    block["insights"] = insights.cost_block(block)
    return block


def _supplier_base(raw):


    lines = raw["spend_lines"]

    block = {
        "p08_concentration": calc.p08_supplier_concentration(lines),
        "p09_single_source": calc.p09_single_source(lines),
    }
    bands.attach("supplier_base", block)
    block["insights"] = insights.supplier_block(block)
    return block


def _process(raw):


    block = {
        "p11_buyer_load": calc.p11_buyer_load(raw["orders"]),
        "p12_payment_mode": calc.p12_payment_mode(raw["spend_lines"]),
        "orders": len(raw["orders"]),
    }
    bands.attach("process", block)
    block["insights"] = insights.process_block(block)
    return block


def population_note(population):

    in_house = ", ".join(population["in_house_suppliers"])
    if population["in_house"] == "excluded":
        house = (f"Purchases from in-house suppliers ({in_house}) are left out, "
                 "because group-wide they are money the group paid itself; choose "
                 "a branch to include them.")
    else:
        house = (f"With branches chosen, purchases from in-house suppliers "
                 f"({in_house}) are included.")
    return (f"{house} 'Import (HQ1)' is not a supplier and is never counted, and "
            f"the branches {' and '.join(population['excluded_branches'])} are "
            "outside the purchases scope.")


def assemble(raw):
    population = purchases_calc.purchase_population(bool(raw["filters"].get("branch")))
    return {
        "period": raw["period"],
        "coverage": raw["coverage"],
        "filters": raw["filters"],
        "population": population,


        "notes": {
            "population": population_note(population),
            "units": (
                "Every count on this page is a PURCHASE ORDER — a PO with "
                "five lines is one thing the business placed and chased, and "
                "it is late if any of its lines arrived after the date it was "
                "required. Line counts were removed from every tile, chart "
                "and hover. Two figures are counted in their own unit "
                "because nothing else would mean anything: price variance "
                "and supplier spread are compared per ITEM-YEAR, since a "
                "price belongs to an item and an order carries several at "
                "several prices, and single-source exposure counts ITEM "
                "CODES. Each of those says so on its own basis line."
            ),
            "targets": (
                "Every target here is PROPOSED and none has been set by the "
                "business. Unlike the trucking, packing and shipment "
                "frameworks, this one arrived without agreed bars, so these "
                "are drawn from common practice and from what the book "
                "currently does. Treat a red tile as a conversation, not a "
                "verdict. Price variance in particular is measured against "
                "each item's own median because the sheet carries no quoted, "
                "budgeted or standard price — it is not a purchase price "
                "variance and should not be read as one."
            ),
        },
        "delivery": _delivery(raw),
        "cost": _cost(raw),
        "supplier_base": _supplier_base(raw),
        "process": _process(raw),
    }
