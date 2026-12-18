from backend.metrics.base import (
    IMPORT_SCHEME_FILTERS, LOGISTICS_REVIEW, SHAFT_CATEGORY, Metric, measure,
)


FORGED_BAR = ("{col} ~* '[[:<:]]forged[[:>:]]'\n"
              "  AND {col} ~* '[[:<:]]bars?[[:>:]]'")


IMPORT_IN_TRANSIT = ("In Transit",)
EXPORT_IN_TRANSIT = ("Dispatched", "Transportation", "Under Shipping Arrangement", "On Water")


def _quoted(values):
    return ", ".join(f"'{v}'" for v in values)


_SQL = """
SELECT 'import' AS side,
       v.consignment_id AS shipment_id,
       MIN(v.supplier) AS party,
       MIN(v.current_status) AS status,
       STRING_AGG(DISTINCT v.item_name, '; ') AS items,
       MIN(v.etd) AS etd,
       MIN(v.eta) AS eta
FROM v_import_shafts AS v
WHERE v.current_status IN (__IMPORT__)
GROUP BY v.consignment_id
UNION ALL
SELECT 'export' AS side,
       lc.id AS shipment_id,
       MIN(og.customer_name) AS party,
       MIN(lc.current_status) AS status,
       STRING_AGG(DISTINCT j.component_detail, '; ') AS items,
       MIN(lc.etd_sailing_date) AS etd,
       MIN(lc.cro_arrival_date) AS eta
FROM logistics_consignments AS lc
JOIN logistics_order_groups AS og
  ON og.id = lc.order_group_id
 AND og.is_deleted = false
JOIN logistics_jobs AS j
  ON j.order_group_id = lc.order_group_id
 AND j.is_deleted = false
WHERE lc.is_deleted = false
  AND lc.current_status IN (__EXPORT__)
  AND __EXPORT_BAR__
GROUP BY lc.id
UNION ALL
SELECT 'road' AS side,
       tc.id AS shipment_id,
       MIN(tc.transporter_name) AS party,
       MIN(tc.movement_type) AS status,
       MIN(tc.item_details) AS items,
       MIN(tc.execution_date) AS etd,
       MIN(tc.eta_works) AS eta
FROM trucking_consignments AS tc
WHERE tc.is_deleted = false
  AND __ROAD_BAR__
  AND EXISTS (SELECT 1 FROM trucking_vehicles AS tv
              WHERE tv.consignment_id = tc.id
                AND tv.is_deleted = false
                AND tv.tracking_status <> 'Delivered')
GROUP BY tc.id
ORDER BY side, shipment_id{filters}
""".strip()


_IMPORT_ONLY = """
SELECT 'import' AS side,
       v.consignment_id AS shipment_id,
       MIN(v.supplier) AS party,
       MIN(v.current_status) AS status,
       STRING_AGG(DISTINCT v.item_name, '; ') AS items,
       MIN(v.etd) AS etd,
       MIN(v.eta) AS eta
FROM v_import_shafts AS v
JOIN consignments AS c ON c.id = v.consignment_id
JOIN consignment_batch_groups AS g ON g.id = c.batch_group_id
WHERE v.current_status IN (__IMPORT__){filters}
GROUP BY v.consignment_id
ORDER BY side, shipment_id
""".strip()

for _marker, _text in (("__IMPORT__", _quoted(IMPORT_IN_TRANSIT)),
                       ("__EXPORT__", _quoted(EXPORT_IN_TRANSIT)),
                       ("__EXPORT_BAR__", FORGED_BAR.format(col="j.component_detail")),
                       ("__ROAD_BAR__", FORGED_BAR.format(col="tc.item_details"))):
    _SQL = _SQL.replace(_marker, _text)
    _IMPORT_ONLY = _IMPORT_ONLY.replace(_marker, _text)

_IMPORTS_ONLY_NOTE = ("Only the import side is listed: the consignment type and the mode "
                      "of shipment are attributes of import consignments, so export "
                      "batches and road trips are not included.")


def _sql(present):
    return _IMPORT_ONLY if present & set(IMPORT_SCHEME_FILTERS) else _SQL

METRIC = Metric(
    name="shafts_in_transit",
    definition=(
        "Shaft shipments in transit on all three sides: import consignments at "
        f"{_quoted(IMPORT_IN_TRANSIT)}, export batches at {_quoted(EXPORT_IN_TRANSIT)}, "
        "and road trips with a truck not yet delivered. A shaft is a forged steel bar "
        "(the description says forged and bar). One row per shipment, with its side, "
        "party, status (for a road trip, its movement type), items and dates."
    ),
    grain="one row per shipment",
    unit="shaft shipments in transit",
    permissions=("can_view_imports_consignments", "can_view_logistics_consignments",
                 "can_view_trucking_consignments"),
    kind="list",
    source="sql",
    definition_ref="shafts",
    columns={"shipment_id": measure()},
    item_subject=True,
    implies={"status": IMPORT_IN_TRANSIT, "category": SHAFT_CATEGORY},
    filters=dict(IMPORT_SCHEME_FILTERS),
    filter_notes={key: _IMPORTS_ONLY_NOTE for key in IMPORT_SCHEME_FILTERS},
    use_when=("How many or which shaft (forged steel bar) shipments are in transit, "
              "on the water or on the road now, across imports, exports and road."),
    not_when=("Imported shaft lines at any status are shaft_import_lines; imported "
              "shaft types are shaft_import_types; shafts in the item master are "
              "shaft_catalogue_items; quantities of shafts are ad_hoc."),
    notes=("Counts shipments (an import consignment, an export batch, a road trip), "
           "never quantities; state the count per side.",),
    review_note=LOGISTICS_REVIEW,
    sql=_sql,
)
