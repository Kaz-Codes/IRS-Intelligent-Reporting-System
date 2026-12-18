import logging
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import String, and_, cast, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.dashboard.inventory.calculations import (
    BELOW_REORDER, MOVE_FAST, MOVE_SLOW, derive_movement, derive_stock_status,
)
from app.dashboard.inventory.helpers import issuance_windows, reorder_level_map
from app.enums import ItemRank
from app.imports.helpers import STAGE_GROUPS
from app.imports.models import Consignment, ConsignmentBatchGroup, Payment
from app.imports.order_view import reference_label_from
from app.loading.schemas.stores_schemas import Stock
from app.masters.models import Item
from app.notifications.emit import emit
from app.notifications.models import NotificationEvent, NotificationState

logger = logging.getLogger(__name__)


REORDER_HYSTERESIS = Decimal("1.05")

CLEARANCE_AGING_DAYS = 7
DEMURRAGE_WARNING_HOURS = 48
PAYMENT_OVERDUE_DAYS = 0
TRUCKING_REQUEST_AGED_DAYS = 3


PACKING_ALLOWANCE_DAYS = 1
MARKETING_ALLOWANCE_DAYS = 7


GATE_OUT_LOOKBACK_DAYS = 7


MAX_EVENTS_PER_CHECK = 200


CRITICAL_RANKS = [ItemRank.A.value, ItemRank.B.value]


BELOW, ABOVE = "below", "above"
OUT, IN_STOCK = "out", "in_stock"
OPEN, CLEAR = "open", "clear"

PACKING_LATE, MARKETING_LATE = "packing_late", "marketing_late"


REPORTED = "reported"


ALERTING_STATES = (BELOW, OUT, OPEN, PACKING_LATE, MARKETING_LATE)


SPEC_UNKNOWN = "spec not on file"


@dataclass
class Crossing:


    state_key: str
    state_value: str
    
    
    alert: bool
    payload: dict = field(default_factory=dict)
    entity_type: str = None
    entity_id: int = None
    branch: str = None


def _upsert_states(db, crossings):


    if not crossings:
        return

    now = datetime.now(timezone.utc)

    statement = pg_insert(NotificationState).values([
        {
            "state_key": c.state_key,
            "state_value": c.state_value,
            "last_changed_at": now,
        }
        for c in crossings
    ])

    db.execute(
        statement.on_conflict_do_update(
            index_elements=["state_key"],
            set_={
                "state_value": statement.excluded.state_value,
                "last_changed_at": statement.excluded.last_changed_at,
            },
        )
    )
    db.commit()


def _commit_crossings(db, event_type, crossings, today):

    alerts = [c for c in crossings if c.alert]

    if len(alerts) > MAX_EVENTS_PER_CHECK:


        logger.warning(
            "Notification runaway guard: %s produced %s crossings in one pass "
            "(limit %s) — grouped into a single event",
            event_type, len(alerts), MAX_EVENTS_PER_CHECK,
        )
        emit(
            db,
            event_type,
            payload={
                "count": len(alerts),
                "event_label": event_type,
            },
            variant="grouped",
            dedupe_key=_dedupe_key(event_type, "grouped", today),
        )
        raised = 1

    else:
        for crossing in alerts:
            emit(
                db,
                event_type,
                payload=crossing.payload,
                entity_type=crossing.entity_type,
                entity_id=crossing.entity_id,
                branch=crossing.branch,


                dedupe_key=_dedupe_key(event_type, crossing.state_key, today),
            )
        raised = len(alerts)

    _upsert_states(db, crossings)

    if crossings:
        logger.info(
            "%s: %s crossing(s), %s event(s) raised",
            event_type, len(crossings), raised,
        )

    return raised


def _dedupe_key(event_type, state_key, day):
    return f"{event_type}:{state_key}:{day.isoformat()}"


def _state_key_from_dedupe(dedupe_key):


    if not dedupe_key:
        return None

    parts = dedupe_key.split(":")

    if len(parts) < 3:
        return None

    return ":".join(parts[1:-1])


