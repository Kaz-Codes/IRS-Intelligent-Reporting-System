from backend.metrics.base import Metric, item_filter, measure, money, quantity

METRIC = Metric(
    name="dead_stock",
    definition=(
        "Dead stock, judged per branch: each item at each branch that holds available "
        "stock, issued nothing in the 365 days ending at the latest issuance in the "
        "data and bought nothing for that branch in those days, valued at its "
        "available stock value in PKR."
    ),
    grain="one row per item per branch",
    unit="dead-stock positions (an item at a branch)",
    permissions=("can_view_inventory_dashboard", "can_view_purchases_dashboard"),
    kind="list",
    source="sql",
    definition_ref="dead-stock",
    columns={"stock_id": measure(), "available_qty": quantity("uom"),
             "idle_value": money("PKR"), "total_value": money("PKR"),
             "days_since_issue": measure("days"), "days_since_purchase": measure("days")},
    use_when=("Dead, idle or non-moving stock: which items at which branches, and how "
              "much value is stuck in them, company-wide or at a branch."),
    not_when=("Items with nothing available are out_of_stock_by_branch; total inventory "
              "value is inventory_value; consumption over time is monthly_consumption."),
    filters={
        "branch": "a.branch_code = :branch",
        "items": item_filter("d.item_code"),
    },
    implies={"status": ("Dead", "Dead stock")},
    totals=("idle_value", "total_value"),
    dimensions={"branch": "branch_code"},
    breakdown_sums=("idle_value",),
    notes=("Dead stock is judged per branch (business decision 2026-12-03): an item "
           "dead at two branches is two rows.",
           "The year ends at the latest issuance in the data (data_through), not today.",
           "ever_issued false means never issued at that branch; a NULL "
           "days_since_purchase means no purchase record for that branch, not new."),
    sql="""
SELECT a.branch_code,
       d.branch,
       d.item_code,
       d.item_name,
       i.default_unit_of_measurement AS uom,
       d.available_qty,
       d.idle_value,
       d.total_value,
       d.last_issued_on,
       d.days_since_issue,
       d.ever_issued,
       d.last_purchased_on,
       d.days_since_purchase,
       d.branch_rank,
       d.data_through,
       d.stock_id
FROM v_dead_stock AS d
LEFT JOIN v_branch_aliases AS a ON a.alias = d.branch
LEFT JOIN items AS i ON i.item_code = d.item_code
WHERE TRUE{filters}
ORDER BY d.idle_value DESC NULLS LAST, a.branch_code, d.item_code, d.stock_id
""".strip(),
)
