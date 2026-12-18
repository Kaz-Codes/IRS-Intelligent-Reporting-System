from backend.metrics.base import Metric, item_filter, quantity, count, measure

METRIC = Metric(
    name="item_stock_position",
    definition=(
        "An item's stock position across all branches: available, held and total "
        "quantity with unit of measure, issued in the 90 and 365 days ending at the "
        "latest issuance, days of cover, open demand, inbound imports and the "
        "quantity still to buy."
    ),
    grain="one row per item code",
    unit="items",
    permissions=("can_view_inventory_dashboard", "can_view_imports_consignments"),
    kind="list",
    source="sql",
    definition_ref="item-stock-position",
    columns={"available_qty": quantity("uom"), "hold_qty": quantity("uom"), "stock_qty": quantity("uom"), "issued_qty_3m": quantity("uom"), "issued_qty_12m": quantity("uom"), "days_of_cover": measure("days"), "open_demand_qty": quantity("uom"), "open_requisitions": count(), "incoming_qty": quantity("uom"), "suggested_buy_qty": quantity("uom")},
    use_when=("Where named items stand: stock held, issued, days of cover, open demand,"
              " inbound, what to buy."),
    not_when=("A count of items naming none of them is not this metric: with stock "
              "available it is items_in_stock, with any stock record (zero included) "
              "ad_hoc. A count or list of items with stock available is items_in_stock; items "
              "out of stock are out_of_stock_by_branch; the value of the "
              "inventory is inventory_value; the stock of shafts (forged bars) in total "
              "is shaft_stock_total; the item master is item_master."),
    filters={"items": item_filter("d.item_code")},
    notes=("Quantities are summed over every branch holding the item; a branch "
           "breakdown is a different question.",
           "Days of cover: available quantity over the average daily quantity issued "
           "(every status) in the 90 days ending at the latest issuance, at the "
           "branches holding the item (business decision 2026-12-03); empty when "
           "nothing is available or nothing was issued.",
           "issued_qty_3m is those 90 days; issued_qty_12m the 365 days ending at "
           "the latest issuance (data_through), not today."),
    sql="""
SELECT d.item_code,
       d.item_name,
       i.default_unit_of_measurement AS uom,
       d.available_qty,
       d.hold_qty,
       d.stock_qty,
       d.issued_qty_3m,
       d.issued_qty_12m,
       d.days_of_cover,
       d.open_demand_qty,
       d.open_requisitions,
       d.incoming_qty,
       d.earliest_eta,
       d.suggested_buy_qty,
       d.rank,
       d.data_through
FROM v_item_demand_picture AS d
LEFT JOIN items AS i ON i.item_code = d.item_code
WHERE TRUE{filters}
ORDER BY d.item_code
""".strip(),
)
