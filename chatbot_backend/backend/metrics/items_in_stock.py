from backend.metrics.base import Metric, branch_alias_filter, contains_filter, item_filter, quantity, money

_COMPANY = """
SELECT s.item_code,
       s.item_name,
       i.default_unit_of_measurement AS uom,
       i.category,
       s.available_qty,
       s.stock_qty,
       s.available_amount
FROM v_item_stock_position AS s
LEFT JOIN items AS i ON i.item_code = s.item_code
WHERE s.available_qty > 0{filters}
ORDER BY s.item_code
""".strip()


_BRANCH = """
SELECT s.item_code,
       MAX(s.item_name) AS item_name,
       MAX(i.default_unit_of_measurement) AS uom,
       MAX(i.category) AS category,
       SUM(COALESCE(s.available_qty, 0)) AS available_qty,
       SUM(COALESCE(s.stock_qty, 0)) AS stock_qty,
       SUM(COALESCE(s.available_amount, 0)) AS available_amount
FROM stock AS s
LEFT JOIN items AS i ON i.item_code = s.item_code
WHERE TRUE{filters}
GROUP BY s.item_code
HAVING SUM(COALESCE(s.available_qty, 0)) > 0
ORDER BY s.item_code
""".strip()


def _sql(present):
    return _BRANCH if "branch" in present else _COMPANY


METRIC = Metric(
    name="items_in_stock",
    definition=(
        "Items with stock available (available quantity above zero), each with its "
        "unit of measure, available and total quantity and available value in PKR; "
        "across all branches, or at one branch."
    ),
    grain="one row per item code",
    unit="items with stock available",
    permissions=("can_view_inventory_dashboard",),
    kind="list",
    source="sql",
    definition_ref="stock-available",
    columns={"available_qty": quantity("uom"), "stock_qty": quantity("uom"), "available_amount": money("PKR")},
    use_when=("Only when the question says stock, on hand or available: a count or "
              "list of the items that currently have stock available, "
              "company-wide or at a branch, optionally by category or for named items."),
    not_when=("One item's full position (cover, demand, inbound) is item_stock_position; "
              "items out of stock are out_of_stock_by_branch; a value total is "
              "inventory_value; every item in the master is item_master."),
    filters={
        "items": item_filter("s.item_code"),
        "branch": branch_alias_filter("s.branch"),
        "category": contains_filter("i.category", "category"),
    },
    implies={"status": ("In stock", "Available")},
    totals=("available_amount",),
    
    dimensions={"category": "category"},
    breakdown_sums=("available_amount",),
    notes=("Quantities of different items are only comparable when they share a "
           "unit of measure; the value is in PKR.",),
    sql=_sql,
)