def _state_key_sql(prefix, *parts):

    pieces = [prefix]

    for part in parts:
        pieces.extend([":", part])

    return func.concat(*pieces)


def _crossing_filter(state_column, entering, leaving, alert_state):


    return or_(
        and_(entering, or_(state_column.is_(None), state_column != alert_state)),
        and_(leaving, state_column == alert_state),
    )


def _crossing_state(stored, entering, leaving, alert_state, clear_state):


    if entering and stored != alert_state:
        return alert_state

    if leaving and stored == alert_state:
        return clear_state

    return None


def _spec(value):
    return value if (value and str(value).strip()) else SPEC_UNKNOWN


def item_label(master_name, item_code):


    if master_name is not None and str(master_name).strip():
        return str(master_name).strip()
    return f"Item {item_code}"


REORDER_LEVEL_UNSET = "not set"


def reorder_label(level):

    return REORDER_LEVEL_UNSET if level is None else level


def stock_payload(row, reorder_level, **extra):


    return {
        "item_name": item_label(row.master_name, row.item_code),
        "item_code": row.item_code,
        "specification": _spec(row.default_specification),
        "branch": row.branch,
        "available_qty": row.available_qty,
        "reorder_level": reorder_label(reorder_level),
        "rank": row.rank,
        **extra,
    }


def _effective_reorder_level(reorder_levels, item_code, branch, stored_level):


    level = reorder_levels.get((item_code, branch))

    if level is None:
        level = stored_level

    return level


def check_below_reorder(db, today):


    reorder_levels = reorder_level_map(db)

    key = _state_key_sql("reorder", Stock.item_code, Stock.branch)

    rows = db.execute(
        select(
            key.label("state_key"),
            Stock.item_code, Stock.branch,
            Stock.available_qty, Stock.reorder_level, Stock.rank,
            
            
            Item.name.label("master_name"),
            Item.default_specification,
            NotificationState.state_value,
        )
        .select_from(Stock)
        .outerjoin(Item, Item.item_code == Stock.item_code)
        .outerjoin(NotificationState, NotificationState.state_key == key)
        .where(Stock.item_code.isnot(None), Stock.branch.isnot(None))
        .where(Stock.available_qty.isnot(None))
        .where(Stock.rank.in_(CRITICAL_RANKS))
    ).all()

    crossings = []

    for r in rows:
        level = _effective_reorder_level(
            reorder_levels, r.item_code, r.branch, r.reorder_level,
        )

        
        if level is None or level <= 0:
            continue


        is_below = derive_stock_status(r.available_qty, level) == BELOW_REORDER
        recovered = (r.available_qty or Decimal("0")) > level * REORDER_HYSTERESIS

        state = _crossing_state(r.state_value, is_below, recovered, BELOW, ABOVE)

        if state is None:
            continue

        crossings.append(Crossing(
            state_key=r.state_key,
            state_value=state,
            alert=(state == BELOW),
            branch=r.branch,
            entity_type="stock_item",
            payload=stock_payload(r, level),
        ))

    return _commit_crossings(db, "inventory.below_reorder", crossings, today)


def check_stockout(db, today):
    key = _state_key_sql("stockout", Stock.item_code, Stock.branch)

    entering = Stock.available_qty <= 0
    leaving = Stock.available_qty > 0

    rows = db.execute(
        select(
            key.label("state_key"),
            Stock.item_code, Stock.branch,
            Stock.available_qty, Stock.reorder_level, Stock.rank,
            Item.name.label("master_name"),
            Item.default_specification,
            NotificationState.state_value,
            entering.label("is_out"),
        )
        .select_from(Stock)
        .outerjoin(Item, Item.item_code == Stock.item_code)
        .outerjoin(NotificationState, NotificationState.state_key == key)
        .where(Stock.item_code.isnot(None), Stock.branch.isnot(None))
        .where(Stock.available_qty.isnot(None))
        .where(Stock.rank.in_(CRITICAL_RANKS))
        .where(_crossing_filter(NotificationState.state_value, entering, leaving, OUT))
    ).all()

    if not rows:
        return 0


    windows, _ = issuance_windows(db)


    reorder_levels = reorder_level_map(db)

    crossings = []

    for r in rows:
        if r.is_out:
            issued = windows.get((r.item_code, r.branch), {})
            movement = derive_movement(
                issued.get("v3"), issued.get("v12"), r.available_qty,
            )


            if movement not in (MOVE_FAST, MOVE_SLOW):
                crossings.append(Crossing(r.state_key, OUT, alert=False))
                continue

            crossings.append(Crossing(
                state_key=r.state_key,
                state_value=OUT,
                alert=True,
                branch=r.branch,
                entity_type="stock_item",
                payload=stock_payload(
                    r,
                    _effective_reorder_level(
                        reorder_levels, r.item_code, r.branch, r.reorder_level,
                    ),
                    movement=movement,
                ),
            ))

        else:
            crossings.append(Crossing(r.state_key, IN_STOCK, alert=False))

    return _commit_crossings(db, "inventory.stockout", crossings, today)


