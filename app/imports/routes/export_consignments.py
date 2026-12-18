from app.imports.routes.router import router
from fastapi import Request, HTTPException, Query
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_IMPORTS
from app.imports.helpers import fetch_consignments_page
from app.export_utils import xlsx_response
from typing import Optional
from datetime import date
import logging
from app.imports.order_view import (
    order_branch_name, order_currency, order_exchange_rate, order_incoterm,
    order_instrument_number, order_of, order_origin, order_payment_instrument,
    order_rate_booked_on, order_rate_source, order_supplier_name, order_type,
    consignment_number, payment_reference,
)

logger = logging.getLogger(__name__)


def _money(value):
    return float(value) if value is not None else None


def _name(obj):
    return obj.name if obj is not None else None


def _user(obj):
    return obj.username if obj is not None else None


def _line_value(line, order_line):


    if line is None or order_line is None:
        return None
    if line.quantity is None or order_line.unit_price is None:
        return None
    return float(line.quantity) * float(order_line.unit_price)


def _line_value_pkr(line, order_line, consignment):
    foreign = _line_value(line, order_line)
    rate = order_exchange_rate(consignment)
    if foreign is None or rate is None:
        return None
    return foreign * float(rate)


def _order_payments(consignment):

    group = consignment.batch_group
    return [p for p in (group.payments if group else []) if not p.is_deleted]


def _payment_count(consignment):
    if not _is_first_batch(consignment):
        return None
    return len(_order_payments(consignment))


def _payment_total(consignment):
    if not _is_first_batch(consignment):
        return None
    paid = [p.value for p in _order_payments(consignment) if p.value is not None]
    return float(sum(paid)) if paid else None


def _is_first_batch(consignment):


    return (consignment.batch_sequence or 1) == 1


