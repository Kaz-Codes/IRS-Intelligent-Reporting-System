from backend.metrics.base import Metric, item_filter, period_filter, Column, money, count

METRIC = Metric(
    name="monthly_consumption",
    definition=(
        "Consumption (material issued, every issuance status) by month: quantity, "
        "value in PKR and issue lines, for the named items or for all items."
    ),
    grain="one row per month",
    unit="months",
    permissions=("can_view_inventory_dashboard",),
    kind="list",
    source="sql",
    definition_ref="consumption-and-issued",
    columns={"quantity": Column("quantity"), "value": money("PKR"), "issue_lines": count(), "items": count()},
    use_when=("The quantity consumed or issued, month by month or in total, for named "
              "items or all items, over a period."),
    not_when=("How many issuance lines or documents, or issuance at one named status, "
              "is issuance_totals; the most consumed items ranked is "
              "consumption_ranking; one item's stock and cover is item_stock_position."),
    period_label="month of issue",
    month_floor=True,
    filters={
        "items": item_filter("m.item_code"),
        "period": period_filter("m.period"),
    },
    totals=("value", "issue_lines"),
    notes=("Consumption counts every issuance status (business decision 2026-12-03).",
           "Quantities of different items are only comparable when they share a "
           "unit of measure; the value is in PKR.",),
    sql="""
SELECT m.period AS month,
       SUM(m.quantity) AS quantity,
       SUM(m.value) AS value,
       SUM(m.issue_lines) AS issue_lines,
       COUNT(DISTINCT m.item_code) AS items
FROM v_item_consumption_monthly AS m
WHERE TRUE{filters}
GROUP BY m.period
ORDER BY m.period
""".strip(),
)
