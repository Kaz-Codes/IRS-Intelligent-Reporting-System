from backend.metrics.base import SHAFT_CATEGORY, Metric, branch_alias_filter, quantity, money, count


METRIC = Metric(
    name="shaft_stock_total",
    definition=(
        "Shaft stock on hand: the quantity of forged steel bars held (total, on hold "
        "and available) and its value in PKR, one row per unit of measure, "
        "company-wide or at one branch."
    ),
    grain="one row per unit of measure",
    unit="units of measure",
    permissions=("can_view_inventory_dashboard",),
    kind="aggregate",
    source="sql",
    definition_ref="shafts",
    columns={"shaft_item_codes": count(), "item_codes_with_stock": count(), "stock_qty": quantity("uom"), "hold_qty": quantity("uom"), "available_qty": quantity("uom"), "stock_value": money("PKR")},
    use_when=("How much shaft (forged steel bar) stock is held or available, in "
              "total, company-wide or at a branch. \"How many shafts do we have\" "
              "means this: stock on hand."),
    not_when=("Named items' full stock position is item_stock_position; which shaft "
              "item codes the catalogue holds is shaft_catalogue_items; stock of other "
              "items is items_in_stock."),
    item_subject=True,
    implies={"category": SHAFT_CATEGORY},
    filters={"branch": branch_alias_filter("st.branch")},
    notes=("One row per unit of measure: quantities in different units are never "
           "added together.",
           "A shaft is a forged steel bar (the item name says forged and bar); items "
           "with no stock row count as zero."),
    sql="""
SELECT s.uom,
       COUNT(DISTINCT s.item_code) AS shaft_item_codes,
       COUNT(DISTINCT st.item_code) AS item_codes_with_stock,
       SUM(COALESCE(st.stock_qty, 0)) AS stock_qty,
       SUM(COALESCE(st.hold_qty, 0)) AS hold_qty,
       SUM(COALESCE(st.available_qty, 0)) AS available_qty,
       SUM(COALESCE(st.stock_qty_amount, 0)) AS stock_value
FROM v_import_shaft_material AS s
LEFT JOIN stock AS st
  ON st.item_code = s.item_code{filters}
GROUP BY s.uom
ORDER BY s.uom
""".strip(),
)
