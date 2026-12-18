from decimal import Decimal


def job_contents(c):


    parts = [
        line.get("label")
        for line in (c.taken_snapshot or [])
        if not line.get("source_package_id") and line.get("source_item_id")
        and line.get("label")
    ]
    parts += [
        item.get("item_details")
        for item in (c.items or [])
        if item.get("item_details")
    ]

    packages = len([
        line for line in (c.taken_snapshot or [])
        if line.get("source_package_id")
    ])
    if packages:
        parts.append(f"{packages} package{'' if packages == 1 else 's'}")

    return " + ".join(parts) if parts else c.item_details


def BLANK(job, vehicle):

    return None


def _live(job):
    return [v for v in job.vehicles if not v.is_deleted]


def _containers(vehicle):
    return (vehicle.containers or []) if vehicle is not None else []


def container_numbers(job, vehicle):

    numbers = [c.get("container_no") for c in _containers(vehicle) if c.get("container_no")]
    return ", ".join(numbers) or None


def _count_type(vehicle, wanted):
    n = sum(1 for c in _containers(vehicle) if (c.get("container_type") or "") == wanted)
    return n or None


def savings(job, vehicle):


    if vehicle is None or vehicle.quoted_freight is None or vehicle.actual_freight is None:
        return None
    return vehicle.quoted_freight - vehicle.actual_freight


def rate_per_kg(job, vehicle):
    if vehicle is None or not vehicle.actual_freight or not vehicle.gross_weight:
        return None
    return (Decimal(vehicle.actual_freight) / Decimal(vehicle.gross_weight)).quantize(Decimal("0.01"))


def total_gross(job, vehicle):


    weights = [v.gross_weight for v in _live(job) if v.gross_weight is not None]
    return sum(weights) if weights else None


def _v(attr):

    return lambda job, vehicle: getattr(vehicle, attr) if vehicle is not None else None


def _j(attr):
    return lambda job, vehicle: getattr(job, attr)


GENERAL = "General Information"
SHIPMENT = "Shipment Information"
TRANSPORT = "Transportation Information"
FREIGHT = "Freight Information"
TRACKING = "Tracking Information"

MOVEMENT_SHEET = [
    (GENERAL, "Movement Type", _j("movement_type")),
    (GENERAL, "Execution Date", _j("execution_date")),
    (GENERAL, "Shipment Ref. / IDM #", _j("reference_no")),
    (GENERAL, "Requester", BLANK),
    (GENERAL, "Sender", BLANK),
    (GENERAL, "Receiver / Customer", BLANK),
    (GENERAL, "Batch #", BLANK),
    
    
    (GENERAL, "Item Name", lambda job, v: job_contents(job)),

    (SHIPMENT, "Qty. / No. of Packages", _v("no_of_packages")),
    
    
    (SHIPMENT, "Pickup Point", lambda job, v: " / ".join(job.pickups or []) or job.pickup),
    (SHIPMENT, "Destination", lambda job, v: " / ".join(job.destinations or []) or job.destination),
    (SHIPMENT, "Province", BLANK),
    (SHIPMENT, "Transporter", _j("transporter_name")),

    (TRANSPORT, "Driver #", _v("driver_phone")),
    (TRANSPORT, "Vehicle Number", _v("vehicle_number")),
    (TRANSPORT, "Vehicle Type", _v("vehicle_type")),
    (TRANSPORT, "No. of Vehicles", lambda job, v: len(_live(job)) or None),
    (TRANSPORT, "Container Number", container_numbers),
    (TRANSPORT, "20 FT Containers", lambda job, v: _count_type(v, "20ft")),


    (TRANSPORT, "40 FT Containers",
     lambda job, v: (_count_type(v, "40ft") or 0) + (_count_type(v, "40ft HC") or 0) or None),
    (TRANSPORT, "Gross Weight (Kgs)", _v("gross_weight")),
    (TRANSPORT, "Total Gross Weight (Kgs)", total_gross),
    (TRANSPORT, "ETA Works / ETA Destination", _j("eta_works")),
    (TRANSPORT, "Dispatch Note Date", _j("dispatch_note_date")),
    (TRANSPORT, "Cut Off Date", BLANK),
    (TRANSPORT, "Transit Days", _j("transit_days")),
    
    
    (TRANSPORT, "Actual Freight (Rs.)", _v("actual_freight")),

    (FREIGHT, "Quoted Freight (Rs.)", _v("quoted_freight")),
    (FREIGHT, "Savings (Rs.)", savings),
    (FREIGHT, "Detention Amount", _j("detention")),
    (FREIGHT, "Rate Per Kg", rate_per_kg),
    (FREIGHT, "Rate Per Km", BLANK),
    (FREIGHT, "Payment Terms", _j("payment_term")),
    (FREIGHT, "Tracking Status", _v("tracking_status")),


    (TRACKING, "Bill/Builty Status", _j("bill_builty_status")),
    (TRACKING, "Ledger Entry Status", _j("ledger_entry_status")),
    (TRACKING, "Bill Clearance Status", _j("bill_clearance_status")),
    (TRACKING, "Remarks", _j("remarks")),
]


