from backend.metrics import _purchases
from backend.metrics.base import (
    Metric, branch_alias_filter, contains_filter, item_filter, period_filter, money, count,
)

METRIC = Metric(
    name="local_purchases",
    definition=(
        "Local purchase totals: purchase lines, purchase orders, suppliers, items "
        "and amount in PKR, filtered by buying company, supplier, items and purchase "
        "date, over the purchase population: imports are not included, nor is "
        "'Import (HQ1)', nor the branches HQ1 and NBL; in-house suppliers count only "
        "when a branch is named."
    ),
    grain="one row: the totals",
    unit="local purchase totals",
    permissions=("can_view_purchases_dashboard",),
    kind="aggregate",
    source="sql",
    definition_ref="local-purchases",
    columns={"purchase_lines": count(), "purchase_orders": count(), "suppliers": count(), "items": count(), "amount": money("PKR")},
    use_when=("How many local purchase lines, orders or suppliers, or how much was "
              "spent on local purchases, in total, for a buying company, supplier, "
              "item or period."),
    not_when=("Spend ranked by supplier, or the top suppliers, is supplier_spend; "
              "suppliers across imports and local purchases together is ad_hoc; "
              "imports are import_consignments."),
    period_label="purchase date",
    filters={
        "branch": branch_alias_filter("p.branch"),
        "supplier": contains_filter("p.supplier", "supplier"),
        "items": item_filter("p.item_code"),
        "period": period_filter("p.purchase"),
    },
    notes=("The branch is the buying company.",
           _purchases.SCOPE_NOTE,
           "Suppliers are counted by name, ignoring case and spacing; lines with no "
           "supplier are counted as lines but not as a supplier."),
    filter_notes={"branch": _purchases.IN_HOUSE_INCLUDED_NOTE},
    absent_notes={"branch": _purchases.IN_HOUSE_EXCLUDED_NOTE},
    excluded_branches=_purchases.OUT_OF_SCOPE_BRANCH_CODES,
    sql=lambda present: """
SELECT COUNT(*) AS purchase_lines,
       COUNT(DISTINCT p.po_number) AS purchase_orders,
       COUNT(DISTINCT lower(trim(p.supplier))) AS suppliers,
       COUNT(DISTINCT p.item_code) AS items,
       SUM(p.amount) AS amount
FROM purchases_data AS p
WHERE """ + _purchases.population_sql("p", _purchases.branch_named(present)) + "{filters}",
)
