from backend.metrics.base import Metric, item_filter, quantity

METRIC = Metric(
    name="out_of_stock_by_branch",
    definition=(
        "Items out of stock, judged per branch: one row for each item at each branch "
        "where nothing of it is available. An item out at several branches counts "
        "once at each, so the count is of item-branch rows."
    ),
    grain="one row per item per branch with nothing available",
    unit="items out of stock (counted once per branch)",
    permissions=("can_view_inventory_dashboard",),
    kind="list",
    source="sql",
    definition_ref="out-of-stock",
    columns={"branch_stock_qty": quantity("uom"), "branch_hold_qty": quantity("uom"),
             "branch_available_qty": quantity("uom")},
    use_when=("How many or which items are out of stock, company-wide or at a branch, "
              "or out of stock branch by branch."),
    not_when=("Items that do have stock available are items_in_stock; items not moving "
              "are dead_stock; one item's full stock position is item_stock_position."),
    filters={
        "branch": "a.branch_code = :branch",
        "items": item_filter("o.item_code"),
    },
    implies={"status": ("Out of stock",)},
    
    
    dimensions={"branch": "branch_code"},
    notes=("Out of stock is judged per branch (business decision 2026-12-03): an item "
           "with nothing available at two branches is counted twice, once at each; "
           "say so when stating the count.",),
    sql="""
SELECT a.branch_code,
       o.branch,
       o.item_code,
       o.item_name,
       i.default_unit_of_measurement AS uom,
       o.branch_rank,
       o.branch_stock_qty,
       o.branch_hold_qty,
       o.branch_available_qty
FROM v_out_of_stock_by_branch AS o
LEFT JOIN v_branch_aliases AS a ON a.alias = o.branch
LEFT JOIN items AS i ON i.item_code = o.item_code
WHERE TRUE{filters}
ORDER BY a.branch_code, o.branch, o.item_code, o.stock_id
""".strip(),
)
