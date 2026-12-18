import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.database import SessionLocal
from app.dashboard.whole import calculations as calc
from app.dashboard.whole.calculations import _num
from app.dashboard.whole import helpers
from app.dashboard.whole import references as refs
from app.dashboard.logistics import helpers as logistics_helpers
from app.dashboard.data_quality import coverage_note, note, collect, WARNING
from app.dashboard.period import serialize_period, resolve_period, ALL_DATA
from app.dashboard.period import serialize_period, resolve_period
from app.dashboard.inventory.helpers import (
    FACTORY_COLUMNS, STOCK_BRANCH_TO_FACTORY_CODE,
)


from app.dashboard.imports.calculations import (
    CLOSED_STATUS, in_process_rollup, population_from_lines, status_breakdown,
)

logger = logging.getLogger(__name__)


def serialize_imports(db, date_from, date_to, date_field, period_kind,
                      shafts_only=False):


    undated_rows, undated_value = helpers.imports_value_undated(db, date_field, shafts_only)

    
    all_consignments, all_shaft_lines = helpers.imports_live_rows(db, shafts_only)
    rollup = in_process_rollup(all_consignments, all_shaft_lines)
    by_status = status_breakdown(all_consignments, all_shaft_lines)


    period_lines = helpers.imports_window_lines(
        db, date_from, date_to, date_field, shafts_only)
    arrived = population_from_lines(period_lines)["arrived"]


    population = helpers.imports_population(db, date_from, date_to, date_field, shafts_only)
    delay = helpers.imports_delay(db, date_from, date_to, date_field, shafts_only)

    import_value = _num(rollup["value"]) + _num(arrived["value"])


    group_of = {c.id: c.batch_group_id for c in all_consignments}
    import_value_orders = len(
        {c.batch_group_id for c in rollup["consignments"]}
        | {group_of[r.consignment_id] for r in period_lines
           if r.current_status == CLOSED_STATUS and r.consignment_id in group_of}
    )

    dated, all_live = helpers.imports_date_coverage(db, date_field, shafts_only)

    field_label = "an ETA at works" if date_field != "required_date" else "a required date"

    notes = collect(
        coverage_note(
            dated, all_live, "live consignments", field_label,


            "Those consignments fall in no period at all, so they are missing "
            "from Arrived, Cancelled and Delayed. In Process and the status "
            "chart are all-time and count them.",
        ),
    )

    return {
        "period": serialize_period(date_from, date_to, period_kind),
        "date_field": date_field,
        
        
        "coverage": helpers.imports_coverage(db, date_from, date_to, date_field, shafts_only),
        "data_notes": notes,
        
        "shafts_only": shafts_only,
        
        "period_value": calc.imports_import_value(
            rollup, arrived, undated_rows, undated_value, date_field,
            orders=import_value_orders),


        "in_process": {
            "count": rollup["count"],
            "total": rollup["count"],
            "quantity": _num(rollup["quantity"]) if rollup["quantity"] is not None else None,
            "value": _num(rollup["value"]),
            "value_pct": calc.share(rollup["value"], import_value),
            "basis": "all_time",
        },
        
        
        "arrived": {
            "count": arrived["count"],
            "lines": arrived["lines"],
            "value": _num(arrived["value"]),
            "value_pct": calc.share(arrived["value"], import_value),
            "basis": "consignment ETA at works, arrived only",
        },
        
        "by_status": [
            {"status": r["status"], "count": r["count"],
             "quantity": _num(r["quantity"]) if r["quantity"] is not None else None,
             "value": _num(r["value"])}
            for r in by_status
        ],
        "cancelled": {
            **population["cancelled"],
            
            "value_pct": None,
        },
        "delayed": delay,
        "references": {
            "period_value": refs.imports_value_references(
                db, date_from, date_to, date_field, shafts_only),
            "in_process": refs.imports_in_process_references(
                db, date_from, date_to, date_field, shafts_only),
            "arrived": refs.imports_status_references(
                db, "arrived", date_from, date_to, date_field, shafts_only),
            "cancelled": refs.imports_status_references(
                db, "cancelled", date_from, date_to, date_field, shafts_only),
            "delayed": refs.imports_delayed_references(
                db, date_from, date_to, date_field, shafts_only),
        },
    }


def serialize_procurement(db, date_from, date_to, date_field, period_kind):
    metrics = helpers.procurement_overview_metrics(db, date_from, date_to, date_field)
    total, orders, quantity = metrics["total"], metrics["orders"], metrics["quantity"]
    late, comparable = metrics["late"], metrics["comparable"]
    store_days, store_rows, po_days, po_rows = (
        metrics["store_days"], metrics["store_rows"], metrics["po_days"], metrics["po_rows"]
    )


    notes = collect(
        note(WARNING, (
            "Cycle time excludes orders whose store-demand date falls after the "
            "purchase date — those are data errors, and counting them would "
            "report negative lead time."
        )) if store_rows and store_rows < orders else None,
    )

    
    return {
        "period": serialize_period(date_from, date_to, period_kind),
        "date_field": date_field,
        "coverage": helpers.purchases_coverage(db, date_from, date_to, date_field),
        "data_notes": notes,
        "period_value": calc.procurement_period_value(total, orders, quantity),
        "category_split": calc.procurement_category_split(
            helpers.procurement_category_totals(db, date_from, date_to, date_field)
        ),
        "delay": calc.procurement_delay(late, comparable),
        "cycle_time": calc.procurement_cycle_time(
            store_days, store_rows, po_days, po_rows
        ),
        
        
        "references": {
            "period_value": refs.procurement_value_references(db, date_from, date_to, date_field),
            "delay": refs.procurement_delay_references(db, date_from, date_to, date_field),
        },
    }


