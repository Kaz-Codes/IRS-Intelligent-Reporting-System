from backend.metrics.base import (
    DEPARTMENTS, EXPORT_STATUSES, LOGISTICS_REVIEW, Metric, contains_filter, period_filter, count, measure,
)

METRIC = Metric(
    name="export_orders",
    definition=(
        "Export and local logistics orders: one per order (MO / order group), with "
        "how many of its batches match. Status and the sailing date filter the "
        "batches; an order counts when any of its batches matches."
    ),
    grain="one row per order",
    unit="orders",
    permissions=("can_view_logistics_consignments",),
    kind="list",
    source="sql",
    definition_ref="export-orders",
    columns={"order_group_id": measure(), "order_id": measure(), "batches": count()},
    use_when=("How many or which export or local logistics orders, by batch status, "
              "sailing date, order type, department or customer."),
    not_when=("Containers are containers; shafts in transit are shafts_in_transit; road"
              " trips are trucking_trips; export documents or packing are ad_hoc."),
    statuses=EXPORT_STATUSES,
    departments=DEPARTMENTS,
    review_note=LOGISTICS_REVIEW,
    period_label="batch ETD (sailing date)",
    filters={
        "status": "lc.current_status = :status",
        "period": period_filter("lc.etd_sailing_date"),
        "order_type": "og.order_type = :order_type",
        "department": "og.department = :department",
        "customer": contains_filter("og.customer_name", "customer"),
    },
    totals=("batches",),
    
    dimensions={"order_type": "order_type", "department": "department"},
    breakdown_sums=("batches",),
    notes=("State the number of orders and the number of batches they shipped in.",),
    sql="""
WITH matching AS (
    SELECT lc.order_group_id,
           lc.current_status,
           lc.etd_sailing_date
    FROM logistics_consignments AS lc
    JOIN logistics_order_groups AS og
      ON og.id = lc.order_group_id
     AND og.is_deleted = false
    WHERE lc.is_deleted = false{filters}
)
SELECT og.id AS order_id,
       og.mo_no,
       og.customer_name,
       og.order_type,
       og.department,
       COUNT(*) AS batches,
       STRING_AGG(DISTINCT m.current_status, ', ' ORDER BY m.current_status) AS batch_statuses,
       MIN(m.etd_sailing_date) AS first_etd,
       MAX(m.etd_sailing_date) AS last_etd
FROM matching AS m
JOIN logistics_order_groups AS og ON og.id = m.order_group_id
GROUP BY og.id, og.mo_no, og.customer_name, og.order_type, og.department
ORDER BY og.id
""".strip(),
)
