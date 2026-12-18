from backend.metrics.base import (
    Metric, branch_alias_filter, contains_filter, item_filter, period_filter, quantity, money, count,
)


DEFAULT_TOP_N = 10

_ORDER = {"value": "value", "quantity": "quantity"}

_TEMPLATE = """
SELECT i.item_code,
       MAX(i.item_name) AS item_name,
       MAX(it.default_unit_of_measurement) AS uom,
       SUM(COALESCE(i.quantity, 0)) AS quantity,
       SUM(COALESCE(i.total_price, 0)) AS value,
       COUNT(*) AS issue_lines
FROM issuance AS i
LEFT JOIN items AS it ON it.item_code = i.item_code
WHERE i.from_date IS NOT NULL{filters}
GROUP BY i.item_code
ORDER BY __ORDER__ DESC NULLS LAST, i.item_code
{limit}
""".strip()


def _sql(present):
    basis = "quantity" if "basis=quantity" in present else "value"
    return _TEMPLATE.replace("__ORDER__", _ORDER[basis])


METRIC = Metric(
    name="consumption_ranking",
    definition=(
        "The most consumed items: items ranked by what was issued (every issuance "
        "status, as monthly consumption counts it), by value in PKR or by quantity, "
        "with unit of measure, quantity, value and issue lines, over a period, "
        "company-wide or at a branch."
    ),
    grain="one row per item code, highest first",
    unit="items",
    permissions=("can_view_inventory_dashboard",),
    kind="list",
    source="sql",
    definition_ref="consumption-and-issued",
    columns={"quantity": quantity("uom"), "value": money("PKR"), "issue_lines": count()},
    use_when=("Which items were consumed or issued the most (top N), by value or by "
              "quantity, in a period, optionally at a branch, in a department or a "
              "category."),
    not_when=("Consumption month by month is monthly_consumption; how many issue "
              "lines, documents or items in total is issuance_totals; one item's stock "
              "and cover is item_stock_position."),
    period_label="issue date",
    ranks=True,
    default_top_n=DEFAULT_TOP_N,
    bases=("value", "quantity"),
    filters={
        "branch": branch_alias_filter("i.branch"),
        "department": contains_filter("i.department", "department"),
        "category": contains_filter("it.category", "category"),
        "items": item_filter("i.item_code"),
        "period": period_filter("i.from_date"),
    },
    notes=(f"Ranked by value in PKR unless quantity is asked; lists the top "
           f"{DEFAULT_TOP_N} unless the question names another number.",
           "Consumption counts every issuance status (business decision 2026-12-03).",
           "Quantities of different items are only comparable when they share a unit "
           "of measure."),
    sql=_sql,
)