def serialize_logistics(db, date_from, date_to, date_field, period_kind):
    counts = helpers.shipments_handled(db, date_from, date_to, date_field)
    trucking_total = helpers.trucking_cost_total(db, date_from, date_to, date_field)

    truck_dated, truck_total = helpers.trucking_date_coverage(db, date_field)

    field_label = "an ETD" if date_field != "eta" else "an arrival date"


    notes = [] if period_kind == ALL_DATA else collect(
        coverage_note(
            counts["export_datable"], counts["export_total"],
            "logistics orders", field_label,
            "Export shipments in a period therefore cover only the dated ones.",
        ),
        coverage_note(
            truck_dated, truck_total, "trucking jobs", field_label,
        ),
    )

    return {
        "period": serialize_period(date_from, date_to, period_kind),
        "date_field": date_field,
        "coverage": helpers.logistics_coverage(db, date_from, date_to, date_field),
        "data_notes": notes,
        
        
        "trucking_cost": {"total": trucking_total},
        "shipments_handled": calc.logistics_shipments_handled(counts),


        "packed_tonnage": helpers.logistics_packed_tonnage(db, date_from, date_to),
        "transit_time": helpers.logistics_transit_time(
            db, date_from, date_to, date_field),


        "order_types": logistics_helpers.order_type_counts(
            db, date_from, date_to, date_field),
        "references": {
            "trucking_cost": refs.trucking_cost_references(db, date_from, date_to, date_field),
            "shipments_handled": refs.shipments_handled_references(
                db, date_from, date_to, date_field
            ),
            "export_orders": refs.order_type_references(
                db, "Export", date_from, date_to, date_field),
            
            "local_orders": refs.order_type_references(
                db, "Local", date_from, date_to, date_field, all_time=True),
        },
    }


def serialize_stores(db, dead_stock_days, issuance_from=None, issuance_to=None):


    issuance_from, issuance_to, issuance_kind = resolve_period(issuance_from, issuance_to)

    total_value, available_value, items = helpers.stock_totals(db)
    by_branch = helpers.stock_by_branch(db)


    consumption = helpers.consumption_by_branch_for_period(
        db, issuance_from, issuance_to
    )
    dead_items, dead_value, history_days = helpers.dead_stock(db, dead_stock_days)

    issuance_metrics = helpers.issuance_overview_metrics(db, issuance_from, issuance_to)

    dead = calc.stores_dead_stock(
        dead_items, dead_value, dead_stock_days, items, total_value, history_days
    )


    notes = collect(
        note(WARNING, (
            f"The {dead_stock_days}-day dead-stock threshold reaches further back "
            f"than the {history_days} days of issuance history held, so it really "
            f"means “never issued in the data we have” and will not respond "
            f"to a longer threshold."
        )) if dead.get("exceeds_history") else None,
    )


    period = serialize_period(issuance_from, issuance_to, issuance_kind)
    stock_days = calc.stores_stock_days(by_branch, consumption, period["label"])

    return {
        "period": period,
        "date_field": "issuance_date",
        "coverage": issuance_metrics["coverage"],
        "data_notes": notes,


        "issuance": issuance_metrics["period"],
        "stock_value": calc.stores_stock_value(total_value, available_value, items),
        "stock_days": stock_days,


        "_by_factory_inputs": {"stock_by_branch": by_branch},
        "dead_stock": dead,
        "references": {
            "stock_value": refs.stock_value_references(db),
            "dead_stock": refs.dead_stock_references(db, dead_stock_days),
            "issuance": refs.issuance_references(db, issuance_from, issuance_to),
        },
    }


def _run_with_own_session(name, fn, *args, **kwargs):


    db = SessionLocal()
    started = time.perf_counter()
    try:
        return fn(db, *args, **kwargs)
    finally:
        db.close()
        logger.debug(
            "overview section %s took %.3fs", name, time.perf_counter() - started
        )


def serialize_overview(db, sections, dead_stock_days, shafts_only=False):


    imports = sections["imports"]
    procurement = sections["procurement"]
    logistics = sections["logistics"]
    stores = sections.get("stores", {})

    jobs = {
        "imports": (
            serialize_imports,
            (imports["from"], imports["to"], imports["field"], imports["kind"], shafts_only),
        ),
        "procurement": (
            serialize_procurement,
            (procurement["from"], procurement["to"], procurement["field"], procurement["kind"]),
        ),
        "logistics": (
            serialize_logistics,
            (logistics["from"], logistics["to"], logistics["field"], logistics["kind"]),
        ),
        "stores": (
            serialize_stores,
            (dead_stock_days, stores.get("from"), stores.get("to")),
        ),


        "movement": (helpers.movement_value_by_factory, ()),
    }

    results = {}
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = {
            pool.submit(_run_with_own_session, name, fn, *args): name
            for name, (fn, args) in jobs.items()
        }
        for future in as_completed(futures):
            name = futures[future]


            results[name] = future.result()


    results["stores"]["by_factory"] = calc.stores_by_factory(
        results["stores"].pop("_by_factory_inputs")["stock_by_branch"],
        results["stores"]["stock_days"]["by_branch"],
        FACTORY_COLUMNS, STOCK_BRANCH_TO_FACTORY_CODE,
        movement_by_branch=results["movement"],
    )

    
    return {k: results[k] for k in ("imports", "procurement", "logistics", "stores")}
