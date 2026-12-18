from app.enums import Status

TT_LC = "TT/LC in Process"
SUPPLIER_END = "Supplier End"
ORIGIN_PORT = "Origin Port"
IN_TRANSIT = "In Transit"
AT_CUSTOMS = "At Customs"
AT_HUB = "At HUB"
WORKS = "Delivered at Works"

STAGES = [TT_LC, SUPPLIER_END, ORIGIN_PORT, IN_TRANSIT, AT_CUSTOMS, AT_HUB, WORKS]
OPEN_STAGES = [TT_LC, SUPPLIER_END, ORIGIN_PORT, IN_TRANSIT, AT_CUSTOMS, AT_HUB]

STAGE_OF_STATUS = {
    Status.PENDING_TO_BE_ORDER.value: TT_LC,
    Status.TT_LC_IN_PROCESS.value: TT_LC,
    Status.UNDER_PRODUCTION.value: SUPPLIER_END,
    Status.UNDER_INSPECTION.value: SUPPLIER_END,
    Status.READY_AWAITING_SAILING.value: ORIGIN_PORT,
    Status.IN_TRANSIT.value: IN_TRANSIT,
    Status.ARRIVED_AT_PORT.value: AT_CUSTOMS,
    Status.UNDER_CUSTOM_CLEARANCE.value: AT_CUSTOMS,
    Status.UNDER_EXAMINATION.value: AT_CUSTOMS,
    Status.UNDER_ASSESSMENT.value: AT_CUSTOMS,
    Status.UNDER_DE_STUFFING.value: AT_CUSTOMS,
    Status.ASSIGNED_TO_GATE_OUT.value: AT_CUSTOMS,
    Status.ARRIVED_AT_HUB.value: AT_HUB,
    Status.ON_ROAD.value: AT_HUB,
    Status.ARRIVED_AT_WORKS.value: WORKS,
    Status.ORDER_CANCELLED.value: None,
}

STATUSES_BY_STAGE = {
    stage: [s for s, st in STAGE_OF_STATUS.items() if st == stage] for stage in STAGES
}


def stage_of(status):

    return STAGE_OF_STATUS.get(status)
