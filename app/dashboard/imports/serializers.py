from app.dashboard.imports.calculations import (
    kpis, value_trend, works_value,
    efs_split, demand_counts, delivery_delay, references,
    value_data_notes, population_split,
    supplier_spend_pareto, category_delays,
    status_tiles, works_status, supplier_value, category_value, shaft_table,
    hero, shaft_status, shaft_eta_schedule, CLOSED_STATUS,
)


def serialize_imports_dashboard(consignments, period_from, period_to,
                                shafts_only=False, shafts=None,
                                period_value=None, population=None,
                                all_consignments=None, period_lines=None,
                                shaft_rows=None, all_shaft_lines=None,
                                today=None):


    arrived = (population or {}).get("arrived")
    arrived_references = ((population or {}).get("references") or {}).get("arrived")
    period_lines = period_lines or []


    all_shaft_lines = all_shaft_lines if shafts_only else None
    arrived_shaft_lines = (
        [r for r in period_lines if r.current_status == CLOSED_STATUS]
        if shafts_only else None
    )

    tiles = status_tiles(
        all_consignments if all_consignments is not None else consignments,
        arrived=arrived,
        arrived_references=arrived_references,
        shaft_lines=all_shaft_lines,
        arrived_shaft_lines=arrived_shaft_lines,
    )

    return {


        "hero": hero(period_lines, period_from, period_to, shafts_only),


        "kpis": kpis(consignments),


        "period_value": period_value,
        
        
        "population": population if population is not None else population_split(consignments),


        "status_tiles": tiles,


        "works_status": None if shafts_only else works_status(
            all_consignments if all_consignments is not None else consignments,
            arrived_lines=period_lines,
        ),
        "shaft_status": shaft_status(tiles) if shafts_only else None,
        
        
        "shaft_eta_schedule": shaft_eta_schedule(shaft_rows or [], today)
                              if shafts_only else None,
        
        
        "shaft_table": shaft_table(shaft_rows or []) if shafts_only else None,


        "supplier_value": supplier_value(period_lines, with_quantity=shafts_only),
        
        "works_value": None if shafts_only else works_value(period_lines),


        "category_value": None if shafts_only else category_value(period_lines or []),
        "value_trend": value_trend(consignments, period_from, period_to),

        
        "references": references(consignments),
        
        "data_notes": value_data_notes(consignments),
        
        "shafts": shafts,
        "shafts_only": shafts_only,


        "efs_split": efs_split(consignments),
        "demands": demand_counts(consignments),
        "delivery_delay": delivery_delay(consignments),
        "supplier_pareto": supplier_spend_pareto(consignments),
        "category_delays": None if shafts_only else category_delays(consignments),
    }
