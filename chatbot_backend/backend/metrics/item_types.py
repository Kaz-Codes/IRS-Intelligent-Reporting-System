from backend.metrics.base import Metric, contains_filter, count

METRIC = Metric(
    name="item_types",
    definition=(
        "Item types in the item master: a type is a distinct item name (one name "
        "carries one code per specification), with how many item codes it has and "
        "its category."
    ),
    grain="one row per item type (distinct name)",
    unit="item types",
    permissions=("can_view_master",),
    kind="list",
    source="sql",
    definition_ref="item-master",
    columns={"item_codes": count()},
    use_when=("A count or list of the distinct item names or kinds in the item "
              "master, all of them, by a word in the name, or in a category."),
    not_when=("Item codes is item_master; categories is item_categories; shaft, forged "
              "bar or round bar types are shaft_catalogue_types (catalogue) or "
              "shaft_import_types (imported)."),
    filters={
        "item_name": "t.item_type ~* :name_pattern",
        "category": contains_filter("t.category", "category"),
    },
    totals=("item_codes",),
    dimensions={"category": "category"},
    breakdown_sums=("item_codes",),
    sql="""
SELECT t.display_name AS item_type,
       t.item_codes,
       t.category
FROM v_item_types AS t
WHERE TRUE{filters}
ORDER BY t.item_type
""".strip(),
)
