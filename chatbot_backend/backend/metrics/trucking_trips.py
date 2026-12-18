from backend.metrics.base import LOGISTICS_REVIEW, Metric, period_filter, money, count, measure

METRIC = Metric(
    name="trucking_trips",
    definition=(
        "Trucking trips (road movements): one row per trip with its reference, "
        "movement type (Inbound, Outbound, Intrafactory), execution date, "
        "transporter, route, cargo, trucks used, trucks delivered and actual "
        "freight in PKR."
    ),
    grain="one row per trip",
    unit="trips",
    permissions=("can_view_trucking_consignments",),
    kind="list",
    source="sql",
    definition_ref="trucking",
    columns={"trip_id": measure(), "vehicles": count(), "vehicles_delivered": count(), "actual_freight": money("PKR")},
    use_when=("A count or list of trucking trips or jobs, all of them or by movement "
              "type or execution date, or their freight."),
    not_when=("Counting or listing trucks or vehicles, or their tracking status, is "
              "trucking_vehicles; shafts on the road is shafts_in_transit; bill or "
              "bilty status is ad_hoc."),
    period_label="trip execution date",
    filters={
        "movement_type": "tc.movement_type = :movement_type",
        "period": period_filter("tc.execution_date"),
    },
    totals=("vehicles", "actual_freight"),
    dimensions={"movement_type": "movement_type"},
    breakdown_sums=("vehicles", "actual_freight"),
    notes=("A trip with no movement type recorded is in the total but under no "
           "movement type: say so when the types do not add up to the total.",),
    review_note=LOGISTICS_REVIEW,
    sql="""
SELECT tc.id AS trip_id,
       tc.reference_no,
       tc.movement_type,
       tc.execution_date,
       tc.transporter_name,
       tc.pickup,
       tc.destination,
       tc.item_details,
       COUNT(tv.id) AS vehicles,
       COUNT(tv.id) FILTER (WHERE tv.tracking_status = 'Delivered') AS vehicles_delivered,
       tc.actual_freight
FROM trucking_consignments AS tc
LEFT JOIN trucking_vehicles AS tv
  ON tv.consignment_id = tc.id
 AND tv.is_deleted = false
WHERE tc.is_deleted = false{filters}
GROUP BY tc.id
ORDER BY tc.id
""".strip(),
)
