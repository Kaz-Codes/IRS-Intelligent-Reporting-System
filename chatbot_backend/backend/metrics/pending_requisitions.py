from backend.metrics.base import (
    Metric, branch_alias_filter, contains_filter, item_filter, period_filter, quantity,
)


REQUISITION_TYPE = """CASE upper(left(trim(sr.ref_no), 1))
           WHEN 'S' THEN 'Store'
           WHEN 'E' THEN 'Engineering'
       END"""

METRIC = Metric(
    name="pending_requisitions",
    definition=(
        "Pending store requisition lines: every requisition line with quantity still "
        "owed (pending quantity above zero) that the store has not rejected, with its "
        "reference number, type (S = store item, E = engineering item, from the "
        "reference number), item, department, branch, dates, requested, purchased and "
        "pending quantity and status."
    ),
    grain="one row per requisition line",
    unit="pending requisition lines",
    permissions=("can_view_inventory_dashboard",),
    kind="list",
    source="sql",
    definition_ref="pending-requisitions",
    columns={"req_quantity": quantity("uom"), "pur_quantity": quantity("uom"), "pending_quantity": quantity("uom")},
    use_when=("A count or list of requisitions still pending or open, by type (store or "
              "engineering), branch, department, item or preparation date."),
    not_when=("Open demand for one item within its stock position is "
              "item_stock_position; fulfilled or rejected requisitions, or anything "
              "else about requisitions, is ad_hoc."),
    period_label="requisition preparation date",
    filters={
        "requisition_type": f"{REQUISITION_TYPE} = :requisition_type",
        "branch": branch_alias_filter("sr.branch"),
        "department": contains_filter("sr.department", "department"),
        "items": item_filter("sr.item_code"),
        "period": period_filter("sr.prepare_date"),
    },


    dimensions={"requisition_type": "requisition_type", "status": "status"},
    implies={"status": ("Pending",)},
    notes=("Pending is the quantity still owed (business decision 2026-11-26), "
           "not the status; a StoreRejected line is never pending (2026-12-03); "
           "otherwise the status is shown for information.",
           "Quantities of different items are only comparable when they share a unit."),
    sql=f"""
SELECT sr.ref_no,
       {REQUISITION_TYPE} AS requisition_type,
       sr.item_code,
       sr.item_name,
       sr.department,
       sr.branch,
       sr.prepare_date,
       sr.required_date,
       i.default_unit_of_measurement AS uom,
       sr.req_quantity,
       sr.pur_quantity,
       sr.pending_quantity,
       sr.status
FROM store_requisition AS sr
LEFT JOIN items AS i ON i.item_code = sr.item_code
WHERE sr.pending_quantity > 0
  AND sr.status IS DISTINCT FROM 'StoreRejected'{{filters}}
ORDER BY sr.prepare_date, sr.ref_no, sr.id
""".strip(),
)
