from functools import lru_cache
from typing import Iterable, Tuple

from backend.metadata.schema_columns import COLUMNS

HEADER_WIDTH = 78

SHAPE = """
=== HOW THIS DATABASE IS SHAPED (read first) ===

Two ID styles live side by side:

  * The STORES tables (stock, issuance, store_requisition, purchases_data) key
    on items.item_code, a TEXT business code:
      JOIN items i ON i.item_code = <table>.item_code
  * The ERP modules (imports, logistics, trucking) key on integer surrogate
    ids. An import line's item is on its ORDER LINE (consignment_order_items,
    via consignment_items.order_item_id), as item_id -> items.id plus its own
    item_code and item_name.

SOFT DELETES. Every ERP table carries is_deleted; rows are never physically
removed. ALWAYS add "AND <alias>.is_deleted = false" for consignments,
consignment_batch_groups, consignment_items, consignment_order_items,
payments, logistics_* and trucking_*. The stores tables (stock, issuance,
store_requisition, purchases_data) have NO is_deleted column: the filter
errors there.

DRAFT ROWS. consignments, logistics_consignments and trucking_consignments
carry record_state ('draft' / 'submitted'). Loaded history is all 'draft'.
Never filter on record_state unless the user asks about completeness.

COLUMN LISTS. Each relation below lists exactly the columns it has; `->` names
the relation a key points at. Older copies of moved columns may still exist in
the database (they appear in the live column list): nothing writes them, so
never read a column that is not listed here.
"""