def check_clearance_aging(db, today):
    clearance_statuses = STAGE_GROUPS["Clearance"]
    key = _state_key_sql("clearance_aging", cast(Consignment.id, String))


    since = func.coalesce(Consignment.effective_date, Consignment.eta)
    cutoff = today - timedelta(days=CLEARANCE_AGING_DAYS)

    entering = and_(since.isnot(None), since <= cutoff)
    leaving = or_(since.is_(None), since > cutoff)

    rows = db.execute(
        select(
            key.label("state_key"),
            Consignment.id, ConsignmentBatchGroup.instrument_number,
            
            ConsignmentBatchGroup.payment_instrument,


            ConsignmentBatchGroup.founding_consignment_id,
            ConsignmentBatchGroup.batches_ever,
            Consignment.batch_sequence,
            Consignment.current_status, since.label("since"),
            NotificationState.state_value,
            entering.label("is_aging"),
        )
        .select_from(Consignment)


        .join(ConsignmentBatchGroup,
              ConsignmentBatchGroup.id == Consignment.batch_group_id)
        .outerjoin(NotificationState, NotificationState.state_key == key)
        .where(Consignment.is_deleted == False)  # noqa: E712
        .where(Consignment.current_status.in_(clearance_statuses))
        .where(Consignment.gate_out_date.is_(None))
        .where(_crossing_filter(NotificationState.state_value, entering, leaving, OPEN))
    ).all()

    crossings = []

    for r in rows:
        if not r.is_aging:
            crossings.append(Crossing(r.state_key, CLEAR, alert=False))
            continue

        crossings.append(Crossing(
            state_key=r.state_key,
            state_value=OPEN,
            alert=True,
            entity_type="consignment",
            entity_id=r.id,
            payload={
                "reference": reference_label_from(
                        r.payment_instrument, r.instrument_number,
                        r.founding_consignment_id, r.batches_ever,
                        r.batch_sequence),
                "status": r.current_status,
                "days_in_clearance": (today - r.since).days if r.since else "?",
                "port": "port",
                "clearing_agent": "the clearing agent",
            },
        ))

    return _commit_crossings(db, "imports.clearance_aging", crossings, today)


