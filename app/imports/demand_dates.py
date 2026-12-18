from sqlalchemy import func, select

from app.imports.models import Consignment, ConsignmentItem, ConsignmentOrderItem


EARLIEST_REQUIRED_DATE = (
    select(func.min(ConsignmentOrderItem.required_date))
    .select_from(ConsignmentItem)
    .join(ConsignmentOrderItem,
          ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
    .where(ConsignmentItem.consignment_id == Consignment.id)
    .where(ConsignmentItem.is_deleted.is_(False))
    .where(ConsignmentOrderItem.is_deleted.is_(False))
    .correlate(Consignment)
    .scalar_subquery()
)


def _earliest(consignment, field):
    dates = [
        getattr(line.order_item, field)
        for line in (consignment.items or [])
        if not line.is_deleted
        and line.order_item is not None
        and not line.order_item.is_deleted
        and getattr(line.order_item, field) is not None
    ]

    return min(dates) if dates else None


def earliest_required_date(consignment):

    return _earliest(consignment, "required_date")


def earliest_requisition_date(consignment):


    return _earliest(consignment, "requisition_date")


def line_required_date(line):


    order_item = getattr(line, "order_item", None)
    return order_item.required_date if order_item is not None else None


def line_requisition_date(line):


    order_item = getattr(line, "order_item", None)
    return order_item.requisition_date if order_item is not None else None
