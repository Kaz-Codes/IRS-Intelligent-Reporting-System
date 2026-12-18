from backend.metrics._consignments import COLUMNS, FILTERS, PERIOD_LABEL
from backend.metrics._imports import NO_RATE_NOTE
from backend.metrics.base import Metric, money, measure

METRIC = Metric(
    name="imports_in_transit",
    definition=(
        "Import consignments in transit: status In Transit, with supplier, ETD, ETA, "
        "value in the order's currency and approximate PKR. Imports only."
    ),
    grain="one row per import consignment",
    unit="import consignments in transit",
    permissions=("can_view_imports_consignments",),
    kind="list",
    source="sql",
    definition_ref="imports-by-period",
    columns={"consignment_id": measure(), "exchange_rate": measure(), "foreign_total": money(currency_column="currency"), "pkr_value_approx": money("PKR")},
    use_when=("Import consignments currently in transit, by supplier, works, "
              "consignment type, mode of shipment or period."),
    not_when=("Imports at another status, or all of them, are import_consignments; "
              "shaft shipments in transit on every side are shafts_in_transit."),
    period_label=PERIOD_LABEL,
    filters=dict(FILTERS),
    implies={"status": ("In Transit",)},
    totals=("pkr_value_approx",),
    notes=(NO_RATE_NOTE, "Exports and road movements in transit are not included."),
    sql=COLUMNS + """
WHERE c.is_deleted = false
  AND c.current_status = 'In Transit'{filters}
ORDER BY c.id""",
)