def check_demurrage_risk(db, today):
    key = _state_key_sql("demurrage", cast(Consignment.id, String))


    warn_on = today + timedelta(hours=DEMURRAGE_WARNING_HOURS)
    demurrage_starts = Consignment.eta + Consignment.free_days_allowed

    entering = demurrage_starts <= warn_on
    leaving = demurrage_starts > warn_on

    rows = db.execute(
        select(
            key.label("state_key"),
            Consignment.id, ConsignmentBatchGroup.instrument_number,
            ConsignmentBatchGroup.payment_instrument,


            ConsignmentBatchGroup.founding_consignment_id,
            ConsignmentBatchGroup.batches_ever,
            Consignment.batch_sequence,
            Consignment.eta, Consignment.free_days_allowed,
            NotificationState.state_value,
            entering.label("at_risk"),
        )
        .select_from(Consignment)


        .join(ConsignmentBatchGroup,
              ConsignmentBatchGroup.id == Consignment.batch_group_id)
        .outerjoin(NotificationState, NotificationState.state_key == key)
        .where(Consignment.is_deleted == False)  # noqa: E712
        .where(Consignment.eta.isnot(None))
        .where(Consignment.free_days_allowed.isnot(None))
        .where(Consignment.gate_out_date.is_(None))
        .where(_crossing_filter(NotificationState.state_value, entering, leaving, OPEN))
    ).all()

    crossings = []

    for r in rows:
        if not r.at_risk:
            crossings.append(Crossing(r.state_key, CLEAR, alert=False))
            continue

        starts = r.eta + timedelta(days=int(r.free_days_allowed or 0))
        crossings.append(Crossing(
            state_key=r.state_key,
            state_value=OPEN,
            alert=True,
            entity_type="consignment",
            entity_id=r.id,
            payload={
                "reference": reference_label_from(
                        r.payment_instrument, r.instrument_number,
                        r.founding_consignment_id, r.batches_ever,
                        r.batch_sequence),
                "free_days_left": max((starts - today).days, 0),
                "port": "port",
                "arrived_on": r.eta.isoformat(),
                "demurrage_starts": starts.isoformat(),
            },
        ))

    return _commit_crossings(db, "imports.demurrage_risk", crossings, today)


def check_payment_overdue(db, today):


    key = _state_key_sql("payment_overdue", cast(Payment.id, String))
    cutoff = today - timedelta(days=PAYMENT_OVERDUE_DAYS)

    entering = Payment.retirement_date < cutoff
    leaving = Payment.retirement_date >= cutoff

    rows = db.execute(
        select(
            key.label("state_key"),
            Payment.id, Payment.retirement_date,
            
            
            ConsignmentBatchGroup.founding_consignment_id.label("consignment_id"),
            ConsignmentBatchGroup.instrument_number,
            ConsignmentBatchGroup.payment_instrument,


            ConsignmentBatchGroup.founding_consignment_id,
            ConsignmentBatchGroup.batches_ever,
            Consignment.batch_sequence,
            NotificationState.state_value,
            entering.label("is_overdue"),
        )
        .select_from(Payment)


        .join(ConsignmentBatchGroup,
              ConsignmentBatchGroup.id == Payment.batch_group_id)


        .join(Consignment,
              Consignment.id == ConsignmentBatchGroup.founding_consignment_id)
        .outerjoin(NotificationState, NotificationState.state_key == key)
        .where(Payment.is_deleted == False)  # noqa: E712


        .where(ConsignmentBatchGroup.is_deleted == False)  # noqa: E712
        .where(Payment.retirement_date.isnot(None))
        .where(func.lower(func.coalesce(Payment.status, "")) != "paid")
        .where(_crossing_filter(NotificationState.state_value, entering, leaving, OPEN))
    ).all()

    crossings = []

    for r in rows:
        if not r.is_overdue:
            crossings.append(Crossing(r.state_key, CLEAR, alert=False))
            continue

        crossings.append(Crossing(
            state_key=r.state_key,
            state_value=OPEN,
            alert=True,
            entity_type="consignment",
            entity_id=r.consignment_id,
            payload={
                "instrument": r.payment_instrument or "Payment",
                "instrument_number": r.instrument_number or "",
                "reference": reference_label_from(
                    r.payment_instrument, r.instrument_number,
                    r.founding_consignment_id, r.batches_ever,
                    r.batch_sequence),
                "supplier": "the supplier",
                "due_date": r.retirement_date.isoformat(),
                "days_overdue": (today - r.retirement_date).days,
            },
        ))

    return _commit_crossings(db, "imports.payment_overdue", crossings, today)


def check_detention_risk(db, today):


    return 0


IN_FACTORY_STATUSES = ("Under Production", "Under Packing", "Under Shipping Arrangement")


def dispatch_delays(first_rfd, packing_date, gate_out, today):


    if first_rfd is None:
        return None, None, None

    end = gate_out or today
    total = max((end - first_rfd).days, 0)

    if packing_date is None:
        
        
        return total, 0, total

    packing = (packing_date - first_rfd).days
    
    
    packing_part = min(max(packing, 0), total)
    return packing, total - packing_part, total