SECTIONS: Tuple[Tuple[str, Tuple[Tuple[str, str], ...]], ...] = (
    ("=== MASTER TABLES ===", (
        ("items", """
Item master. `name` is the item name, `default_specification` its spec,
`category` its grouping. Retired items have is_active = false."""),
        ("suppliers", ""),
        ("customers", """
The export customer master. An export order carries the customer's name
itself (logistics_order_groups.customer_name)."""),
        ("branches", """
The imports branch table, reached through the ORDER:
consignment_batch_groups.works_branch_id -> branches.id. `name` holds the
short code and `code` is empty, so resolve a branch through v_branch_aliases:
    JOIN consignment_batch_groups g ON g.id = c.batch_group_id
    LEFT JOIN branches br ON br.id = g.works_branch_id
    LEFT JOIN v_branch_aliases a ON a.alias = br.name
LEFT JOIN when the branch is only displayed: an order may have none."""),
        ("v_branches", """
One row per company code with its display name."""),
        ("v_branch_aliases", """
Every spelling of a company as the data stores it (codes and legal names),
with its canonical code. Filter or group any branch column through it:
JOIN v_branch_aliases a ON a.alias = <column>, then use a.branch_code."""),
        ("ports", ""),
        ("clearing_agents", ""),
        ("hs_codes", ""),
    )),
    ("=== STORES / INVENTORY ===", (
        ("stock", """
Current snapshot, ONE ROW PER ITEM PER BRANCH, with no date column: "stock
over time" comes from issuance (out) or purchases_data (in). COUNT(*) counts
item-branch pairs, not items: aggregate to item_code for "how many items".
available_qty = stock_qty - hold_qty and is what can be used. `rank` is the
A/B/C class per item per branch (A rarest); use it to prioritise, never as a
filter the user did not ask for. reorder_level is not populated: there is no
reorder or safety-stock policy in this data, and an empty value is not zero."""),
        ("issuance", """
Consumption transactions, the demand history. from_date is the issue date.
issuance_code is the issuance DOCUMENT number and repeats across its lines:
COUNT(*) counts issue lines, COUNT(DISTINCT issuance_code) documents.
Consumption counts every status (Issue, Hold, HoldIssuence) unless the user
names one."""),
        ("store_requisition", """
Internal demand raised by departments. pending_quantity is what is still owed;
a line is pending while pending_quantity > 0, and a StoreRejected line is
never pending. The first letter of ref_no marks the type (S store, E
engineering)."""),
        ("purchases_data", """
Local purchases. `purchase` is the date the goods landed and `required_d` the
date they were needed; the gap is the observed procurement lead time.
po_number and po_date live here. `amount` is the money (PKR) of the line and
`qty` its units: value, spend, cost and "top supplier" mean SUM(amount),
never SUM(qty). THE PURCHASE POPULATION, for every purchase figure: leave out
the supplier 'Import (HQ1)' (the import channel, not a supplier) and the
branches 'HQ1' and 'NBL' (outside the purchases scope); leave out the in-house
supplier 'Blueforge Engineering Pvt Ltd' from a group-wide figure and include it
when the question names a branch, and say which. `uom` says whether
`unit_price` multiplies `qty` or `weight`; `item_lead_time_days` and
`pass_qty` have no agreed meaning: do not use them.
A SUPPLIER LIVES IN TWO PLACES: local buying is purchases_data.supplier (free
text); importing is consignment_batch_groups.supplier_id -> suppliers. They
share no key, so a supplier ranking must say which it used; to combine them,
UNION ALL (supplier, value) from both and group on lower(trim(name))."""),
        ("v_item_stock_position", """
Stock collapsed to ONE ROW PER ITEM across branches: use it for "how many
items" stock questions. Inventory VALUE is SUM(stock_amount), everything held
including reserved stock; available_amount is the narrower usable value, only
when the user asks for that."""),
        ("v_out_of_stock_by_branch", """
THE definition of out of stock, judged PER BRANCH: one row per stock row with
nothing available there. An item out at three branches counts three times.
`branch` holds the stored name: join v_branch_aliases on alias = branch."""),
        ("v_dead_stock", """
THE definition of dead stock, one row per stock position (an item at a
branch): stock available, nothing issued at any status and nothing bought for
that branch in the year ending at the latest issuance (data_through, not
today). Its value is idle_value (available stock). ever_issued = false means
never issued at that branch since records began; days_since_purchase empty
means no purchase on record, not a recent one."""),
        ("v_item_types", """
One row per distinct item NAME: a type is a name, an item_code is one
name-and-spec variant. COUNT(*) answers "how many types"."""),
        ("v_item_consumption_monthly", """
Quantity and value issued per item per month, every issuance status: the
series for trends, burn rate and forecasts."""),
        ("v_item_demand_picture", """
One row per item, its whole position: stock, issued_qty_3m (the 90 days
ending at the latest issuance, from issued_since to data_through),
issued_qty_12m (the year ending there), daily_burn, days_of_cover (empty when
nothing is available or nothing was issued), open demand and its statuses,
inbound and its earliest ETA, and suggested_buy_qty (committed demand less
stock and inbound; no safety stock exists)."""),
    )),
    ("=== IMPORTS ===", (
        ("consignment_batch_groups", """
The ORDER (the LC): supplier, origin, currency, consignment type, incoterm,
payment instrument and number, booked exchange rate and the branch
(works_branch_id). Every consignment has exactly one, via
consignments.batch_group_id. An order may hold SEVERAL batches: count
consignments rows for arrivals and COUNT(DISTINCT c.batch_group_id) for
orders, and never assume the two agree. founding_consignment_id is the batch
whose number names the order."""),
        ("consignments", """
One BATCH (one shipment) of an order. current_status follows the ERP's import
pipeline from 'Pending to be order' to 'Arrived at Works', with 'Order
Cancelled' as the exit; "on water" / "sailing" is 'In Transit'. The values
present are in the profile block. A consignment is dated for a period by
eta_works (its ETA at works). There is no commodity category: find imports of
a material through the order line's item_name."""),
        ("consignment_order_items", """
The ORDER LINE: what was ordered, with the item, unit price and requisition
details. ordered_quantity is what was ordered, allocated_quantity what is
committed to batches, and ordered_quantity - allocated_quantity is still to
ship. Most import lines name no item in the item master (placeholder codes):
never INNER JOIN this table to items, and find an item by the line's own
item_name (match both spellings where they differ)."""),
        ("consignment_items", """
A SHIPMENT line: what one batch carried, an allocation against its
order_item_id; `quantity` is that arrival's share, not what was ordered. elc
and alc are the estimated and actual landed cost, entered per line."""),
        ("eta_revision_history", """
One row per ETA change. Slippage is the current eta minus the FIRST
previous_eta recorded for that consignment."""),
        ("status_update_history", """
One row per status change of a batch."""),
        ("payments", """
Payments belong to the ORDER: join on batch_group_id. consignment_id is a
legacy link to the order's founding batch: never use it. A batch has no
payments of its own; to start from a consignment, join its batch_group_id.
LC amendments (addenda) are recorded in the ERP but are not available to the
assistant: say so rather than reporting that there were none."""),
        ("v_import_shafts", """
THE definition of an imported shaft line: a forged steel bar (forged AND bar
as whole words in its description), one row per import line."""),
        ("v_import_shaft_material", """
THE definition of shaft material in the item master, by the same test."""),
    )),
    ("=== LOGISTICS / EXPORTS ===", (
        ("logistics_order_groups", """
One outbound ORDER (export or local): order type, department, customer,
incoterm and mo_no (the MO number) are read here. Its batches are
logistics_consignments rows and its job numbers logistics_jobs rows, both on
order_group_id."""),
        ("logistics_consignments", """
One BATCH of an order. Packing: packing_date, quoted_packing_cost (the quote)
and packing_cost (the actual) against target_packing_date; RFD (Ready For
Dispatch) is first_rfd_date (planned) and actual_rfd_date. The nine doc_*
columns are the export documentation statuses; invoice, packing list, bill of
lading and GD status are not recorded. current_status is the shipment stage
(the values present are in the profile block): 'Under Production' and 'Under
Packing' are not shipped yet, 'At Port' and 'At HUB' count as ARRIVED (not in
transit), 'Delivered' is closed. The cost columns are the expenditure
breakdown; total cost is their sum, not a stored column."""),
        ("logistics_jobs", """
One job number of an order: one component of it (component_detail is free
text). Join on order_group_id, never on a batch id."""),
        ("logistics_job_items", """
The items under one job number."""),
        ("logistics_packages", """
One packing line of a batch: its boxes, weights and dimensions."""),
        ("logistics_containers", """
One row per container booked against a batch, with its type. Loaded history
recorded counts per type, so container_no is usually empty."""),
        ("logistics_status_history", ""),
    )),
    ("=== TRUCKING (road movements) ===", (
        ("trucking_consignments", """
One trip. movement_type is 'Inbound', 'Outbound' or 'Intrafactory';
reference_no is the shipment reference or IDM. Freight savings is
quoted_freight - actual_freight (computed). payment_term says who pays.
There is no trip-level status: status lives on each vehicle. Trucking has no
foreign key to imports or logistics (source_ref is free text): never invent a
join."""),
        ("trucking_vehicles", """
One truck on a trip. A truck is delivered or not: "in transit by road" is
tracking_status <> 'Delivered'. A trip is closed only when every vehicle is
'Delivered'."""),
    )),
)

