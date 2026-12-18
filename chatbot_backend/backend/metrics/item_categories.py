from backend.metrics.base import Metric, count

METRIC = Metric(
    name="item_categories",
    definition=(
        "Item categories in the item master: each category with how many item "
        "codes and item types (distinct names) it holds; items with no category "
        "form one row of their own."
    ),
    grain="one row per category",
    unit="categories",
    permissions=("can_view_master",),
    kind="list",
    source="sql",
    definition_ref="item-master",
    columns={"item_codes": count(), "item_types": count()},
    use_when="A count or list of the item categories, or how the items split by category.",
    not_when=("The items inside one category is item_master (codes) or item_types "
              "(names)."),
    totals=("item_codes",),
    sql="""
SELECT i.category,
       COUNT(*) AS item_codes,
       COUNT(DISTINCT lower(trim(i.name))) AS item_types
FROM items AS i
WHERE TRUE{filters}
GROUP BY i.category
ORDER BY i.category NULLS LAST
""".strip(),
)
