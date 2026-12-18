from app.dashboard.logistics.routes.router import router
from fastapi import Request, HTTPException, Query
from app.database import SessionLocal
from app.auth.authenticate_user import authenticate
from app.auth.authorize_user import authorize
from app.dashboard.logistics.countries import canonical_country
from app.dashboard.logistics.customers import display_names, customer_label
from app.dashboard.logistics.helpers import (
    fetch_orders, fetch_filtered_orders,
    fetch_packages, fetch_filtered_packages, fetch_packed_packages,
    fetch_trucking, fetch_filtered_trucking, logistics_links,
)
from app.dashboard.logistics.serializers import (
    serialize_shipments, serialize_packing, serialize_transport,
)
from app.dashboard.logistics.calculations import (
    shipment_stage, transport_status, SHIPMENT_STAGES, TRANSPORT_STATUSES,
    packing_data_notes,
    job_customer, job_province,
)
from app.accounts.permissions import CAN_VIEW_LOGISTICS_DASHBOARD
from app.logistics import batching
from typing import Optional

from app.dashboard.period import resolve_period, serialize_period
from app.dashboard.data_quality import coverage_note, collect
from app.dashboard.logistics.helpers import (
    shipments_coverage, packing_coverage, transport_coverage,
    fetch_undated_orders,
    SHIPMENT_DATE_OPTIONS, SHIPMENT_DATE_DEFAULT,
    PACKING_DATE_OPTIONS, PACKING_DATE_DEFAULT,
    TRANSPORT_DATE_OPTIONS, TRANSPORT_DATE_DEFAULT,
    UNCLASSIFIED,
)
from datetime import date
import logging

logger = logging.getLogger(__name__)


@router.get("/shipments")
def shipments_dashboard(
    request : Request,
    status : Optional[list[str]] = Query(None),
    stage : Optional[list[str]] = Query(None),
    shipping_line : Optional[list[str]] = Query(None),
    country : Optional[list[str]] = Query(None),
    customer : Optional[list[str]] = Query(None),
    etd_from : Optional[date] = None,
    etd_to : Optional[date] = None,
    search : Optional[str] = None,
    
    date_from : Optional[date] = None,
    date_to : Optional[date] = None,
    
    
    all_data : bool = False,
    
    date_field : Optional[str] = None,


    scope : Optional[str] = None,
    ):

    db = SessionLocal()
    try:
        authorize(authenticate(request), CAN_VIEW_LOGISTICS_DASHBOARD, db)


        all_orders = fetch_orders(db)
        period_from, period_to, period_kind = resolve_period(date_from, date_to, all_data=all_data)

        orders = fetch_filtered_orders(
            db, status, shipping_line, country, customer, etd_from, etd_to, search,
            period_from, period_to, date_field, scope=scope,
        )


        cover = shipments_coverage(db, period_from, period_to, date_field, scope=scope)


        notes = collect(
            
            
            None if all_data else coverage_note(
                cover["rows_dated"], cover["rows_total"], "logistics orders",
                cover["date_field"],
                "Orders with no date in that column fall in no period at all.",
            ),
        )

        
        if stage:
            wanted = set(stage)
            orders = [o for o in orders if shipment_stage(o) in wanted]

        statuses = set()
        shipping_lines = set()
        countries = set()
        customers = set()
        for o in all_orders:
            if o.current_status:
                statuses.add(o.current_status)
            if o.shipping_line:
                shipping_lines.add(o.shipping_line)


            canon = canonical_country(o.order_group.origin_country)
            if canon:
                countries.add(canon)
            if o.order_group.customer_name:
                customers.add(o.order_group.customer_name)


        undated = fetch_undated_orders(db, date_field, on_shipping_plan=True,
                                       scope=scope)

        data = {
            **serialize_shipments(
                orders, cover, notes, undated=undated,


                batches_ever_by_group=batching.group_batch_counts(
                    db, {o.order_group_id for o in list(orders) + list(undated)}),
            ),
            "period": serialize_period(period_from, period_to, period_kind),
            "date_field": date_field or SHIPMENT_DATE_DEFAULT,
            "date_field_options": SHIPMENT_DATE_OPTIONS,
            "statuses": sorted(statuses),
            "stages": SHIPMENT_STAGES,
            "shipping_lines": sorted(shipping_lines),
            "countries": sorted(countries),
            "customers": sorted(customers),
        }
        return {"status_code": 200, "detail": "Shipments dashboard fetched", "data": data}

    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        logger.exception("Unhandled error in app.dashboard.logistics.routes.logistics_dashboard")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()