PATTERNS = """
=== PATTERNS TO WRITE YOURSELF ===

LOGISTICS IS FOUR SEPARATE THINGS: export/local orders, packing, containers,
and trucking. They live in different tables and their counts are not
comparable; never add them into one "logistics" total. "How many shipments"
is ambiguous between export batches and trucking trips: ask, or answer both
with labels.

A MATERIAL NAMED IN A QUESTION is an item whose NAME contains that word, as a
whole word, singular or plural: items.name ~* '[[:<:]]word s?[[:>:]]'. Say in
the answer which rule was used. Shafts are the exception: use the shaft views;
on a free-text column (logistics_jobs.component_detail,
trucking_consignments.item_details) test both words:
    j.component_detail ~* '[[:<:]]forged[[:>:]]'
    AND j.component_detail ~* '[[:<:]]bars?[[:>:]]'

GOODS IN TRANSIT spans three sides with different status vocabularies, so
UNION ALL them with a literal label column; never filter all three on one
vocabulary. Count the CONSIGNMENT on every arm, not its lines:

    SELECT 'Import' AS direction, c.id, g.instrument_number AS reference,
           s.name AS counterparty, c.current_status
    FROM consignments c
    JOIN consignment_batch_groups g ON g.id = c.batch_group_id
    LEFT JOIN suppliers s ON s.id = g.supplier_id
    WHERE c.is_deleted = false AND c.current_status = 'In Transit'
    UNION ALL
    SELECT 'Export', lc.id, og.mo_no, og.customer_name, lc.current_status
    FROM logistics_consignments lc
    JOIN logistics_order_groups og ON og.id = lc.order_group_id
    WHERE lc.is_deleted = false
      AND lc.current_status NOT IN ('Under Production', 'Under Packing',
                                    'At Port', 'At HUB', 'Delivered')
    UNION ALL
    SELECT 'Road', tc.id, tc.reference_no, tc.transporter_name, 'On the road'
    FROM trucking_consignments tc
    WHERE tc.is_deleted = false
      AND EXISTS (SELECT 1 FROM trucking_vehicles tv
                  WHERE tv.consignment_id = tc.id AND tv.is_deleted = false
                    AND tv.tracking_status <> 'Delivered')

PROCUREMENT LEAD TIME is observed from purchases_data (no planning table
exists, and there is no safety-days source): the MEDIAN of
purchase - required_d per item, over rows carrying both dates with
purchase >= required_d (earlier rows are data errors, not negative lead
times):

    SELECT p.item_code, COUNT(*) AS purchases,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY (p.purchase - p.required_d))
               AS median_lead_days
    FROM purchases_data p
    WHERE p.purchase IS NOT NULL AND p.required_d IS NOT NULL
      AND p.purchase >= p.required_d
    GROUP BY p.item_code

=== JOIN NOTES ===

* Stores tables join to items on TEXT item_code.
* Imports: consignments -> consignment_batch_groups on batch_group_id (the
  order); consignment_items -> consignments on consignment_id and ->
  consignment_order_items on order_item_id; eta_revision_history and
  status_update_history are per batch, on consignment_id; payments are per
  ORDER, on batch_group_id.
* Logistics: logistics_order_groups -> logistics_consignments (the batches)
  and logistics_jobs on order_group_id; logistics_jobs -> logistics_job_items
  on job_id; each batch -> logistics_packages / logistics_containers /
  logistics_status_history on consignment_id.
* Trucking: trucking_consignments -> trucking_vehicles on consignment_id.
* store_requisition.ref_no matches purchases_data.ref_no, with no key.
"""