def dispatch_delay_state(first_rfd, packing_date, today):


    if first_rfd is None:
        return CLEAR
    packing, marketing, _total = dispatch_delays(first_rfd, packing_date, None, today)

    if packing_date is None:
        return PACKING_LATE if packing > PACKING_ALLOWANCE_DAYS else CLEAR
    return MARKETING_LATE if marketing > MARKETING_ALLOWANCE_DAYS else CLEAR


def _batch_rows(db, *conditions):


    from app.logistics.batching import mo_display
    from app.logistics.models import LogisticsConsignment, LogisticsOrderGroup

    batches_ever = (
        select(func.count(LogisticsConsignment.id))
        .where(LogisticsConsignment.order_group_id == LogisticsOrderGroup.id)
        .correlate(LogisticsOrderGroup)
        .scalar_subquery()
    )
    rows = db.execute(
        select(
            LogisticsConsignment.id, LogisticsConsignment.batch_no,
            LogisticsConsignment.first_rfd_date, LogisticsConsignment.packing_date,
            LogisticsConsignment.gate_out_date,
            LogisticsOrderGroup.mo_no, LogisticsOrderGroup.customer_name,
            batches_ever.label("batches_ever"),
        )
        .join(LogisticsOrderGroup, LogisticsOrderGroup.id == LogisticsConsignment.order_group_id)
        .where(LogisticsConsignment.is_deleted == False)  # noqa: E712
        .where(LogisticsConsignment.first_rfd_date.isnot(None))
        .where(*conditions)
    ).all()

    def label(r):
        return mo_display(r.mo_no, r.batches_ever, r.batch_no) or f"Order #{r.id}"

    return rows, label


def _stored_states(db, keys):
    if not keys:
        return {}
    return dict(db.execute(
        select(NotificationState.state_key, NotificationState.state_value)
        .where(NotificationState.state_key.in_(keys))
    ).all())


def _delay_payload(r, label, today):
    packing, marketing, total = dispatch_delays(r.first_rfd_date, r.packing_date, r.gate_out_date, today)
    return {
        "mo": label(r),
        "customer": r.customer_name or "the customer",
        "first_rfd": r.first_rfd_date.isoformat(),
        "packing_date": r.packing_date.isoformat() if r.packing_date else "—",
        "gate_out_date": r.gate_out_date.isoformat() if r.gate_out_date else "—",
        
        "packing_delay": max(packing or 0, 0),
        "marketing_delay": marketing or 0,
        "total_delay": total or 0,
    }


def check_dispatch_delay(db, today):


    from app.logistics.models import LogisticsConsignment

    rows, label = _batch_rows(
        db,
        LogisticsConsignment.gate_out_date.is_(None),
        LogisticsConsignment.current_status.in_(IN_FACTORY_STATUSES),
    )
    keys = [f"dispatch_delay:{r.id}" for r in rows]
    stored = _stored_states(db, keys)

    by_event = {"logistics.packing_late": [], "logistics.marketing_late": []}
    silent = []
    for r, key in zip(rows, keys):
        state = dispatch_delay_state(r.first_rfd_date, r.packing_date, today)
        was = stored.get(key)
        if state == was or (state == CLEAR and was is None):
            continue
        if state == CLEAR:
            silent.append(Crossing(key, CLEAR, alert=False))      
            continue
        event = "logistics.packing_late" if state == PACKING_LATE else "logistics.marketing_late"
        by_event[event].append(Crossing(
            state_key=key, state_value=state, alert=True,
            entity_type="logistics_order", entity_id=r.id,
            payload=_delay_payload(r, label, today),
        ))

    raised = sum(_commit_crossings(db, event, crossings, today) for event, crossings in by_event.items())
    _upsert_states(db, silent)
    return raised


