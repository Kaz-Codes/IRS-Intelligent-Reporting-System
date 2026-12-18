from sqlalchemy.inspection import inspect
from datetime import date

from app.imports.demand_dates import (
    earliest_required_date, line_required_date, line_requisition_date,
)
from app.imports.allocation import allocation_view
from app.imports.order_view import (
    consignment_number, line_effective_unit_price,
    order_branch, order_currency, order_exchange_rate, order_incoterm,
    order_instrument_number, order_origin, order_payment_instrument,
    order_rate_booked_on, order_rate_source, order_supplier, order_type,
    payment_reference,
    order_branch_name,
)


_ORDINALS = ["1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th"]


def build_system_remarks(consignment):
    parts = []

    
    eta_rows = sorted(
        [r for r in consignment.eta_revisions if r.eta_type == "eta"],
        key=lambda r: r.id,
    )
    if eta_rows:
        chain = []
        first = eta_rows[0].previous_eta or eta_rows[0].new_eta
        if first:
            chain.append(first)
        for r in eta_rows:
            if r.new_eta:
                chain.append(r.new_eta)
        
        seq = []
        for d in chain:
            if not seq or seq[-1] != d:
                seq.append(d)
        if len(seq) == 1:
            parts.append(f"ETA {seq[0]}.")
        elif len(seq) > 1:
            labelled = ", ".join(
                f"{_ORDINALS[i] if i < len(_ORDINALS) else str(i + 1) + 'th'} ETA {d}"
                for i, d in enumerate(seq)
            )
            parts.append(f"{labelled}.")

    
    if consignment.current_status:
        status_rows = sorted(
            consignment.status_updates,
            key=lambda u: (u.effective_date or date.min, u.id),
        )
        latest = status_rows[-1] if status_rows else None
        if latest and latest.effective_date:
            parts.append(f"Currently {consignment.current_status} since {latest.effective_date}.")
        else:
            parts.append(f"Currently {consignment.current_status}.")

    return " ".join(parts)


