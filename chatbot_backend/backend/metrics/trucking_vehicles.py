from backend.metrics.base import LOGISTICS_REVIEW, VEHICLE_STATUSES, Metric, period_filter, money, measure

METRIC = Metric(
    name="trucking_vehicles",
    definition=(
        "Trucks used on trucking trips: one row per truck on a trip, with its "
        "registration, type, tracking status, the trip's reference, movement type, "
        "execution date and transporter, and the truck's actual freight in PKR."
    ),
    grain="one row per truck on a trip",
    unit="vehicles",
    permissions=("can_view_trucking_consignments",),
    kind="list",
    source="sql",
    definition_ref="trucking",
    columns={"trip_id": measure(), "vehicle_row_id": measure(), "actual_freight": money("PKR")},
    use_when=("A count or list of vehicles or trucks used, by tracking status "
              "(delivered, on road), movement type or trip execution date."),
    not_when=("Counting or listing trips or jobs is trucking_trips; distinct physical "
              "trucks by registration is ad_hoc."),
    statuses=VEHICLE_STATUSES,
    period_label="trip execution date",
    filters={
        "status": "tv.tracking_status = :status",
        "movement_type": "tc.movement_type = :movement_type",
        "period": period_filter("tc.execution_date"),
    },
    totals=("actual_freight",),
    dimensions={"movement_type": "movement_type", "status": "tracking_status"},
    breakdown_sums=("actual_freight",),
    notes=("Tracking status is per truck; a trip is delivered only when every truck "
           "on it is. Many rows carry no registration, so the count is of trucks "
           "used on trips, not of distinct registrations.",),
    review_note=LOGISTICS_REVIEW,
    sql="""
SELECT tv.id AS vehicle_row_id,
       tv.vehicle_number,
       tv.vehicle_type,
       tv.tracking_status,
       tc.id AS trip_id,
       tc.reference_no,
       tc.movement_type,
       tc.execution_date,
       tc.transporter_name,
       tv.actual_freight
FROM trucking_vehicles AS tv
JOIN trucking_consignments AS tc
  ON tc.id = tv.consignment_id
 AND tc.is_deleted = false
WHERE tv.is_deleted = false{filters}
ORDER BY tc.id, tv.id
""".strip(),
)