def check_gate_out_delay(db, today):


    from app.logistics.models import LogisticsConsignment

    rows, label = _batch_rows(
        db,
        LogisticsConsignment.gate_out_date.isnot(None),
        LogisticsConsignment.gate_out_date >= today - timedelta(days=GATE_OUT_LOOKBACK_DAYS),
        LogisticsConsignment.gate_out_date <= today,
    )
    keys = [f"gate_out_delay:{r.id}" for r in rows]
    stored = _stored_states(db, keys)

    crossings = []
    for r, key in zip(rows, keys):
        if stored.get(key) == REPORTED:
            continue
        payload = _delay_payload(r, label, today)
        if payload["total_delay"] <= 0:
            continue
        crossings.append(Crossing(
            state_key=key, state_value=REPORTED, alert=True,
            entity_type="logistics_order", entity_id=r.id, payload=payload,
        ))
    return _commit_crossings(db, "logistics.gate_out_delay", crossings, today)


def check_request_aged(db, today):


    from app.cross_module import derive_open_requests

    requests = derive_open_requests(db)


    keys = [f"aged:{r['source']}:{r['source_ref']}" for r in requests]

    stored = {}

    if keys:
        stored = dict(db.execute(
            select(NotificationState.state_key, NotificationState.state_value)
            .where(NotificationState.state_key.in_(keys))
        ).all())

    crossings = []

    for request, key in zip(requests, keys):
        days_open = request.get("days_open")

        if days_open is None:
            continue

        aged = days_open > TRUCKING_REQUEST_AGED_DAYS
        was = stored.get(key)

        if aged and was != OPEN:
            crossings.append(Crossing(
                state_key=key,
                state_value=OPEN,
                alert=True,
                entity_type=(
                    "consignment" if request["source"] == "from-import-fob"
                    else "logistics_order"
                ),
                entity_id=int(request["source_ref"]) if str(request["source_ref"]).isdigit() else None,
                payload={
                    "label": request.get("label") or request["source_ref"],
                    "days_open": days_open,
                    "source_ref": request["source_ref"],
                },
            ))

        elif not aged and was == OPEN:
            crossings.append(Crossing(key, CLEAR, alert=False))

    return _commit_crossings(db, "trucking.request_aged", crossings, today)


CHECKS = [
    ("inventory.below_reorder", check_below_reorder),
    ("inventory.stockout", check_stockout),
    ("imports.clearance_aging", check_clearance_aging),
    ("imports.demurrage_risk", check_demurrage_risk),
    ("imports.payment_overdue", check_payment_overdue),
    ("logistics.detention_risk", check_detention_risk),
    ("logistics.dispatch_delay", check_dispatch_delay),
    ("logistics.gate_out_delay", check_gate_out_delay),
    ("trucking.request_aged", check_request_aged),
]


def reconcile_state(db, retention_days):

    alerting = db.execute(
        select(NotificationState.id, NotificationState.state_key)
        .where(NotificationState.state_value.in_(ALERTING_STATES))
    ).all()

    if not alerting:
        return 0

    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)


    vouched = {
        key
        for key in (
            _state_key_from_dedupe(d)
            for d in db.execute(
                select(NotificationEvent.dedupe_key)
                .where(NotificationEvent.dedupe_key.isnot(None))
                .where(NotificationEvent.created_at >= cutoff)
            ).scalars()
        )
        if key
    }

    orphaned = [row_id for row_id, state_key in alerting if state_key not in vouched]

    if not orphaned:
        logger.info(
            "Notification state reconciled: %s alerting row(s), all accounted for",
            len(alerting),
        )
        return 0

    db.execute(delete(NotificationState).where(NotificationState.id.in_(orphaned)))
    db.commit()

    logger.warning(
        "Notification state reconciled: reset %s of %s alerting row(s) whose "
        "event no longer exists — those conditions will re-raise on the next scan",
        len(orphaned), len(alerting),
    )

    return len(orphaned)


def run_all(db):


    today = date.today()
    total = 0

    for name, check in CHECKS:
        try:
            total += check(db, today)

        except Exception:
            db.rollback()
            logger.exception(
                "Threshold check %s failed; continuing with the rest", name
            )

    return total
