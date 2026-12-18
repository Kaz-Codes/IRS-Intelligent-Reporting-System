from backend.metrics.base import Metric, contains_filter

METRIC = Metric(
    name="item_master",
    definition=(
        "Item codes in the item master, all of them or those whose name has the "
        "named word (singular or plural, whole word) or whose category matches: "
        "code, name, specification, unit of measure, category, active."
    ),
    grain="one row per item code",
    unit="item codes",
    permissions=("can_view_master",),
    kind="list",
    source="sql",
    definition_ref="item-master",
    columns={},
    use_when=("A count or list of item codes in the item master: all items, items "
              "whose name has a word (scrap, resin), or items in a category. \"Do we "
              "have\" asks what exists, not what is in stock."),
    not_when=("Distinct item names or kinds is item_types; categories themselves is "
              "item_categories; stock held is items_in_stock or item_stock_position; "
              "forged steel bars (shafts) is shaft_catalogue_items."),
    filters={
        "item_name": "i.name ~* :name_pattern",
        "category": contains_filter("i.category", "category"),
    },


    dimensions={"category": "category"},
    notes=("A name filter matches the word as a whole word, singular or plural; say "
           "which word picked the items.",),
    sql="""
SELECT i.item_code,
       i.name,
       i.default_specification AS specification,
       i.default_unit_of_measurement AS uom,
       i.category,
       i.is_active
FROM items AS i
WHERE TRUE{filters}
ORDER BY i.item_code
""".strip(),
)
