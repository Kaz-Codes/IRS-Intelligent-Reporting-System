from backend.metrics.base import (
    IMPORT_SCHEME_FILTERS, IMPORT_STATUSES, SHAFT_CATEGORY, Metric, contains_filter,
    period_filter, count,
)

METRIC = Metric(
    name="shaft_import_types",
    definition=(
        "Shaft types imported, as the import lines name them, with how many lines "
        "and consignments carry each."
    ),
    grain="one row per imported shaft type",
    unit="imported shaft types",
    permissions=("can_view_imports_consignments",),
    kind="list",
    source="sql",
    definition_ref="shafts",
    columns={"lines": count(), "consignments": count()},
    use_when=("How many or which shaft types are imported, optionally by status, "
              "supplier or arrival period."),
    not_when=("Shaft import lines, prices or values are shaft_import_lines; shaft "
              "shipments in transit across imports, exports and road are "
              "shafts_in_transit; catalogue shaft types are shaft_catalogue_types."),
    item_subject=True,
    statuses=IMPORT_STATUSES,
    period_label="consignment ETA at works",
    filters={
        "status": "v.current_status = :status",
        "supplier": contains_filter("v.supplier", "supplier"),
        "period": period_filter("c.eta_works"),
        **IMPORT_SCHEME_FILTERS,
    },
    implies={"category": SHAFT_CATEGORY},
    totals=("lines",),
    sql="""
SELECT v.shaft_type,
       COUNT(*) AS lines,
       COUNT(DISTINCT v.consignment_id) AS consignments
FROM v_import_shafts AS v
JOIN consignment_items AS ci ON ci.id = v.id
JOIN consignments AS c ON c.id = v.consignment_id
JOIN consignment_batch_groups AS g ON g.id = c.batch_group_id
WHERE TRUE{filters}
GROUP BY v.shaft_type
ORDER BY v.shaft_type
""".strip(),
)