@router.get("/packing")
def packing_dashboard(
    request : Request,
    status : Optional[list[str]] = Query(None),
    works : Optional[list[str]] = Query(None),
    product_category : Optional[list[str]] = Query(None),
    business_type : Optional[list[str]] = Query(None),
    customer : Optional[list[str]] = Query(None),
    packing_from : Optional[date] = None,
    packing_to : Optional[date] = None,
    search : Optional[str] = None,
    date_from : Optional[date] = None,
    date_to : Optional[date] = None,
    
    
    all_data : bool = False,
    
    date_field : Optional[str] = None,
    ):

    db = SessionLocal()
    try:
        authorize(authenticate(request), CAN_VIEW_LOGISTICS_DASHBOARD, db)

        all_packages = fetch_packages(db)
        period_from, period_to, period_kind = resolve_period(date_from, date_to, all_data=all_data)

        packages = fetch_filtered_packages(
            db, status, works, product_category, business_type, customer,
            packing_from, packing_to, search,
            period_from, period_to, date_field,
        )

        cover = packing_coverage(db, period_from, period_to, date_field)
        
        
        batches = {p.consignment.id: p.consignment for p in packages if p.consignment is not None}
        notes = packing_data_notes(list(batches.values()), cover, all_data)


        packed_lines = fetch_packed_packages(
            db, works, product_category, business_type, customer,
            packing_from, packing_to, search,
            period_from, period_to, date_field,
        )


        customer_display = display_names(
            p.consignment.order_group.customer_name
            for p in all_packages
            if p.consignment is not None
        )

        statuses = set()
        works_list = set()
        categories = set()
        business_types = set()
        customers = set()
        for p in all_packages:
            order = p.consignment
            if order:
                
                if order.packing_status:
                    statuses.add(order.packing_status)
                works_list.update(order.packing_works or [])
                
                
                group = order.order_group
                if group.department:
                    categories.add(group.department)
                if group.order_type:
                    business_types.add(group.order_type)


                label = customer_label(group.customer_name, customer_display)
                if label:
                    customers.add(label)

        data = {
            **serialize_packing(
                packages, cover, notes, packed_lines,


                batches_ever_by_group=batching.group_batch_counts(
                    db, {p.consignment.order_group_id
                         for p in list(packages) + list(packed_lines) if p.consignment}),
            ),
            "period": serialize_period(period_from, period_to, period_kind),
            "date_field": date_field or PACKING_DATE_DEFAULT,
            "date_field_options": PACKING_DATE_OPTIONS,
            "statuses": sorted(statuses),
            "works": sorted(works_list),
            "product_categories": sorted(categories),
            "business_types": sorted(business_types),
            "customers": sorted(customers),
        }
        return {"status_code": 200, "detail": "Packing dashboard fetched", "data": data}

    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        logger.exception("Unhandled error in app.dashboard.logistics.routes.logistics_dashboard")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()


@router.get("/transport")
def transport_dashboard(
    request : Request,
    status : Optional[list[str]] = Query(None),
    movement_type : Optional[list[str]] = Query(None),
    source : Optional[list[str]] = Query(None),
    payment_status : Optional[list[str]] = Query(None),
    transporter : Optional[list[str]] = Query(None),
    customer : Optional[list[str]] = Query(None),
    province : Optional[list[str]] = Query(None),
    exec_from : Optional[date] = None,
    exec_to : Optional[date] = None,
    search : Optional[str] = None,
    date_from : Optional[date] = None,
    date_to : Optional[date] = None,
    
    
    all_data : bool = False,
    
    date_field : Optional[str] = None,
    ):

    db = SessionLocal()
    try:
        authorize(authenticate(request), CAN_VIEW_LOGISTICS_DASHBOARD, db)

        all_jobs = fetch_trucking(db)
        period_from, period_to, period_kind = resolve_period(date_from, date_to, all_data=all_data)

        jobs = fetch_filtered_trucking(
            db, movement_type, source, payment_status, transporter,
            exec_from, exec_to, search,
            period_from, period_to, date_field,
        )

        cover = transport_coverage(db, period_from, period_to, date_field)
        typed = sum(1 for j in jobs if j.movement_type)
        freighted = sum(1 for j in jobs if j.actual_freight is not None)
        subject = "trips" if all_data else "trips in this period"
        notes = collect(
            None if all_data else coverage_note(
                cover["rows_dated"], cover["rows_total"], "trucking trips",
                cover["date_field"],
            ),
            coverage_note(
                typed, len(jobs), subject, "a movement type",
                "Those sit in the Unclassified bucket rather than being folded "
                "into Inbound or Outbound, which cannot be inferred.",
            ),
            coverage_note(
                freighted, len(jobs), subject, "a freight figure",
                "Cost totals cover only the trips that recorded one.",
            ),
        )


        links = logistics_links(db, all_jobs)

        
        if status:
            wanted = set(status)
            jobs = [j for j in jobs if transport_status(j) in wanted]
        if customer:
            wanted = set(customer)
            jobs = [j for j in jobs if job_customer(j, links) in wanted]
        if province:
            wanted = set(province)
            jobs = [j for j in jobs if job_province(j, links) in wanted]

        movement_types = set()
        sources = set()
        payment_statuses = set()
        transporters = set()
        customers = set()
        provinces = set()
        for j in all_jobs:
            if j.movement_type:
                movement_types.add(j.movement_type)
            if j.source:
                sources.add(j.source)
            if j.payment_term:
                payment_statuses.add(j.payment_term)
            if j.transporter_name:
                transporters.add(j.transporter_name)
            c = job_customer(j, links)
            if c:
                customers.add(c)
            p = job_province(j, links)
            if p:
                provinces.add(p)

        data = {
            **serialize_transport(jobs, cover, notes),
            "period": serialize_period(period_from, period_to, period_kind),
            "date_field": date_field or TRANSPORT_DATE_DEFAULT,
            "date_field_options": TRANSPORT_DATE_OPTIONS,


            "statuses": TRANSPORT_STATUSES,
            
            
            "movement_types": sorted(movement_types) + [UNCLASSIFIED],
            "sources": sorted(sources),
            "payment_statuses": sorted(payment_statuses),
            "transporters": sorted(transporters),
            "customers": sorted(customers),
            "provinces": sorted(provinces),
        }
        return {"status_code": 200, "detail": "Transport dashboard fetched", "data": data}

    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        logger.exception("Unhandled error in app.dashboard.logistics.routes.logistics_dashboard")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
    finally:
        db.close()
