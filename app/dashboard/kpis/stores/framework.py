from app.dashboard import period as P

INVENTORY = "Inventory health"
ISSUANCE = "Issuance control"
REQUISITION = "Requisition service"
RECEIVING = "Receiving"
PILLARS = [INVENTORY, ISSUANCE, REQUISITION, RECEIVING]

DAILY = ("Daily", "Store Assistants")
WEEKLY = ("Weekly", "Store Incharge")
MONTHLY = ("Monthly", "Head of Store + Finance")

PERIOD, FIXED, SNAPSHOT = "period", "fixed", "snapshot"

ISSUE = "Issuance (status, from_date, total_price, job_number, description)"
REQ = "Store requisition (status, req_quantity, pending_quantity, prepare_date, stock_in_date, original_required_date)"
PUR = "Purchases (ref_no, purchase, ppc_store, amount)"

MOVEMENT_NOTE = (
    "Fast moving, Slow moving and Dead are the Stores dashboard's own classes "
    "(derive_movement), with their fixed 3- and 12-month windows ending at the "
    "latest issuance date."
)


KPIS = {
    "turnover": dict(pillar=INVENTORY, name="Inventory turnover", unit="x",
                     description="How many times the stock turns over in a year.",
                     formula="Annualised issuance of items held in stock ÷ available value (365 ÷ days on hand).",
                     window=PERIOD, cadence=MONTHLY,
                     source="Stock (available_amount) and Issuance (total_price, from_date), matched on item × branch."),
    "days_on_hand": dict(pillar=INVENTORY, name="Days on hand", unit="days",
                         description="How many days the stock on the shelf lasts at the period's rate of issue.",
                         formula="Available value ÷ (stock-matched issuance in the period ÷ the days of the period the issuance data covers).",
                         window=PERIOD, cadence=MONTHLY,
                         source="Stock (available_amount) and Issuance (total_price, from_date), matched on item × branch."),
    "dead_stock": dict(pillar=INVENTORY, name="Non-moving & dead stock", unit="pct",
                       description="The share of available value sitting in the Dead class.",
                       formula=("The Dead class's available value ÷ total available value — the same Dead positions "
                                "as Dashboards → Stores. " + MOVEMENT_NOTE + " Slow moving value is shown beside it as context."),
                       window=FIXED, cadence=MONTHLY,
                       source="Stock (available_qty, available_amount), Issuance (item_code, branch, from_date, total_price) and Purchases (item_code, branch, purchase) through the dashboard's movement classes."),
    "fast_stockout": dict(pillar=INVENTORY, name="Fast-mover stock-out rate", unit="pct",
                          description="How many of the fast movers have nothing available.",
                          formula=("Fast movers with available qty ≤ 0 ÷ fast movers. A fast mover is a position the "
                                   "system classes Fast moving (issued at that branch in the last 3 months), taken "
                                   "before the availability gate that the Fast moving count applies — otherwise a fast "
                                   "mover that has run out could never appear. That one difference is why this "
                                   "population is larger than the Fast moving count. " + MOVEMENT_NOTE),
                          window=FIXED, cadence=WEEKLY,
                          source="Stock (available_qty) and Issuance (item_code, branch, from_date, total_price) through the dashboard's movement classes."),
    "issuance_on_hold": dict(pillar=ISSUANCE, name="Issuance on hold", unit="pct",
                             description="The share of issue lines that are on hold instead of issued.",
                             formula="Issue lines in the period with Status ≠ Issue ÷ all issue lines in the period (a missing status counts as not issued).",
                             window=PERIOD, cadence=DAILY, source=ISSUE),
    "issue_traceability": dict(pillar=ISSUANCE, name="Issue traceability", unit="pct",
                               description="The share of issue lines that say which job they were for.",
                               formula="Issue lines in the period with a job number recorded ÷ all issue lines in the period.",
                               window=PERIOD, cadence=MONTHLY, source=ISSUE),
    "fill_rate": dict(pillar=REQUISITION, name="Requisition fill rate", unit="pct",
                      description="How much of the quantity requested has been filled.",
                      formula="(Σ requested qty − Σ pending qty) ÷ Σ requested qty.",
                      window=PERIOD, cadence=WEEKLY, source=REQ),
    "on_time_availability": dict(pillar=REQUISITION, name="On-time material availability", unit="pct",
                                 description="How often the material was in stock by the original required date.",
                                 formula="Requests with stock-in date ≤ original required date ÷ requests with a stock-in date.",
                                 window=PERIOD, cadence=WEEKLY, source=REQ),
    "received_not_issued": dict(pillar=REQUISITION, name="Received but not issued", unit="lines",
                                description=f"Requests whose material is in the store but still not issued, over {P.RECEIVED_NOT_ISSUED_DAYS} days.",
                                formula=(f"Requests with status InStock or PartialInStock whose age is over {P.RECEIVED_NOT_ISSUED_DAYS} days. "
                                         f"Age = the latest requisition date in the data − the stock-in date."),
                                window=SNAPSHOT, cadence=DAILY, source=REQ),
    "grn_posting": dict(pillar=RECEIVING, name="GRN posting within 2 days", unit="pct",
                        description="How quickly received goods are posted after purchase.",
                        formula=(f"Requests joined to purchases on the reference number: (stock-in date − purchase date) ≤ "
                                 f"{P.GRN_POST_DAYS} days ÷ requests with both dates. Where a reference has several purchase "
                                 f"lines the latest purchase date is used."),
                        window=PERIOD, cadence=DAILY, source=f"{REQ} joined to {PUR}"),
    "lead_time": dict(pillar=RECEIVING, name="PR-to-receipt lead time", unit="days",
                      description="How long a purchase takes from the PPC date to the purchase date.",
                      formula=(f"Per purchase line in the period: purchase date − PPC date. The median, and the tail "
                               f"(share of lines over {P.LEAD_TAIL_DAYS} days)."),
                      window=PERIOD, cadence=WEEKLY, source=PUR),
}

WINDOW_TEXT = {
    PERIOD: "Follows the period control",
    FIXED: "The system's fixed movement windows (3 and 12 months, ending at the latest issuance date)",
    SNAPSHOT: "Snapshot",
}

MOVEMENT_WINDOWS = (
    "Fast: issued in the last 3 months. Slow: issued in the last 12 months but not the last 3. "
    "Dead: not issued in 12 months and not bought in 12 months (the Stores dashboard's own windows, "
    "ending at the latest issuance date)."
)
