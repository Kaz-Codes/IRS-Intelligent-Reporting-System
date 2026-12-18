from datetime import date

from sqlalchemy import func, select

from app.dashboard.imports.helpers import _line_query, source_coverage
from app.dashboard.kpis.version import KPIS_IMPORTS_PAYLOAD_VERSION
from app.dashboard.kpis.imports import calculations as calc
from app.dashboard.kpis.imports import insights as ins
from app.dashboard.kpis.imports import references as refs
from app.dashboard.period import resolve_period, serialize_period
from app.imports.models import Consignment, ConsignmentBatchGroup, ConsignmentOrderItem
from app.imports.order_view import consignment_number_from, reference_label_from
from app.masters.models import Supplier
from app.dashboard.shafts import is_shaft_line


def fetch_lines(db, countries=None, suppliers=None):


    q = _line_query().add_columns(
        ConsignmentOrderItem.required_date.label("required"),
        ConsignmentOrderItem.requisition_date.label("requisition"),
        ConsignmentOrderItem.specification.label("specification"),
        Consignment.eta_works.label("header_eta_works"),
        Consignment.etd.label("etd"),
        Consignment.eta.label("port_eta"),
        Consignment.gate_out_date.label("gate_out"),
        Consignment.pkr_total.label("pkr_total"),
        ConsignmentBatchGroup.origin.label("origin"),
        
        is_shaft_line().label("is_shaft"),
    )
    if countries:
        q = q.where(ConsignmentBatchGroup.origin.in_(countries))
    if suppliers:
        q = q.where(Supplier.name.in_(suppliers))

    out = []
    for r in db.execute(q).all():
        out.append({
            "line_id": r.id, "consignment_id": r.consignment_id,
            "reference": reference_label_from(
                r.payment_instrument, r.instrument_number,
                r.founding_consignment_id, r.batches_ever, r.batch_sequence),
            "number": consignment_number_from(
                r.founding_consignment_id, r.batches_ever, r.batch_sequence),
            "supplier": r.supplier, "origin": r.origin, "status": r.current_status,
            "item_name": r.item_name, "specification": r.specification,
            "uom": r.unit_of_measurement, "is_shaft": bool(r.is_shaft),
            "quantity": r.quantity, "period_eta": r.period_eta, "eta_works": r.header_eta_works,
            "etd": r.etd, "port_eta": r.port_eta, "gate_out": r.gate_out,
            "required": r.required, "requisition": r.requisition,
            "value": r.value, "pkr_total": r.pkr_total,
        })
    return out


def option_lists(db):
    countries = sorted(v for (v,) in db.execute(
        select(ConsignmentBatchGroup.origin)
        .where(ConsignmentBatchGroup.is_deleted.is_(False)).distinct()).all() if v)
    suppliers = sorted(v for (v,) in db.execute(
        select(Supplier.name).join(ConsignmentBatchGroup,
                                   ConsignmentBatchGroup.supplier_id == Supplier.id)
        .where(ConsignmentBatchGroup.is_deleted.is_(False)).distinct()).all() if v)
    return countries, suppliers


def assemble(lines, date_from, date_to, today):


    tabs = {}
    for tab in ("shafts", "all"):
        block = calc.build_tab(lines, tab, date_from, date_to, today)
        block["insights"] = ins.tab_insights(block)
        
        block["refs"] = refs.build_refs(lines, tab, date_from, date_to, today)
        tabs[tab] = block
    return {
        "payload_version": KPIS_IMPORTS_PAYLOAD_VERSION,
        "tabs": tabs,
        "grace_days": calc.DELAY_GRACE_DAYS,
        "stages": [{"stage": s, "statuses": calc.st.STATUSES_BY_STAGE[s]} for s in calc.st.STAGES],
        "reference_page_size": refs.PAGE_SIZE,
        "today": today,
    }


def gather(db, date_from=None, date_to=None, countries=None, suppliers=None, today=None):
    p_from, p_to, kind = resolve_period(date_from, date_to)
    today = today or date.today()
    lines = fetch_lines(db, countries, suppliers)
    
    
    payload = assemble(lines, p_from, p_to, today)
    all_countries, all_suppliers = option_lists(db)
    payload.update({
        "period": serialize_period(p_from, p_to, kind),
        "coverage": source_coverage(db, p_from, p_to, None),
        "filters": {"countries": countries or [], "suppliers": suppliers or []},
        "countries": all_countries, "suppliers": all_suppliers,
    })
    return payload
