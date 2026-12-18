from dataclasses import dataclass
from datetime import date
from typing import Optional

from fastapi import Query
from sqlalchemy import and_, exists, func, or_, select

from app.list_filter_utils import BLANK, between, flag, in_with_blank

SUBMITTED_LABELS = {"Draft": "draft", "Submitted": "submitted"}
CLOSED_LABELS = {"Closed": True, "Open": False}

NO_VEHICLES = "No vehicles"
IN_PROGRESS = "In progress"
DELIVERED = "Delivered"
TRACKING_VALUES = (NO_VEHICLES, IN_PROGRESS, DELIVERED)


@dataclass
class ColumnFilters:
    reference: Optional[list[str]] = None
    transporter: Optional[list[str]] = None
    route: Optional[list[str]] = None
    payment: Optional[list[str]] = None
    tracking: Optional[list[str]] = None
    submitted: Optional[list[str]] = None
    closed: Optional[list[str]] = None
    vehicles_min: Optional[int] = None
    vehicles_max: Optional[int] = None
    execution_from: Optional[date] = None
    execution_to: Optional[date] = None
    delay_min: Optional[int] = None
    delay_max: Optional[int] = None


def column_filters(
    reference: Optional[list[str]] = Query(None),
    transporter: Optional[list[str]] = Query(None),
    route: Optional[list[str]] = Query(None),
    payment: Optional[list[str]] = Query(None),
    tracking: Optional[list[str]] = Query(None),
    submitted: Optional[list[str]] = Query(None),
    closed: Optional[list[str]] = Query(None),
    vehicles_min: Optional[int] = None,
    vehicles_max: Optional[int] = None,
    execution_from: Optional[date] = None,
    execution_to: Optional[date] = None,
    delay_min: Optional[int] = None,
    delay_max: Optional[int] = None,
) -> ColumnFilters:
    return ColumnFilters(**{k: v for k, v in locals().items()})


def conditions(f: Optional[ColumnFilters]):
    if f is None:
        return []
    from app.enums import VehicleTrackingStatus
    from app.trucking.models import (
        TruckingConsignment as J, TruckingVehicle as V, TruckingVehicleJob as L,
    )

    out = []
    if f.reference:
        out.append(in_with_blank(J.reference_no, f.reference))
    if f.transporter:
        out.append(in_with_blank(J.transporter_name, f.transporter))
    if f.payment:
        out.append(in_with_blank(J.payment_term, f.payment))
    if f.route:
        real = [v for v in f.route if v != BLANK]
        parts = []
        if real:
            parts += [J.pickup.in_(real), J.destination.in_(real)]
        if BLANK in f.route:
            parts += [J.pickup.is_(None), J.destination.is_(None)]
        out.append(or_(*parts))
    if f.submitted:
        out.append(flag(J.record_state, f.submitted, SUBMITTED_LABELS))
    if f.closed:
        out.append(flag(J.is_locked, f.closed, CLOSED_LABELS))


    def live_vehicles():
        return (
            select(V.id)
            .select_from(L)
            .join(V, and_(V.id == L.vehicle_id, V.is_deleted == False))  # noqa: E712
            .where(L.consignment_id == J.id)
            .where(L.is_deleted == False)  # noqa: E712
        )

    if f.tracking and set(f.tracking) & set(TRACKING_VALUES) != set(TRACKING_VALUES):
        has_vehicle = live_vehicles().exists()
        undelivered = live_vehicles().where(
            V.tracking_status != VehicleTrackingStatus.DELIVERED.value).exists()
        states = {
            NO_VEHICLES: ~has_vehicle,
            IN_PROGRESS: undelivered,
            DELIVERED: and_(has_vehicle, ~undelivered),
        }
        parts = [states[v] for v in f.tracking if v in states]
        if parts:
            out.append(or_(*parts))

    if f.vehicles_min is not None or f.vehicles_max is not None:
        count = (
            select(func.count(V.id))
            .select_from(L)
            .join(V, and_(V.id == L.vehicle_id, V.is_deleted == False))  # noqa: E712
            .where(L.consignment_id == J.id)
            .where(L.is_deleted == False)  # noqa: E712
            .scalar_subquery()
        )
        out.append(between(count, f.vehicles_min, f.vehicles_max))
    if f.execution_from or f.execution_to:
        out.append(between(J.execution_date, f.execution_from, f.execution_to))
    if f.delay_min is not None or f.delay_max is not None:
        delay = func.current_date() - J.eta_works
        out.append(and_(J.eta_works.isnot(None), J.dispatch_note_date.isnot(None),
                        between(delay, f.delay_min, f.delay_max)))

    return [c for c in out if c is not None]
