from sqlalchemy.inspection import inspect

from app.enums import VehicleTrackingStatus


_SOURCE_LABELS = {
    "from-logistics": "a Logistics order",
    "from-import-fob": "an Import FOB consignment",
    "from-export": "an Export order",
}


def build_system_remarks(consignment):
    parts = []

    
    if consignment.source and consignment.source != "manual" and consignment.source_ref:
        label = _SOURCE_LABELS.get(consignment.source, consignment.source)
        if consignment.taken_at:
            parts.append(f"Taken from {label} {consignment.source_ref} on {consignment.taken_at:%Y-%m-%d}.")
        else:
            parts.append(f"Taken from {label} {consignment.source_ref}.")


    active_vehicles = [v for v in consignment.vehicles if not v.is_deleted]
    if active_vehicles:
        order = [s.value for s in VehicleTrackingStatus]
        counts = {}
        for vehicle in active_vehicles:
            counts[vehicle.tracking_status] = counts.get(vehicle.tracking_status, 0) + 1
        total = len(active_vehicles)

        if len(counts) == 1:
            status = next(iter(counts))
            parts.append(f"All {total} vehicle{'s' if total != 1 else ''} {status.lower()}.")
        else:
            ordered_statuses = [s for s in order if s in counts] + [s for s in counts if s not in order]
            breakdown = ", ".join(f"{counts[s]} {s.lower()}" for s in ordered_statuses)
            parts.append(f"{total} vehicles — {breakdown}.")

    if consignment.dispatch_note_date:
        parts.append(f"Dispatch note issued {consignment.dispatch_note_date}.")

    if consignment.eta_works:
        parts.append(f"ETA works {consignment.eta_works}.")

    return " ".join(parts)


BILLING_STEPS = (
    ("bill_builty_status", "Bilty received"),
    ("ledger_entry_status", "Ledger entry done"),
    ("bill_clearance_status", "Bill cleared"),
)


def billing_progress(consignment):
    done, outstanding, other = 0, [], {}
    recorded = False
    for column, label in BILLING_STEPS:
        value = getattr(consignment, column, None)
        text = (value or "").strip()
        if text:
            recorded = True
        if text.lower() == "yes":
            done += 1
        else:
            outstanding.append(label)
            if text:
                other[column] = text
    return {
        "done": done,
        "total": len(BILLING_STEPS),
        "outstanding": outstanding,


        "other": other,


        "recorded": recorded,
    }


UNPAID_STATUS = "un-paid"


def serialize_invoice(invoice):
    return {
        "id": invoice.id,
        "invoice_no": invoice.invoice_no,
        "bill_generation_date": invoice.bill_generation_date,
        "bill_submission": invoice.bill_submission,
        "payment_date": invoice.payment_date,
        "payment_by": invoice.payment_by,
        "amount": invoice.amount,
        "payment_status": invoice.payment_status,


        "vehicle_ids": [f"vehicle-{l.vehicle_id}" for l in invoice.vehicle_links
                        if not l.is_deleted],
    }


def invoice_totals(consignment):

    live = [i for i in consignment.invoices if not i.is_deleted]
    invoiced = sum(float(i.amount) for i in live if i.amount is not None)
    unpaid = sum(float(i.amount) for i in live
                 if i.amount is not None
                 and (i.payment_status or "").strip().lower() == UNPAID_STATUS)
    freight = float(consignment.actual_freight) if consignment.actual_freight else None
    return {
        "count": len(live),
        "invoiced": round(invoiced, 2),
        
        
        "not_invoiced": round(freight - invoiced, 2) if freight is not None else None,
        "unpaid": round(unpaid, 2),
    }


def serialize_consignment(consignment, include_change_history=True):
    data = {
        column.key: getattr(consignment, column.key)
        for column in inspect(consignment).mapper.column_attrs
    }

    data["vehicles"] = serialize_many(consignment.vehicles)
    data["system_remarks"] = build_system_remarks(consignment)
    data["billing"] = billing_progress(consignment)
    data["invoices"] = [serialize_invoice(i) for i in consignment.invoices
                        if not i.is_deleted]
    data["invoice_totals"] = invoice_totals(consignment)


    if include_change_history:
        data["change_history"] = serialize_many(consignment.change_history)

    data["created_by"] = consignment.created_by.username if consignment.created_by else None
    data["deleted_by"] = consignment.deleted_by.username if consignment.deleted_by else None


    from app.trucking.helpers import (
        load_excluding_job, submission_errors, vehicle_route,
    )
    data["missing_fields"] = submission_errors(consignment)


    data["sources"] = [{
        "source": s.source,
        "source_ref": s.source_ref,
        "source_label": s.source_label,
        "taken_at": s.taken_at,
        "packages": len([
            line for line in (s.taken_snapshot or [])
            if line.get("source_package_id")
        ]),
    } for s in consignment.sources if not s.is_deleted]

    for row, vehicle in zip(data["vehicles"], consignment.vehicles):


        pickups, destinations = vehicle_route(vehicle)
        row["route_pickups"] = pickups
        row["route_destinations"] = destinations


        link = next((l for l in vehicle.job_links
                     if not l.is_deleted and l.consignment_id == consignment.id), None)
        row["package_refs"] = (link.package_refs if link else []) or []
        row["import_consignment_refs"] = (link.import_consignment_refs if link else []) or []
        row["item_allocations"] = (link.item_allocations if link else []) or []


        others, others_gross = load_excluding_job(vehicle, consignment.id)
        row["other_jobs_packages"] = others
        row["other_jobs_gross_weight"] = others_gross

    return data


def serialize_many(models_list):
    serialized_models = []

    for model in models_list:
        serialized_models.append(
            {
                column.key: getattr(model, column.key)
                for column in inspect(model).mapper.column_attrs
            }
        )

    return serialized_models


def serialize_consignment_history(consignment_history):
    return {
        "id": consignment_history.id,
        "consignment_id": consignment_history.consignment_id,
        "change_type": consignment_history.change_type,
        "history": consignment_history.history,
        "changed_by_id": consignment_history.changed_by_id,
        "changed_by": consignment_history.changed_by.username if consignment_history.changed_by else None,
        
        
        "changed_at": consignment_history.created_at,

        "is_reverted": consignment_history.is_reverted,
        "reverted_by_id": consignment_history.reverted_by_id,
        "reverted_by": consignment_history.reverted_by.username if consignment_history.reverted_by else None,

        "reverted_at": consignment_history.reverted_at,
        "is_revert": consignment_history.is_revert
    }