def column_line(relation: str, columns: Iterable[Tuple[str, str]] = None) -> str:


    cols = COLUMNS[relation] if columns is None else columns
    items = [f"{c} -> {t}" if t else c for c, t in cols]
    indent = " " * (len(relation) + 1)
    lines, current = [], f"{relation}("
    for i, item in enumerate(items):
        piece = item + (", " if i < len(items) - 1 else ")")
        if len(current) + len(piece.rstrip()) > HEADER_WIDTH and current.strip() != f"{relation}(":
            lines.append(current.rstrip())
            current = indent
        current += piece
    lines.append(current.rstrip() if items else f"{relation}()")
    return "\n".join(lines)


def _relation_block(relation: str, notes: str) -> str:
    body = "\n".join(f"    {line}" if line.strip() else "" for line in notes.strip().splitlines())
    return column_line(relation) + ("\n" + body if body else "")


def described() -> Tuple[str, ...]:

    return tuple(name for _, blocks in SECTIONS for name, _ in blocks)


def build_schema_text() -> str:
    parts = [SHAPE.strip()]
    for heading, blocks in SECTIONS:
        parts.append(heading)
        parts.extend(_relation_block(name, notes) for name, notes in blocks)
    parts.append(PATTERNS.strip())
    return "\n\n".join(parts) + "\n"


DB_SCHEMA_TEXT = build_schema_text()


def live_schema() -> str:


    from sqlalchemy import text

    from backend.config import get_engine
    from backend.metadata.allowed_relations import ALLOWED_RELATIONS

    query = text(
        """
        SELECT table_name, column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'public'
        ORDER BY table_name, ordinal_position
        """
    )
    try:
        with get_engine().connect() as conn:
            rows = conn.execute(query).fetchall()
    except Exception:
        return ""

    if not rows:
        return ""

    tables: dict[str, list[str]] = {}
    for table_name, column_name, data_type in rows:
        if table_name not in ALLOWED_RELATIONS:
            continue
        tables.setdefault(table_name, []).append(f"{column_name} {data_type}")

    return "\n".join(
        f"{name}({', '.join(cols)})" for name, cols in sorted(tables.items())
    )


@lru_cache(maxsize=1)
def get_schema_text() -> str:

    live = live_schema()
    if not live:
        return DB_SCHEMA_TEXT
    
    
    return f"{DB_SCHEMA_TEXT}\n\n=== LIVE COLUMNS FROM DATABASE ===\n{live}"
