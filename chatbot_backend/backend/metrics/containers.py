from backend.metrics.base import (
    DEPARTMENTS, EXPORT_STATUSES, LOGISTICS_REVIEW, Metric, contains_filter, period_filter, measure,
)

METRIC = Metric(
    name="containers",
    definition=(
        "Containers booked for export and local orders: one row per container, with "
        "its type, the order (MO), batch, customer, the batch's status and sailing "
        "date. Containers of deleted batches or orders are left out."
    ),
    grain="one row per container",
    unit="containers",
    permissions=("can_view_logistics_consignments",),
    kind="list",
    source="sql",
    definition_ref="export-orders",
    columns={"container_id": measure()},
    use_when=("A count or list of containers booked, by container type, batch status, "
              "sailing date, order type, department or customer."),
    not_when=("Orders or batches themselves are export_orders; a specific container "
              "number, or containers on trucks, is ad_hoc."),
    statuses=EXPORT_STATUSES,
    departments=DEPARTMENTS,
    
    
    dimensions={"status": "current_status", "order_type": "order_type"},
    period_label="batch ETD (sailing date)",
    filters={
        "status": "lc.current_status = :status",
        "period": period_filter("lc.etd_sailing_date"),
        "order_type": "og.order_type = :order_type",
        "department": "og.department = :department",
        "customer": contains_filter("og.customer_name", "customer"),
    },
    notes=("The container number is empty by design: the source recorded a count "
           "per type, so each container is a row with a type and no number.",),
    review_note=LOGISTICS_REVIEW,
    sql="""
SELECT ct.id AS container_id,
       ct.container_type,
       og.mo_no,
       lc.batch_no,
       og.customer_name,
       og.order_type,
       lc.current_status,
       lc.etd_sailing_date
FROM logistics_containers AS ct
JOIN logistics_consignments AS lc
  ON lc.id = ct.consignment_id
 AND lc.is_deleted = false
JOIN logistics_order_groups AS og
  ON og.id = lc.order_group_id
 AND og.is_deleted = false
WHERE ct.is_deleted = false{filters}
ORDER BY og.id, lc.id, ct.id
""".strip(),
)
