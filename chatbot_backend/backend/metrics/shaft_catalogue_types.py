from backend.metrics.base import SHAFT_CATEGORY, Metric, count

METRIC = Metric(
    name="shaft_catalogue_types",
    definition=(
        "Shaft types the item master carries: forged steel bars, one per distinct "
        "item name, with how many item codes each has."
    ),
    grain="one row per shaft type (distinct item name)",
    unit="shaft types",
    permissions=("can_view_master",),
    kind="list",
    source="sql",
    definition_ref="shafts",
    columns={"item_codes": count()},
    use_when=("How many or which kinds of shaft the item master holds (distinct "
              "names), however the question names them: shafts, forged bars, round "
              "bars."),
    not_when=("Shaft item codes are shaft_catalogue_items; shaft types actually "
              "imported are shaft_import_types; item types in general are item_types; \"how "
              "many shafts do we have\" is stock on hand, shaft_stock_total."),
    item_subject=True,
    implies={"category": SHAFT_CATEGORY},
    sql="""
SELECT MIN(s.name) AS shaft_type,
       COUNT(*) AS item_codes
FROM v_import_shaft_material AS s
WHERE TRUE{filters}
GROUP BY lower(trim(s.name))
ORDER BY lower(trim(s.name))
""".strip(),
)
