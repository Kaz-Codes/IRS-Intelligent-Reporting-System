from backend.metrics import _purchases
from backend.metrics.base import (
    Metric, branch_alias_filter, contains_filter, item_filter, period_filter, money, count,
)

METRIC = Metric(
    name="supplier_spend",
    definition=(
        "Spend by supplier on local purchases: the PKR amount of purchase lines, "
        "per supplier, largest first, over the purchase population: imports are not "
        "included, nor is 'Import (HQ1)', nor the branches HQ1 and NBL; in-house "
        "suppliers count only when a branch is named."
    ),
    grain="one row per supplier",
    unit="suppliers",
    permissions=("can_view_purchases_dashboard",),
    kind="list",
    source="sql",
    definition_ref="supplier-spend",
    columns={"spend": money("PKR"), "lines": count(), "orders": count()},
    use_when=("Suppliers ranked by local purchase spend, the top suppliers, or one "
              "supplier's spend."),
    not_when=("How many suppliers, lines or orders in total is local_purchases; import "
              "suppliers are import_consignments."),
    period_label="purchase date",
    ranks=True,
    bases=("value",),
    filters={
        "branch": branch_alias_filter("p.branch"),
        "supplier": contains_filter("p.supplier", "supplier"),
        "items": item_filter("p.item_code"),
        "period": period_filter("p.purchase"),
    },
    totals=("spend", "lines"),
    notes=("The branch is the buying company. A group company in the list is an "
           "inter-company transfer: say so.",
           _purchases.SCOPE_NOTE,),
    filter_notes={"branch": _purchases.IN_HOUSE_INCLUDED_NOTE},
    absent_notes={"branch": _purchases.IN_HOUSE_EXCLUDED_NOTE},
    excluded_branches=_purchases.OUT_OF_SCOPE_BRANCH_CODES,
    sql=lambda present: """
SELECT p.supplier,
       SUM(p.amount) AS spend,
       COUNT(*) AS lines,
       COUNT(DISTINCT p.po_number) AS orders
FROM purchases_data AS p
WHERE p.supplier IS NOT NULL
  AND """ + _purchases.population_sql("p", _purchases.branch_named(present)) + """{filters}
GROUP BY p.supplier
ORDER BY SUM(p.amount) DESC NULLS LAST, p.supplier
{limit}""",
)
