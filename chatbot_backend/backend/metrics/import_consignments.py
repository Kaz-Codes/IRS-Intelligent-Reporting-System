from backend.metrics._consignments import COLUMNS, FILTERS, PERIOD_LABEL
from backend.metrics._imports import NO_RATE_NOTE
from backend.metrics.base import IMPORT_STATUSES, Metric, money, measure

METRIC = Metric(
    name="import_consignments",
    definition=(
        "Import consignments (one per shipment/batch of an order) with status, "
        "supplier, works, ETD, ETA, value in the order's currency and approximate PKR."
    ),
    grain="one row per import consignment",
    unit="import consignments",
    permissions=("can_view_imports_consignments",),
    kind="list",
    source="sql",
    definition_ref="imports-by-period",
    columns={"consignment_id": measure(), "exchange_rate": measure(), "foreign_total": money(currency_column="currency"), "pkr_value_approx": money("PKR")},
    use_when=("How many or which import consignments, by status, supplier, works, "
              "consignment type (EFS or regular), mode of shipment or arrival period, "
              "and their value."),
    not_when=("Consignments in transit are imports_in_transit; shafts on imports are "
              "shaft_import_lines; individual import item lines are ad_hoc; local "
              "purchases are local_purchases."),
    statuses=IMPORT_STATUSES,
    period_label=PERIOD_LABEL,
    filters={"status": "c.current_status = :status", **FILTERS},
    totals=("pkr_value_approx",),
    
    dimensions={"status": "current_status", "supplier": "supplier"},
    breakdown_sums=("pkr_value_approx",),
    notes=(NO_RATE_NOTE,),
    sql=COLUMNS + """
WHERE c.is_deleted = false{filters}
ORDER BY c.id""",
)