COLUMNS = [
    
    ("Consignment no.",        lambda c, l, o: consignment_number(c)),
    ("Payment reference",      lambda c, l, o: payment_reference(c) or None),
    ("Batch",                  lambda c, l, o: c.batch_sequence),

    
    ("Item code",              lambda c, l, o: o.item_code if o else None),
    ("Item name",              lambda c, l, o: o.item_name if o else None),
    ("Placeholder name",       lambda c, l, o: o.placeholder_name if o else None),
    ("Specification",          lambda c, l, o: o.specification if o else None),
    ("H.S. code",              lambda c, l, o: o.hs_code if o else None),
    ("Requisition type",       lambda c, l, o: o.requisition_type if o else None),
    ("Reference no.",          lambda c, l, o: o.reference_number if o else None),
    ("Job no.",                lambda c, l, o: o.job_number if o else None),
    ("MO no.",                 lambda c, l, o: o.mo_number if o else None),
    ("Item description",       lambda c, l, o: o.description if o else None),
    ("Item branch",            lambda c, l, o: _name(o.branch) if o else None),

    
    ("Ordered qty",            lambda c, l, o: _money(o.ordered_quantity) if o else None),
    ("Allocated qty",          lambda c, l, o: _money(o.allocated_quantity) if o else None),
    ("This batch qty",         lambda c, l, o: _money(l.quantity) if l else None),
    ("UoM",                    lambda c, l, o: o.unit_of_measurement if o else None),
    ("Unit price",             lambda c, l, o: _money(o.unit_price) if o else None),
    ("Price basis",            lambda c, l, o: o.price_basis if o else None),
    ("Weight unit price",      lambda c, l, o: _money(o.weight_unit_price) if o else None),
    ("Unit weight",            lambda c, l, o: _money(o.unit_weight) if o else None),
    ("Line value (foreign)",   lambda c, l, o: _line_value(l, o)),
    ("Line value (PKR)",       lambda c, l, o: _line_value_pkr(l, o, c)),

    
    ("Supplier",               lambda c, l, o: order_supplier_name(c)),
    ("Works / Branch",         lambda c, l, o: order_branch_name(c)),
    ("Country of origin",      lambda c, l, o: order_origin(c)),
    ("Currency",               lambda c, l, o: order_currency(c)),
    ("Type",                   lambda c, l, o: order_type(c)),
    ("Incoterm",               lambda c, l, o: order_incoterm(c)),
    ("Payment instrument",     lambda c, l, o: order_payment_instrument(c)),
    ("Instrument no.",         lambda c, l, o: order_instrument_number(c)),
    ("Exchange rate",          lambda c, l, o: _money(order_exchange_rate(c))),
    ("Rate booked on",         lambda c, l, o: order_rate_booked_on(c)),
    ("Rate source",            lambda c, l, o: order_rate_source(c)),
    ("Insurance amount",       lambda c, l, o: _money(
        getattr(order_of(c), "insurance_amount", None))),

    
    ("Requisition date",       lambda c, l, o: o.requisition_date if o else None),
    ("Required date",          lambda c, l, o: o.required_date if o else None),

    
    ("PO date",                lambda c, l, o: c.po_date),
    ("Mode of shipment",       lambda c, l, o: c.mode_of_shipment),
    ("Cargo readiness",        lambda c, l, o: c.cargo_readiness_date),
    ("ETD",                    lambda c, l, o: c.etd),
    ("ETA",                    lambda c, l, o: c.eta),
    ("ETA works",              lambda c, l, o: c.eta_works),
    ("Line ETA works",         lambda c, l, o: l.eta_works if l else None),
    ("Loading port",           lambda c, l, o: _name(c.loading_port)),
    ("Delivery port",          lambda c, l, o: _name(c.delivery_port)),
    ("Opening / retirement",   lambda c, l, o: c.opening_or_retirement_date),

    
    ("Status",                 lambda c, l, o: c.current_status),
    ("Status effective date",  lambda c, l, o: c.effective_date),
    ("Sent to logistics at",   lambda c, l, o: c.sent_to_logistics_at),
    ("Sent to trucking at",    lambda c, l, o: c.sent_to_trucking_at),

    
    ("Clearing agent",         lambda c, l, o: _name(c.clearing_agent)),
    ("GD number",              lambda c, l, o: c.gd_number),
    ("GD filing date",         lambda c, l, o: c.gd_filing_date),
    ("Free days allowed",      lambda c, l, o: c.free_days_allowed),
    ("Gate out",               lambda c, l, o: c.gate_out_date),
    ("Demurrage / detention",  lambda c, l, o: _money(c.demurrage_or_detention_paid)),
    ("Container detention",    lambda c, l, o: _money(c.container_detention)),

    
    ("Batch no.",              lambda c, l, o: l.batch_no if l else None),
    ("Net weight",             lambda c, l, o: _money(l.net_weight) if l else None),
    ("Gross weight",           lambda c, l, o: _money(l.gross_weight) if l else None),
    ("Length",                 lambda c, l, o: _money(l.length) if l else None),
    ("Width",                  lambda c, l, o: _money(l.width) if l else None),
    ("Height",                 lambda c, l, o: _money(l.height) if l else None),


    ("ELC",                    lambda c, l, o: _money(l.elc) if l else None),
    ("ELC entered by",         lambda c, l, o: _user(l.elc_updated_by) if l else None),
    ("ELC entered at",         lambda c, l, o: l.elc_updated_at if l else None),
    ("ALC",                    lambda c, l, o: _money(l.alc) if l else None),
    ("ALC entered by",         lambda c, l, o: _user(l.alc_updated_by) if l else None),
    ("ALC entered at",         lambda c, l, o: l.alc_updated_at if l else None),
    ("Variance",               lambda c, l, o: _money(l.variance_absolute) if l else None),
    ("Variance %",             lambda c, l, o: _money(l.variance_percentage) if l else None),


    ("Payments recorded",      lambda c, l, o: _payment_count(c)),
    ("Total paid",             lambda c, l, o: _payment_total(c)),
    ("Consignment foreign total", lambda c, l, o: _money(c.foreign_total)),
    ("Consignment PKR total",  lambda c, l, o: _money(c.pkr_total)),
    ("User remarks",           lambda c, l, o: c.remarks),
    ("Created by",             lambda c, l, o: _user(c.created_by)),
    ("Created at",             lambda c, l, o: c.created_at),
    ("Batch record id",        lambda c, l, o: c.id),
]

HEADERS = [header for header, _ in COLUMNS]


def _rows_for(consignment):


    lines = sorted(
        (line for line in (consignment.items or []) if not line.is_deleted),
        key=lambda line: line.id,
    )

    if not lines:
        return [[extract(consignment, None, None) for _, extract in COLUMNS]]

    return [
        [extract(consignment, line, line.order_item) for _, extract in COLUMNS]
        for line in lines
    ]


@router.get("/export")
def export_consignments(
    request : Request,
    status : Optional[list[str]] = Query(None),
    stage : Optional[str] = None,
    branch_id : Optional[list[int]] = Query(None),
    supplier_id : Optional[list[int]] = Query(None),
    requisition_type : Optional[list[str]] = Query(None),
    drafts_only : bool = False,


    include_closed : bool = False,
    include_deleted : bool = False,
    etd_from : Optional[date] = None,
    etd_to : Optional[date] = None,
    q : Optional[str] = None,
    ):

    db = SessionLocal()

    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_IMPORTS, db)


        consignments, _ = fetch_consignments_page(
            db, False, include_closed, status, stage,
            branch_id, supplier_id, requisition_type,
            drafts_only, etd_from, etd_to, q, page=1, page_size=1_000_000,
        )

        rows = []
        for consignment in consignments:
            if consignment.record_state == "draft":
                continue
            rows.extend(_rows_for(consignment))

        return xlsx_response("consignments.xlsx", HEADERS, rows,
                             sheet_title="Consignments")

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.imports.routes.export_consignments")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