def serialize_consignment(consignment, db, include_change_history=True,
                          has_pending_allocation=None):
    

    data = {
        "id" : consignment.id,


        "batch_group_id" : consignment.batch_group_id,
        "batch_sequence" : consignment.batch_sequence,


        "has_pending_allocation" : has_pending_allocation,


        "consignment_number" : consignment_number(consignment) or None,
        "branch" : serialize_master(order_branch(consignment)),
        "supplier" : serialize_master(order_supplier(consignment)),


        "works" : order_branch_name(consignment),
        "clearing_agent" : serialize_master(consignment.clearing_agent),
        "loading_port" : serialize_master(consignment.loading_port),
        "delivery_port" : serialize_master(consignment.delivery_port),

        "items" : serialize_items(consignment.items),
        "eta_revisions" : serialize_many(consignment.eta_revisions),
        "status_updates" : serialize_many(consignment.status_updates),


        "insurance_amount" : (
            consignment.batch_group.insurance_amount
            if consignment.batch_group else None
        ),
        "payments" : serialize_many(
            consignment.batch_group.payments if consignment.batch_group else []
        ),


        "addenda" : serialize_many(
            consignment.batch_group.addenda if consignment.batch_group else []
        ),

        "created_by" : consignment.created_by.username if consignment.created_by else None,
        "created_by_id" : consignment.created_by_id if consignment.created_by_id else None,
        "created_at" : consignment.created_at,

        "origin" : order_origin(consignment),
        "po_date" : consignment.po_date,


        "required_date" : earliest_required_date(consignment),
        "currency" : order_currency(consignment),
        "consignment_type" : order_type(consignment),
        "incoterm" : order_incoterm(consignment),
        "mode_of_shipment" : consignment.mode_of_shipment,
        "etd" : consignment.etd,
        "eta" : consignment.eta,
        "eta_works" : consignment.eta_works,
        "cargo_readiness_date" : consignment.cargo_readiness_date,
        "payment_instrument" : order_payment_instrument(consignment),
        "instrument_number" : order_instrument_number(consignment),


        "payment_reference" : payment_reference(consignment) or None,
        "opening_or_retirement_date" : consignment.opening_or_retirement_date,
        "exchange_rate" : order_exchange_rate(consignment),
        "rate_booked_on" : order_rate_booked_on(consignment),
        "rate_source" : order_rate_source(consignment),
        "foreign_total" : consignment.foreign_total,
        "pkr_total" : consignment.pkr_total,
        "current_status" : consignment.current_status,
        "effective_date" : consignment.effective_date,
        "remarks" : consignment.remarks,
        "system_remarks" : build_system_remarks(consignment),
        "gd_number" : consignment.gd_number,
        "gd_filing_date" : consignment.gd_filing_date,
        "free_days_allowed" : consignment.free_days_allowed,
        "gate_out_date" : consignment.gate_out_date,
        "demurrage_or_detention_paid" : consignment.demurrage_or_detention_paid,
        "container_detention" : consignment.container_detention,


        "sent_to_logistics_at" : consignment.sent_to_logistics_at,
        "sent_to_trucking_at" : consignment.sent_to_trucking_at,

        "record_state" : consignment.record_state,
        "is_locked" : consignment.is_locked,

        "is_deleted" : consignment.is_deleted,
        "deleted_at" : consignment.deleted_at,
        "deleted_by_id" : consignment.deleted_by_id if consignment.deleted_by_id else None,
        "deleted_by" : consignment.deleted_by.username if consignment.deleted_by else None
    }


    if include_change_history:
        data["change_history"] = serialize_many(consignment.change_history)


        data["allocation"] = allocation_view(consignment.batch_group)


        from app.imports.helpers import (
            ADMIN_FROZEN, HARD_FROZEN, freezing_batch,
        )

        blocking = freezing_batch(consignment.batch_group)
        data["group_frozen"] = {
            "is_frozen": blocking is not None,
            
            
            "frozen_by": None if blocking is None else {
                "consignment_id": blocking.id,
                "consignment_number": consignment_number(blocking) or None,
            },
            
            
            "hard": sorted(_payload_keys_for(HARD_FROZEN)),
            "admin": sorted(_payload_keys_for(ADMIN_FROZEN)),
        }

    return data


def _payload_keys_for(columns):


    from app.imports.helpers import PAYLOAD_TO_GROUP

    return {key for key, column in PAYLOAD_TO_GROUP.items() if column in columns}


def serialize_master(master):
    master_dict = (
        {
            column.key : getattr(master, column.key)
            for column in inspect(master).mapper.column_attrs
        }
        if master
        else
        None
    )

    return master_dict


def serialize_many(models_list):
    serialized_models = []

    for model in models_list:
        serialized_models.append(
            {
                column.key : getattr(model, column.key)
                for column in inspect(model).mapper.column_attrs
            }
        )

    return serialized_models


def serialize_items(items):


    from app.imports.helpers import item_current_values

    rows = []

    for item in items:
        row = item_current_values(item)


        row["effective_unit_price"] = line_effective_unit_price(item)

        rows.append(row)

    return rows


def serialize_consignment_history(consignment_history):
    return {
        "id":consignment_history.id,
        "consignment_id":consignment_history.consignment_id,
        "change_type":consignment_history.change_type,
        "history":consignment_history.history,
        "changed_by_id":consignment_history.changed_by_id,
        "changed_by":consignment_history.changed_by.username if consignment_history.changed_by else None,
        
        
        "changed_at":consignment_history.created_at,

        "is_reverted":consignment_history.is_reverted,
        "reverted_by_id":consignment_history.reverted_by_id,
        "reverted_by":consignment_history.reverted_by.username if consignment_history.reverted_by else None,

        "reverted_at":consignment_history.reverted_at,
        "is_revert":consignment_history.is_revert
    }
