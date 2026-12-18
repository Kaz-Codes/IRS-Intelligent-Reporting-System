from backend.metrics.base import SHAFT_CATEGORY, Metric

METRIC = Metric(
    name="shaft_catalogue_items",
    definition="Shaft item codes in the item master: every forged steel bar item code.",
    grain="one row per shaft item code",
    unit="shaft item codes",
    permissions=("can_view_master",),
    kind="list",
    source="sql",
    definition_ref="shafts",
    columns={},
    use_when=("How many or which shaft item codes the item master holds, however the "
              "question names them: shafts, forged bars, round bars."),
    not_when=("Distinct shaft names are shaft_catalogue_types; shafts on import "
              "consignments are shaft_import_lines; the stock held of shafts is "
              "shaft_stock_total (\"how many shafts do we have\" is stock on hand); "
              "item codes in general are item_master."),
    item_subject=True,
    implies={"category": SHAFT_CATEGORY},
    sql="""
SELECT s.item_code,
       s.name,
       s.default_specification AS specification,
       s.uom,
       s.category,
       s.is_active
FROM v_import_shaft_material AS s
WHERE TRUE{filters}
ORDER BY s.item_code
""".strip(),
)
