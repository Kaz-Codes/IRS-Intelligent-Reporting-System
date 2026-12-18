from app.logistics.routes.router import router
from fastapi import Depends
from app.logistics.list_filters import ColumnFilters, column_filters
from fastapi import Request, HTTPException, Query
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.accounts.permissions import CAN_VIEW_LOGISTICS
from app.logistics.helpers import fetch_consignments_page, transit_time_days, arrival_delay_days
from app.export_utils import xlsx_response
from app.logistics.documentation import DOCUMENTS
from typing import Optional
from datetime import date
import logging

logger = logging.getLogger(__name__)


HEADERS = [
    "ID", "Order type", "Department", "Shipment mode (EFS)", "Customer", "Origin country",
    "Origin city", "Origin province", "MO no.", "Batch no.", "Batch label",
    "Incoterm", "Status", "Record state", "POL", "POD", "Shipping line",
    "Clearing agent", "Booking no.", "Port in", "ETD / sailing", "CRO arrival",
    "Actual arrival", "Transit time (days)", "Arrival delay (days)",
    
    "HUB arrival", "HUB stayed (days)", "C.C. docs date", "Shipping agent",
    "Cut off", "Stuffing location", "Pick-up from", "Vessel / voyage",
    "Gate out", "Sent to trucking", "Items", "Packages",
    "Containers", "Container types",
    "Quoted sea/air freight", "Sea/air freight (actual)",
    
    "Bank name", "Payment term", *[label for _col, label, _stage in DOCUMENTS],
    "Created by",
]


def _container_type_summary(containers):


    counts = {}
    for ct in containers:
        if ct.is_deleted or not ct.container_type:
            continue
        counts[ct.container_type] = counts.get(ct.container_type, 0) + 1
    return ", ".join(f"{label} x{n}" for label, n in counts.items())


def export_row(c):
    
    
    group = c.order_group
    active_jobs = [j for j in group.jobs if not j.is_deleted]
    item_details = "; ".join(j.component_detail for j in active_jobs if j.component_detail)
    packages = len([p for p in c.packages if not p.is_deleted])
    containers = len([ct for ct in c.containers if not ct.is_deleted])

    return [
        c.id,
        group.order_type,
        group.department,
        group.shipment_mode,
        group.customer_name,
        group.origin_country,
        group.origin_city,
        group.origin_province,
        group.mo_no,
        c.batch_no,
        c.batch_label,
        group.incoterm,
        c.current_status,
        c.record_state,
        c.pol,
        c.pod,
        c.shipping_line,
        c.clearing_agent,
        c.booking_no,
        c.port_in_date,
        c.etd_sailing_date,
        c.cro_arrival_date,
        c.actual_arrival_date,
        transit_time_days(c),
        arrival_delay_days(c),
        c.hub_arrival_date,
        c.hub_stayed_days,
        c.cc_docs_date,
        c.shipping_agent,
        c.cut_off_date,
        c.stuffing_location,
        c.pickup_from,
        c.vessel_voyage,
        c.gate_out_date,
        "Yes" if c.sent_to_trucking else "No",
        item_details,
        packages,
        containers,
        _container_type_summary(c.containers),
        c.quoted_sea_freight,
        c.sea_air_freight,
        c.bank_name,
        c.payment_term,
        *[getattr(c, column) for column, _label, _stage in DOCUMENTS],
        c.created_by.username if c.created_by else "",
    ]


@router.get("/export")
def export_consignments(
    request : Request,
    include_deleted : Optional[bool] = False,
    status : Optional[list[str]] = Query(None),
    order_type : Optional[list[str]] = Query(None),
    customer : Optional[list[str]] = Query(None),
    
    
    job_number : Optional[list[str]] = Query(None),
    
    component_detail : Optional[list[str]] = Query(None),
    
    columns : ColumnFilters = Depends(column_filters),
    gate_out_from : Optional[date] = None,
    gate_out_to : Optional[date] = None,
    q : Optional[str] = None,
    
    job_kind : Optional[str] = "standard",
    ):

    db = SessionLocal()

    try:
        user_payload = authenticate(request)
        authorize(user_payload, CAN_VIEW_LOGISTICS, db)

        consignments, _ = fetch_consignments_page(
            db, include_deleted, status, order_type, customer,
            gate_out_from, gate_out_to, q, page=1, page_size=1_000_000,
            job_kind=None if job_kind == "all" else job_kind,
            job_number=job_number, component_detail=component_detail,
            column_filters=columns,
        )

        rows = [export_row(c) for c in consignments]
        return xlsx_response("logistics_orders.xlsx", HEADERS, rows, sheet_title="Logistics")

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        logger.exception("Unhandled error in app.logistics.routes.export_consignments")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

    finally:
        db.close()
