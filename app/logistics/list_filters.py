from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import Query
from sqlalchemy import and_, func, or_, select


from app.list_filter_utils import BLANK, between as _range, flag as _flag, in_with_blank as _in_with_blank
from app.list_filter_utils import in_with_blank  # noqa: F401  (helpers.fetch_consignments_page)


SUBMITTED_LABELS = {"Draft": "draft", "Submitted": "submitted"}
CLOSED_LABELS = {"Closed": True, "Open": False}
SENT_LABELS = {"Sent": True, "Not sent": False}


@dataclass
class ColumnFilters:
    
    
    mo_no: Optional[list[str]] = None
    shipment_mode: Optional[list[str]] = None
    batch_no: Optional[list[int]] = None
    works: Optional[list[str]] = None
    incoterm: Optional[list[str]] = None
    submitted: Optional[list[str]] = None
    closed: Optional[list[str]] = None
    sent_to_trucking: Optional[list[str]] = None
    net_weight_min: Optional[Decimal] = None
    net_weight_max: Optional[Decimal] = None
    gross_weight_min: Optional[Decimal] = None
    gross_weight_max: Optional[Decimal] = None
    delay_min: Optional[int] = None
    delay_max: Optional[int] = None
    rfd_from: Optional[date] = None
    rfd_to: Optional[date] = None


def column_filters(
    mo_no: Optional[list[str]] = Query(None),
    shipment_mode: Optional[list[str]] = Query(None),
    batch_no: Optional[list[int]] = Query(None),
    works: Optional[list[str]] = Query(None),
    incoterm: Optional[list[str]] = Query(None),
    submitted: Optional[list[str]] = Query(None),
    closed: Optional[list[str]] = Query(None),
    sent_to_trucking: Optional[list[str]] = Query(None),
    net_weight_min: Optional[Decimal] = None,
    net_weight_max: Optional[Decimal] = None,
    gross_weight_min: Optional[Decimal] = None,
    gross_weight_max: Optional[Decimal] = None,
    delay_min: Optional[int] = None,
    delay_max: Optional[int] = None,
    rfd_from: Optional[date] = None,
    rfd_to: Optional[date] = None,
) -> ColumnFilters:
    return ColumnFilters(**{k: v for k, v in locals().items()})


def conditions(f: Optional[ColumnFilters]):

    if f is None:
        return []
    from app.logistics.models import LogisticsConsignment, LogisticsOrderGroup, LogisticsPackage

    out = []
    if f.mo_no:
        out.append(_in_with_blank(LogisticsOrderGroup.mo_no, f.mo_no))
    if f.shipment_mode:
        out.append(_in_with_blank(LogisticsOrderGroup.shipment_mode, f.shipment_mode))
    if f.incoterm:
        out.append(_in_with_blank(LogisticsOrderGroup.incoterm, f.incoterm))
    if f.batch_no:
        out.append(LogisticsConsignment.batch_no.in_(f.batch_no))
    if f.works:
        real = [w for w in f.works if w != BLANK]
        parts = []
        if real:
            parts.append(LogisticsConsignment.packing_works.overlap(real))
        if BLANK in f.works:
            parts.append(or_(LogisticsConsignment.packing_works.is_(None),
                             func.cardinality(LogisticsConsignment.packing_works) == 0))
        if parts:
            out.append(or_(*parts))
    if f.submitted:
        out.append(_flag(LogisticsConsignment.record_state, f.submitted, SUBMITTED_LABELS))
    if f.closed:
        out.append(_flag(LogisticsConsignment.is_locked, f.closed, CLOSED_LABELS))
    if f.sent_to_trucking:
        out.append(_flag(LogisticsConsignment.sent_to_trucking, f.sent_to_trucking, SENT_LABELS))

    def package_sum(column):
        return (
            select(func.coalesce(func.sum(column), 0))
            .where(LogisticsPackage.consignment_id == LogisticsConsignment.id,
                   LogisticsPackage.is_deleted == False)  # noqa: E712
            .scalar_subquery()
        )

    if f.net_weight_min is not None or f.net_weight_max is not None:
        out.append(_range(package_sum(LogisticsPackage.box_net_weight), f.net_weight_min, f.net_weight_max))
    if f.gross_weight_min is not None or f.gross_weight_max is not None:
        out.append(_range(package_sum(LogisticsPackage.box_gross_weight), f.gross_weight_min, f.gross_weight_max))
    if f.delay_min is not None or f.delay_max is not None:
        delay = LogisticsConsignment.actual_arrival_date - LogisticsConsignment.cro_arrival_date
        out.append(and_(LogisticsConsignment.actual_arrival_date.isnot(None),
                        LogisticsConsignment.cro_arrival_date.isnot(None),
                        _range(delay, f.delay_min, f.delay_max)))
    if f.rfd_from or f.rfd_to:
        out.append(_range(LogisticsConsignment.actual_rfd_date, f.rfd_from, f.rfd_to))

    return [c for c in out if c is not None]
