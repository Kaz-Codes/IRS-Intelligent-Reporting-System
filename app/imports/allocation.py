from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select

from app.imports.models import (
    Consignment, ConsignmentItem, ConsignmentOrderItem,
)


class AllocationError(Exception):


    status_code = 422


class OverAllocation(AllocationError):


    def __init__(self, overages):
        self.overages = overages
        parts = [
            f"{o['item'] or 'order line ' + str(o['order_item_id'])}: "
            f"{plain(o['allocated'])} allocated against {plain(o['ordered'])} "
            f"ordered (over by {plain(o['over'])})"
            for o in overages
        ]
        super().__init__(
            "More has been allocated than the order holds. " + "; ".join(parts)
        )


class OrderLineHasNoQuantity(AllocationError):


    def __init__(self, lines):
        self.lines = lines
        names = ", ".join(
            (name or f"order line {line_id}") for line_id, name in lines
        )
        super().__init__(
            f"Nothing has been ordered on {names}, so there is nothing to "
            f"allocate. Set the ordered quantity on the item first, then create "
            f"the batch."
        )


class UnknownOrderLine(AllocationError):


    def __init__(self, order_item_id):
        self.order_item_id = order_item_id
        super().__init__(
            f"Order line {order_item_id} does not belong to this order. A batch "
            f"can only allocate against the items its own order bought."
        )


def plain(value):

    if value is None:
        return "0"
    quantised = Decimal(value).normalize()
    if quantised == quantised.to_integral_value():
        quantised = quantised.quantize(Decimal(1))
    return f"{quantised:f}"


def lock_order_lines(db, group_id):


    return list(db.execute(
        select(ConsignmentOrderItem)
        .where(ConsignmentOrderItem.batch_group_id == group_id)
        .order_by(ConsignmentOrderItem.id)
        .with_for_update()
    ).scalars().all())


def allocation_totals(db, group_id):


    rows = db.execute(
        select(
            ConsignmentItem.order_item_id,
            func.coalesce(func.sum(func.coalesce(ConsignmentItem.quantity, 0)), 0),
            func.count(ConsignmentItem.id),
        )
        .join(Consignment, Consignment.id == ConsignmentItem.consignment_id)
        .join(ConsignmentOrderItem,
              ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
        .where(ConsignmentOrderItem.batch_group_id == group_id)
        .where(ConsignmentItem.is_deleted == False)   # noqa: E712
        .where(Consignment.is_deleted == False)       # noqa: E712
        .group_by(ConsignmentItem.order_item_id)
    ).all()

    return {oid: (Decimal(total), count) for oid, total, count in rows}


def reconcile_allocation(db, group_id):


    db.flush()

    locked = lock_order_lines(db, group_id)

    totals = allocation_totals(db, group_id)

    overages, summary = [], []

    for order_item in locked:
        allocated, live_lines = totals.get(order_item.id, (Decimal("0"), 0))
        ordered = order_item.ordered_quantity or Decimal("0")

        if allocated > ordered:
            overages.append({
                "order_item_id": order_item.id,
                "item": order_item.item_name,
                "ordered": ordered,
                "allocated": allocated,
                "over": allocated - ordered,
            })

        order_item.allocated_quantity = allocated


        should_be_deleted = live_lines == 0
        if should_be_deleted != order_item.is_deleted:
            order_item.is_deleted = should_be_deleted
            order_item.deleted_at = (
                datetime.now(timezone.utc) if should_be_deleted else None
            )

        summary.append({
            "order_item_id": order_item.id,
            "item": order_item.item_name,
            "item_code": order_item.item_code,
            "unit_of_measurement": order_item.unit_of_measurement,
            "ordered_quantity": ordered,
            "allocated_quantity": allocated,
            "outstanding_quantity": ordered - allocated,
        })

    if overages:
        raise OverAllocation(overages)

    return summary


def allocation_view(group):


    if group is None:
        return []

    out = []
    for order_item in sorted(group.order_items, key=lambda o: o.id):
        if order_item.is_deleted:
            continue
        ordered = order_item.ordered_quantity or Decimal("0")
        allocated = order_item.allocated_quantity or Decimal("0")
        out.append({
            "order_item_id": order_item.id,
            "item": order_item.item_name,
            "item_code": order_item.item_code,
            "unit_of_measurement": order_item.unit_of_measurement,
            "ordered_quantity": ordered,
            "allocated_quantity": allocated,
            "outstanding_quantity": ordered - allocated,
        })
    return out