def _intra_rate_per_kg(job, vehicle):
    gross = vehicle.gross_weight if vehicle is not None else None
    if not job.actual_freight or not gross:
        return None
    return (Decimal(job.actual_freight) / Decimal(gross)).quantize(Decimal("0.01"))


INTRA_SHEET = [
    (None, "Execution Date", _j("execution_date")),
    (None, "Sender", lambda job, v: " / ".join(job.pickups or []) or job.pickup),
    (None, "Receiver", lambda job, v: " / ".join(job.destinations or []) or job.destination),
    (None, "Requester", BLANK),
    (None, "Item Details", lambda job, v: job_contents(job)),
    (None, "Shifting Type", _j("shifting_type")),
    (None, "Bilty #", _j("reference_no")),
    (None, "T/ Freight - Rs.", _j("actual_freight")),
    (None, "Weight", _v("gross_weight")),
    (None, "Per Kg", _intra_rate_per_kg),
    (None, "Per Km", BLANK),
    (None, "Transporter", _j("transporter_name")),
    (None, "Vehicle Number", _v("vehicle_number")),
    (None, "Vehicle Type", _v("vehicle_type")),


    (None, "Bill Status", _j("bill_builty_status")),
    (None, "Status", _v("tracking_status")),
    
    (None, "Delay Reason", _j("remarks")),
]


def _i(name):

    return lambda job, invoice: getattr(invoice, name) if invoice else None


def _invoice_vehicles(job, invoice):


    if invoice is None:
        return None
    ids = {l.vehicle_id for l in invoice.vehicle_links if not l.is_deleted}
    numbers = [v.vehicle_number for v in _live(job)
               if v.id in ids and v.vehicle_number]
    return ", ".join(numbers) or None


INVOICE_SHEET = [
    (None, "Bill Generation Date", _i("bill_generation_date")),
    (None, "Transporter Name", _j("transporter_name")),
    
    
    (None, "Transporter Type", BLANK),
    (None, "Sender", lambda job, i: " / ".join(job.pickups or []) or job.pickup),
    (None, "Receiver", lambda job, i: " / ".join(job.destinations or []) or job.destination),
    (None, "Requester", BLANK),
    (None, "Item Name", lambda job, i: job_contents(job)),
    (None, "Execution Date", _j("execution_date")),
    (None, "Vehicle Number", _invoice_vehicles),


    (None, "T/ Freight - Rs.", _j("actual_freight")),
    (None, "Payment By", _i("payment_by")),
    (None, "Invoice #", _i("invoice_no")),
    (None, "Bill Submission", _i("bill_submission")),
    (None, "Payment Date", _i("payment_date")),
    (None, "Payment Status", _i("payment_status")),
    (None, "Amount", _i("amount")),
]


def invoice_rows(jobs):


    return [
        [fill(job, invoice) for _, _, fill in INVOICE_SHEET]
        for job in jobs
        for invoice in sorted((i for i in job.invoices if not i.is_deleted),
                              key=lambda i: i.id)
    ]


SHEETS = [
    ("Outbound", "Outbound", MOVEMENT_SHEET),
    ("Inbound", "Inbound", MOVEMENT_SHEET),
    ("Intra Factory", "Intrafactory", INTRA_SHEET),
]


def rows_for(job):


    return _live(job) or [None]


def sheet_rows(spec, jobs):
    return [
        [fill(job, vehicle) for _, _, fill in spec]
        for job in jobs
        for vehicle in rows_for(job)
    ]


def build_sheets(jobs):


    out = []
    for title, movement, spec in SHEETS:
        mine = [j for j in jobs if j.movement_type == movement]
        banners = [banner for banner, _, _ in spec]
        out.append((
            title,
            banners if any(banners) else None,
            [header for _, header, _ in spec],
            sheet_rows(spec, mine),
        ))


    out.append((
        "Transporter Ledger", None,
        [header for _, header, _ in INVOICE_SHEET],
        invoice_rows(jobs),
    ))
    return out
