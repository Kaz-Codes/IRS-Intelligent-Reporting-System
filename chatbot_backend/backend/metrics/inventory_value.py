from backend.metrics.base import Metric, branch_alias_filter, money, count

_COMPANY = """
SELECT SUM(p.stock_amount) AS stock_amount,
       SUM(p.available_amount) AS available_amount,
       COUNT(*) AS items
FROM v_item_stock_position AS p
WHERE TRUE{filters}
""".strip()


_BRANCH = """
SELECT SUM(COALESCE(s.stock_qty_amount, 0)) AS stock_amount,
       SUM(COALESCE(s.available_amount, 0)) AS available_amount,
       COUNT(DISTINCT s.item_code) AS items
FROM stock AS s
WHERE TRUE{filters}
""".strip()


def _sql(present):
    return _BRANCH if "branch" in present else _COMPANY


METRIC = Metric(
    name="inventory_value",
    definition=(
        "Inventory value: the value of all stock held (stock_amount, reserved "
        "stock included) and of the available part, in PKR."
    ),
    grain="one row: the totals",
    unit="PKR",
    permissions=("can_view_inventory_dashboard",),
    kind="aggregate",
    source="sql",
    definition_ref="inventory-value",
    columns={"stock_amount": money("PKR"), "available_amount": money("PKR"), "items": count()},
    use_when=("What the inventory is worth: total stock value and available value, "
              "company-wide or at a branch."),
    not_when=("Stock per item is items_in_stock or item_stock_position; idle value is "
              "dead_stock."),
    filters={"branch": branch_alias_filter("s.branch")},
    sql=_sql,
)
