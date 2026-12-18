from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.imports.models import (
    Consignment, ConsignmentBatchGroup, ConsignmentItem, ConsignmentOrderItem,
)
from app.logistics.models import LogisticsOrderGroup
from app.masters.models import HsCode, Item, Port
from app.trucking.models import TruckingConsignment


def parse_payload(schema, payload):
    try:
        return schema(**payload)

    except ValidationError as e:
        raise HTTPException(
            status_code=422,
            detail=[
                {
                    "field": ".".join(str(part) for part in error["loc"]),
                    "message": error["msg"]
                }
                for error in e.errors()
            ]
        )


def search_items(db, q, limit):
    query = select(Item).where(Item.is_active == True)

    if q:
        pattern = "%" + q.strip() + "%"
        query = query.where(
            or_(
                Item.name.ilike(pattern),
                Item.item_code.ilike(pattern),
            )
        )

    query = query.options(
        selectinload(Item.hs_codes)
    ).order_by(Item.name).limit(limit)

    return db.execute(query).scalars().all()


def search_ports(db, q, limit, port_type=None, used_as=None):
    query = select(Port).where(Port.is_active == True)

    if q:
        query = query.where(Port.name.ilike("%" + q.strip() + "%"))

    if port_type:
        query = query.where(Port.port_type == port_type)

    if used_as:
        query = query.where(or_(Port.used_as == used_as, Port.used_as == "Both"))

    return db.execute(query.order_by(Port.name).limit(limit)).scalars().all()


def get_row(model, row_id, db):
    row = db.execute(
        select(model).where(model.id == row_id)
    ).scalar_one_or_none()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Record not found"
        )

    return row


def check_unique(model, field, value, db, ignore_id=None):
    if value is None:
        return

    column = getattr(model, field)

    query = select(model).where(column == value)

    if ignore_id is not None:
        query = query.where(model.id != ignore_id)

    clash = db.execute(query).scalar_one_or_none()

    if clash is not None:
        raise HTTPException(
            status_code=400,
            detail="A record with this " + field + " already exists"
        )


def used_counts(master, ids, db):
    counts = {row_id: 0 for row_id in ids}

    if not ids:
        return counts


    if master == "supplier":
        return _grouped_count(ConsignmentBatchGroup.supplier_id, ids, db, counts)

    if master == "branch":
        return _grouped_count(ConsignmentBatchGroup.works_branch_id, ids, db, counts)

    if master == "customer":


        rows = db.execute(
            select(
                LogisticsOrderGroup.customer_id,
                func.count(LogisticsOrderGroup.id),
            )
            .where(LogisticsOrderGroup.is_deleted == False)
            .where(LogisticsOrderGroup.customer_id.in_(ids))
            .group_by(LogisticsOrderGroup.customer_id)
        ).all()

        for row_id, count in rows:
            counts[row_id] = count

        return counts

    if master == "works":
        
        
        return counts


    if master == "agent":
        return _grouped_count(Consignment.clearing_agent_id, ids, db, counts)

    if master == "transporter":


        rows = db.execute(
            select(
                TruckingConsignment.transporter_id,
                func.count(TruckingConsignment.id),
            )
            .where(TruckingConsignment.is_deleted == False)
            .where(TruckingConsignment.transporter_id.in_(ids))
            .group_by(TruckingConsignment.transporter_id)
        ).all()

        for row_id, count in rows:
            counts[row_id] = count

        return counts

    if master == "port":
        rows = db.execute(
            select(Consignment.loading_port_id, Consignment.delivery_port_id)
            .where(Consignment.is_deleted == False)
            .where(
                or_(
                    Consignment.loading_port_id.in_(ids),
                    Consignment.delivery_port_id.in_(ids),
                )
            )
        ).all()

        for loading_id, delivery_id in rows:
            for port_id in {loading_id, delivery_id}:
                if port_id in counts:
                    counts[port_id] += 1

        return counts

    if master == "item":


        rows = db.execute(
            select(ConsignmentOrderItem.item_id, ConsignmentItem.consignment_id)
            .select_from(ConsignmentItem)
            .join(ConsignmentOrderItem,
                  ConsignmentOrderItem.id == ConsignmentItem.order_item_id)
            .join(Consignment, Consignment.id == ConsignmentItem.consignment_id)
            .where(Consignment.is_deleted == False)  # noqa: E712
            .where(ConsignmentOrderItem.item_id.in_(ids))
            .distinct()
        ).all()

        for item_id, _consignment_id in rows:
            if item_id in counts:
                counts[item_id] += 1

        return counts

    return counts


def _grouped_count(column, ids, db, counts):


    model = column.parent.class_
    rows = db.execute(
        select(column, func.count(model.id))
        .where(model.is_deleted == False)  # noqa: E712
        .where(column.in_(ids))
        .group_by(column)
    ).all()

    for row_id, count in rows:
        counts[row_id] = count

    return counts


def set_hs_codes(item, codes, db):
    wanted = []

    for code in codes:
        cleaned = code.strip()

        if cleaned and cleaned not in wanted:
            wanted.append(cleaned)

    existing = {row.code: row for row in item.hs_codes}

    for code, row in existing.items():
        if code not in wanted and row.is_active:
            row.is_active = False

    for code in wanted:
        if code in existing:
            existing[code].is_active = True
        else:
            db.add(HsCode(item_id=item.id, code=code))
