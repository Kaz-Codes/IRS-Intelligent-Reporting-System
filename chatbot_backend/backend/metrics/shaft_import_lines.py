from backend.metrics._imports import LINE_VALUE, NO_RATE_NOTE, PRICE_PER_KG
from backend.metrics.base import (
    IMPORT_SCHEME_FILTERS, IMPORT_STATUSES, SHAFT_CATEGORY, Metric, contains_filter,
    period_filter, quantity, money, price, measure,
)

METRIC = Metric(
    name="shaft_import_lines",
    definition=(
        "Shaft import lines: each forged steel bar line on an import consignment, "
        "with supplier, specification (grade and size), quantity, price per kg, "
        "currency, value, approximate PKR, ETD, ETA and status. Price per kg: the "
        "per-kg price on a weight-priced line; on a quantity-priced line the unit "
        "price for Kg, unit price / 1000 for Ton, otherwise unit price / kg per unit; "
        "none when no weight is known."
    ),
    grain="one row per shaft import line",
    unit="shaft import lines",
    permissions=("can_view_imports_consignments",),
    kind="list",
    source="sql",
    definition_ref="shafts",
    columns={"consignment_id": measure(), "quantity": quantity("uom"), "price_per_kg": price(currency_column="currency"), "exchange_rate": measure(), "line_value": money(currency_column="currency"), "pkr_value_approx": money("PKR")},
    use_when=("Imported shaft lines: how many, which, their supplier, specification, "
              "price per kg, value, dates or status."),
    not_when=("The number of shaft types imported is shaft_import_types; shaft "
              "shipments in transit on every side are shafts_in_transit; shafts in the "
              "item master are shaft_catalogue_items."),
    item_subject=True,
    statuses=IMPORT_STATUSES,
    period_label="consignment ETA at works",
    filters={
        "status": "v.current_status = :status",
        "supplier": contains_filter("v.supplier", "supplier"),
        "period": period_filter("c.eta_works"),
        **IMPORT_SCHEME_FILTERS,
    },
    implies={"category": SHAFT_CATEGORY},
    totals=("pkr_value_approx",),
    notes=(NO_RATE_NOTE, "Grade and size are written in the specification; there is "
           "no separate grade or size column."),
    sql=f"""
SELECT v.consignment_id,
       v.shaft_type,
       v.item_code,
       v.item_name,
       v.specification,
       v.quantity,
       v.uom,
       v.supplier,
       v.origin,
       g.currency,
       oi.price_basis,
       {PRICE_PER_KG} AS price_per_kg,
       {LINE_VALUE} AS line_value,
       g.exchange_rate,
       {LINE_VALUE} * g.exchange_rate AS pkr_value_approx,
       v.etd,
       v.eta,
       c.eta_works,
       v.current_status
FROM v_import_shafts AS v
JOIN consignment_items AS ci ON ci.id = v.id
JOIN consignments AS c ON c.id = v.consignment_id
JOIN consignment_order_items AS oi ON oi.id = ci.order_item_id
JOIN consignment_batch_groups AS g ON g.id = c.batch_group_id
WHERE TRUE{{filters}}
ORDER BY v.consignment_id, v.id
""".strip(),
)
