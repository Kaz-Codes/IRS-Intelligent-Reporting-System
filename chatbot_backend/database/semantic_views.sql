-- ---------------------------------------------------------------------------
--  Semantic views: business definitions as CODE, not as prose.
--
--  Every wrong answer this project has produced came from the same place - a
--  business word ("shaft", "scrap", "out of stock", "type") described in
--  English in a prompt, and re-interpreted by the model on every single run.
--  Prose is ambiguous to the same model that misreads the schema:
--
--    * "match bar and shaft" was read as SQL AND, requiring both words, and
--      returned 0
--    * '\ybar\y' was written '\\ybar\\y', which looks for a literal backslash,
--      and returned 0
--    * ILIKE '%bar%' matched Barrel, Barbed Wire and Wheelbarrow
--
--  Each measure's definition is written once in calculations.md
--  ("Measure definitions"); the views here implement it, and where a
--  dashboard computes the same measure the parity tests hold the two equal.
--
--  A view cannot be misread. It is written once, verified once, and every
--  query selects FROM it. Change the definition here and every answer that
--  depends on it changes with it - there is no second copy in a prompt to
--  drift out of step.
--
--  Apply with:  psql -d supply_chain_db -f database/semantic_views.sql -v ON_ERROR_STOP=1
--
--  EVERY VIEW IS DROP-THEN-CREATE, not CREATE OR REPLACE, and that is a rule
--  now rather than a per-view judgement call. CREATE OR REPLACE looks
--  re-runnable and silently is not: it refuses to change a column's type or
--  to insert/reorder a column, which are exactly the changes a view over a
--  live, evolving schema eventually needs. v_import_shafts hit this for
--  real when unit_price moved from consignment_items (numeric(14,4)) to
--  consignment_order_items (numeric(18,4)) - CREATE OR REPLACE VIEW failed
--  with "cannot change data type of view column" against a database that
--  already had the old view.
--
--  THIS IS NOT ONLY ABOUT THAT ONE ERROR MESSAGE. `psql` run WITHOUT
--  `-v ON_ERROR_STOP=1` does not stop at a failed statement by default - so
--  on a real deploy the broken statement fails, everything AFTER it in the
--  file still applies, and the run looks successful with nothing on screen
--  to say v_import_shafts stayed pointed at columns nothing writes any more.
--  And the OTHER caller of this file, `load_all.create_semantic_views()`,
--  sends the whole file as one `cursor.execute()` call with no
--  ON_ERROR_STOP equivalent - there every statement is one implicit
--  transaction, so ONE failing CREATE OR REPLACE aborts and rolls back
--  EVERY view in the file, including the ones with no problem at all.
--  Measured: v_import_shafts failing mid-file left v_item_stock_position -
--  a stores-only view nothing about this migration touches - uncreated too.
--
--  So: always `DROP VIEW IF EXISTS name CASCADE;` immediately before a
--  view's `CREATE VIEW`, even one that looks safe today. CASCADE costs
--  nothing when nothing depends on the view, and re-running the whole file
--  twice in a row must always succeed with no error either way.
-- ---------------------------------------------------------------------------


-- ---------------------------------------------------------------------------
-- v_branches - every spelling of a branch, mapped to one canonical code
--
-- SEVEN branches, codes confirmed by the business:
--     NBL2  Northstar Brothers Unit 2      (also written NB2, NBL-II)
--     NBL   Northstar Brothers
--     DCL   DemoCast
--     BF    Blueforge Engineering
--     BF2   Blueforge Engineering Unit 2 (also written BF-II)
--     NEN   Northstar Engineering
--     HQ1   Central Office Lahore        (also "Corporate Office Central")
--
-- This view exists because the SAME branch is written differently in every
-- table, and no column anywhere records the mapping:
--     stock / issuance / store_requisition   full legal name
--     purchases_data                         short code (NB2, BF-II)
--     branches (the imports master)          short code (NBL-II); its own
--                                            `code` column is NULL on every row
--     logistics_packages / trucking          short code
--
-- The codes are a trap: BF is Blueforge, NEN is Northstar. Guessing
-- "Northstar Engineering -> BF" returns a DIFFERENT COMPANY's numbers, with no
-- error and a plausible figure.
--
-- TWO views, on purpose, because ONE was a trap.
--
-- The first attempt was a single view with one row per alias, carrying
-- branch_code alongside. Joining it on `alias` is correct; joining it on
-- `branch_code` - the obvious thing to write, and what the model wrote -
-- matched every alias row sharing that code and DOUBLED the answer:
-- NEN purchases came back 40,416 instead of 20,208, with no error.
--
-- Split so that NEITHER view has a repeating join key:
--     v_branches         one row per branch  (branch_code unique)  - 7 rows
--     v_branch_aliases   one row per spelling (alias unique)       - 20 rows
-- Any join to either one is now safe; fan-out is impossible.
--
--     -- a column holding codes OR legal names - always via the alias map:
--     JOIN v_branch_aliases a ON a.alias = purchases_data.branch
--     JOIN v_branch_aliases a ON a.alias = issuance.branch
--     GROUP BY a.branch_code
--
--     -- add the display name only when you need it:
--     JOIN v_branches b ON b.branch_code = a.branch_code
-- ---------------------------------------------------------------------------
DROP VIEW IF EXISTS v_branch_aliases CASCADE;
DROP VIEW IF EXISTS v_branches CASCADE;

CREATE VIEW v_branches AS
SELECT * FROM (
    VALUES
        ('NBL2', 'Northstar Brothers Unit 2'),
        ('NBL',  'Northstar Brothers'),
        ('DCL',  'DemoCast'),
        ('BF',   'Blueforge Engineering'),
        ('BF2',  'Blueforge Engineering Unit 2'),
        ('NEN',  'Northstar Engineering'),
        ('HQ1',  'Central Office Lahore'),
        -- Each appears once, in the imports master and in logistics. Not one of
        -- the seven; carried so a join never silently drops the row.
        ('HX',   'HX'),
        ('HUB',  'HUB')
) AS t(branch_code, branch_name);

CREATE VIEW v_branch_aliases AS
SELECT * FROM (
    VALUES
        -- alias exactly as stored in the data,     canonical code
        ('BF',                                       'BF'),
        ('Blueforge Engineering (Pvt) Ltd.',           'BF'),
        ('NEN',                                      'NEN'),
        ('Northstar Engineering (Pvt) Ltd.',             'NEN'),
        ('DCL',                                      'DCL'),
        ('DemoCast (Pvt) Ltd.',                       'DCL'),
        ('NBL2',                                     'NBL2'),
        ('NB2',                                      'NBL2'),
        ('NBL-II',                                   'NBL2'),
        ('Northstar Brothers (Pvt.) Ltd. (Unit-II)',     'NBL2'),
        ('NBL',                                      'NBL'),
        ('NBL-I',                                    'NBL'),
        ('Northstar Brothers (Pvt) Ltd.',                'NBL'),
        ('BF2',                                      'BF2'),
        ('BF-II',                                    'BF2'),
        ('Blueforge Engineering (Pvt) Ltd. (Unit-II)', 'BF2'),
        ('HQ1',                                      'HQ1'),
        ('Corporate Office Central',                   'HQ1'),
        ('HX',                                       'HX'),
        ('HUB',                                      'HUB')
) AS t(alias, branch_code);


-- ---------------------------------------------------------------------------
-- v_import_shafts - shafts as they are IMPORTED
--
-- Exactly three types, per the business:
--     Forged Steel Round Bar
--     Forged Steel Hollow Drill Bar
--     Forged Alloy Steel Round Bar
--
-- These live on the import LINES (consignment_items), NOT in the item master -
-- searching `items` for them returns nothing, which is why this view reads
-- consignment_items directly. shaft_type normalises the three spellings
-- (the workbook writes "Drill Bars" plural on some rows) so a count by type
-- gives three groups rather than five.
--
-- Import lines only. Shaft material in the item master is
-- v_import_shaft_material, by the same forged + bar test. A shaft is never
-- identified by 'shaft' in the name (business rule, 2026-11-20).
--
-- REPOINTED: the imports module is mid-migration onto batch groups and order
-- items (IRS_Intelligent_Reporting_System, "Imports batching"). item_code,
-- item_name, specification, unit_of_measurement and unit_price moved off
-- consignment_items onto consignment_order_items (one per consignment_items
-- row via the NOT NULL order_item_id); origin and supplier_id moved off
-- consignments onto consignment_batch_groups (one per consignment via the
-- NOT NULL batch_group_id). Both FKs are NOT NULL, so both joins are INNER -
-- there is no line without an order item and no consignment without a group.
-- quantity, current_status, eta and etd all STAY where they were: quantity is
-- what THIS shipment carries (a per-batch fact), the rest are per-batch
-- shipping/status facts that were never shared across batches.
--
-- DROP-THEN-CREATE, not CREATE OR REPLACE: unit_price changed type across
-- this exact move (consignment_items.unit_price is numeric(14,4);
-- consignment_order_items.unit_price is numeric(18,4)), and CREATE OR
-- REPLACE VIEW cannot change a column's type. It failed with "cannot change
-- data type of view column" against a database that already had the old
-- view - see the file header.
-- ---------------------------------------------------------------------------
DROP VIEW IF EXISTS v_import_shafts CASCADE;
CREATE VIEW v_import_shafts AS
SELECT ci.id,
       ci.consignment_id,
       oi.item_code,
       oi.item_name,
       CASE
           WHEN oi.item_name ~* 'alloy'  THEN 'Forged Alloy Steel Round Bar'
           WHEN oi.item_name ~* 'hollow' THEN 'Forged Steel Hollow Drill Bar'
           ELSE 'Forged Steel Round Bar'
       END                              AS shaft_type,
       oi.specification,
       ci.quantity,
       oi.unit_of_measurement            AS uom,
       oi.unit_price,
       c.current_status,
       g.origin,
       c.eta,
       c.etd,
       s.name                            AS supplier
FROM consignment_items AS ci
JOIN consignments AS c
  ON c.id = ci.consignment_id
 AND c.is_deleted = false
JOIN consignment_order_items AS oi
  ON oi.id = ci.order_item_id
JOIN consignment_batch_groups AS g
  ON g.id = c.batch_group_id
LEFT JOIN suppliers AS s
  ON s.id = g.supplier_id
WHERE ci.is_deleted = false
  AND oi.item_name ~* '[[:<:]]forged[[:>:]]'
  AND oi.item_name ~* '[[:<:]]bars?[[:>:]]';


-- ---------------------------------------------------------------------------
-- v_import_shaft_material - shaft material as CATALOGUED
--
-- Business rule (2026-11-20): a shaft is any forged steel bar or round bar,
-- identified by its description - the name says forged AND bar, as whole
-- words. The same test v_import_shafts applies to import lines, here applied
-- to the item master. The category column is not used: it is not a reliable
-- filter on its own.
--
-- DISTINCT FROM v_import_shafts. This is what the CATALOGUE carries; that is
-- what the import DOCUMENTS actually list. Pick by whether the question is
-- about the item master or about imports.
--
-- CREATE OR REPLACE, not drop-then-create, so the chatbot role's grant on it
-- survives. Keep the columns, their order and their types unchanged, or
-- CREATE OR REPLACE fails.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_import_shaft_material AS
SELECT i.id,
       i.item_code,
       i.name,
       i.default_specification,
       i.default_unit_of_measurement AS uom,
       i.category,
       i.is_active
FROM items AS i
WHERE i.name ~* '[[:<:]]forged[[:>:]]'
  AND i.name ~* '[[:<:]]bars?[[:>:]]';


-- ---------------------------------------------------------------------------
-- v_item_stock_position - one row per ITEM, aggregated across every branch
--
-- `stock` holds one row per item PER BRANCH, so counting it directly counts
-- item-branch pairs. This collapses it to the item, which is what a business
-- question means by "how many items ...".
--
-- available_qty = stock_qty - hold_qty, i.e. what is actually usable. An item
-- whose stock is entirely reserved is unavailable in practice even though
-- stock_qty is positive.
-- ---------------------------------------------------------------------------
-- Dropped rather than replaced: CREATE OR REPLACE cannot add or remove a
-- column of an existing view, and the dependent views are rebuilt below
-- anyway. Every caller of this file re-grants the read-only role afterwards
-- (load_all.create_semantic_views; by hand, app.loading.chatbot_grants).
--
-- v_out_of_stock_items and v_branch_depleted_items are RETIRED (L13): out of
-- stock is judged per branch, always (ERP admin, 2026-12-03), and
-- v_out_of_stock_by_branch below is its one definition. The two DROPs stay so
-- an older database loses them.
DROP VIEW IF EXISTS v_item_demand_picture CASCADE;
DROP VIEW IF EXISTS v_dead_stock CASCADE;
DROP VIEW IF EXISTS v_branch_depleted_items CASCADE;
DROP VIEW IF EXISTS v_out_of_stock_by_branch CASCADE;
DROP VIEW IF EXISTS v_out_of_stock_items CASCADE;
DROP VIEW IF EXISTS v_item_stock_position CASCADE;
CREATE VIEW v_item_stock_position AS
SELECT s.item_code,
       MAX(s.item_name)                            AS item_name,
       COUNT(*)                                    AS branches_held_at,
       SUM(COALESCE(s.stock_qty, 0))               AS stock_qty,
       SUM(COALESCE(s.hold_qty, 0))                AS hold_qty,
       SUM(COALESCE(s.available_qty, 0))           AS available_qty,

       -- THE VALUE OF THE INVENTORY: everything held, including stock that is
       -- reserved. Held stock is committed, not gone, so it is still inventory
       -- the company owns - this is the figure "what is our inventory worth"
       -- must use.
       --
       -- Exposed because it was MISSING, and its absence chose the wrong
       -- answer: available_amount was the only value column in this view, so
       -- "the value of inventory" was answered as 860,385,662.91 (available
       -- only) when the company holds 982,117,697.87. A 121.7m understatement
       -- that no rule could have prevented, because the right column was not
       -- reachable.
       SUM(COALESCE(s.stock_qty_amount, 0))        AS stock_amount,

       -- The narrower measure: value of the UNRESERVED portion only. Answers
       -- "what could we use or sell today", not "what do we own".
       SUM(COALESCE(s.available_amount, 0))        AS available_amount,

       -- The RAREST class this item carries at any branch. A < B < C
       -- sorts correctly, so MIN is the rarest, matching the documented
       -- reading of "how many A items" (A at at least one branch).
       MIN(s.rank)                                 AS rank,
       -- Kept because 103 items disagree across branches, and an answer
       -- that says "A" for an item that is C at two of its three sites
       -- is hiding the thing worth knowing.
       STRING_AGG(DISTINCT s.rank, '/' ORDER BY s.rank) AS branch_ranks
FROM stock AS s
GROUP BY s.item_code;


-- ---------------------------------------------------------------------------
-- v_out_of_stock_by_branch - THE DEFINITION OF "OUT OF STOCK"
--
-- Judged PER BRANCH, ALWAYS (ERP admin, 2026-12-03; calculations.md,
-- "Out of stock"): an item is out of stock at each branch whose stock row
-- has nothing available - available_qty, NULL read as 0, at or below zero.
-- One row per such stock row. "How many items are out of stock" is the
-- number of these rows: an item out at three branches counts three times.
--
-- The same test the Stores dashboard's Out of Stock tile applies to each
-- position (one stock row is one item at one branch). An item with no stock
-- row at all is not stocked there, which is not the same as out of stock.
--
-- Group by branch through v_branch_aliases (branch holds the legal name).
-- ---------------------------------------------------------------------------
CREATE VIEW v_out_of_stock_by_branch AS
SELECT s.id                                AS stock_id,
       s.branch,
       s.item_code,
       s.item_name,
       s.rank                              AS branch_rank,
       COALESCE(s.stock_qty, 0)            AS branch_stock_qty,
       COALESCE(s.hold_qty, 0)             AS branch_hold_qty,
       COALESCE(s.available_qty, 0)        AS branch_available_qty
FROM stock AS s
WHERE COALESCE(s.available_qty, 0) <= 0;


-- ---------------------------------------------------------------------------
-- v_dead_stock - stock sitting at a branch, money doing nothing
--
-- THE DEFINITION (ERP admin, 2026-12-03; calculations.md, "Dead stock"). It is
-- the Stores dashboard's own rule (inventory.calculations.derive_movement over
-- inventory.helpers.issuance_windows and latest_purchase_map), restated here
-- and held equal to it by the parity tests:
--   * judged PER BRANCH: one row per stock position (an item at a branch)
--   * the position HOLDS stock      available_qty > 0
--   * NOT ISSUED in a year          no issued value at that branch in the 365
--                                   days ending at the latest issuance in the
--                                   data (every issuance status counts), and
--                                   none in the last 92 of them either
--   * NOT BOUGHT in that year       no purchase for that branch on or after the
--                                   start of the same 365 days. Purchases are
--                                   matched to the branch through the five
--                                   factory codes below (the dashboard's
--                                   PURCHASES_BRANCH_TO_STOCK_BRANCH); a
--                                   purchase under any other code is not
--                                   matched to any branch.
--   * valued at the AVAILABLE stock value (idle_value = available_amount)
--
-- The window ends at the latest issuance in the data, not today: the issuance
-- table is historical. data_through says where it ends.
-- ---------------------------------------------------------------------------
CREATE VIEW v_dead_stock AS
WITH bounds AS (
    SELECT MAX(i.from_date)          AS data_through,
           MAX(i.from_date) - 365    AS from_12m,
           MAX(i.from_date) - 92     AS from_3m
    FROM issuance AS i
),
issued AS (
    SELECT i.item_code,
           i.branch,
           SUM(COALESCE(i.total_price, 0))                       AS value_12m,
           SUM(CASE WHEN i.from_date >= b.from_3m
                    THEN COALESCE(i.total_price, 0) ELSE 0 END)  AS value_3m
    FROM issuance AS i
    CROSS JOIN bounds AS b
    WHERE i.item_code IS NOT NULL
      AND i.from_date BETWEEN b.from_12m AND b.data_through
    GROUP BY i.item_code, i.branch
),
last_issue AS (
    SELECT i.item_code, i.branch, MAX(i.from_date) AS last_issued_on
    FROM issuance AS i
    WHERE i.item_code IS NOT NULL
    GROUP BY i.item_code, i.branch
),
-- purchases_data.branch holds a code; stock and issuance hold the legal name.
-- The five factory codes confirmed by the business, and only these.
purchase_branch AS (
    SELECT * FROM (
        VALUES
            ('DCL',   'DemoCast (Pvt) Ltd.'),
            ('BF',    'Blueforge Engineering (Pvt) Ltd.'),
            ('NEN',   'Northstar Engineering (Pvt) Ltd.'),
            ('NB2',   'Northstar Brothers (Pvt.) Ltd. (Unit-II)'),
            ('BF-II', 'Blueforge Engineering (Pvt) Ltd. (Unit-II)')
    ) AS t(code, branch)
),
last_purchase AS (
    SELECT p.item_code, m.branch, MAX(p.purchase) AS last_purchased_on
    FROM purchases_data AS p
    JOIN purchase_branch AS m ON m.code = p.branch
    WHERE p.item_code IS NOT NULL
    GROUP BY p.item_code, m.branch
)
SELECT s.id                                         AS stock_id,
       s.branch,
       s.item_code,
       s.item_name,
       s.rank                                       AS branch_rank,
       COALESCE(s.available_qty, 0)                 AS available_qty,
       -- The point of the view: money tied up at this branch in something that
       -- has not moved. Rank by it.
       COALESCE(s.available_amount, 0)              AS idle_value,
       COALESCE(s.stock_qty_amount, 0)              AS total_value,
       li.last_issued_on,
       (b.data_through - li.last_issued_on)         AS days_since_issue,
       (li.last_issued_on IS NOT NULL)              AS ever_issued,
       lp.last_purchased_on,
       (b.data_through - lp.last_purchased_on)      AS days_since_purchase,
       b.data_through
FROM stock AS s
CROSS JOIN bounds AS b
LEFT JOIN issued        AS iw ON iw.item_code = s.item_code AND iw.branch = s.branch
LEFT JOIN last_issue    AS li ON li.item_code = s.item_code AND li.branch = s.branch
LEFT JOIN last_purchase AS lp ON lp.item_code = s.item_code AND lp.branch = s.branch
WHERE COALESCE(s.available_qty, 0) > 0
  AND COALESCE(iw.value_3m, 0) <= 0
  AND COALESCE(iw.value_12m, 0) <= 0
  AND (lp.last_purchased_on IS NULL OR lp.last_purchased_on < b.from_12m);


-- ---------------------------------------------------------------------------
-- v_item_types - one row per distinct item NAME
--
-- A "type" is a distinct name, not a distinct item_code: each code is a
-- name + spec variant, so Round Bar alone is over a thousand codes but one
-- type. Counting codes overstates a type question more than twentyfold.
-- ---------------------------------------------------------------------------
DROP VIEW IF EXISTS v_item_types CASCADE;
CREATE VIEW v_item_types AS
SELECT lower(trim(i.name))        AS item_type,
       MIN(i.name)                AS display_name,
       COUNT(*)                   AS item_codes,
       MIN(i.category)            AS category
FROM items AS i
WHERE i.name IS NOT NULL AND trim(i.name) <> ''
GROUP BY lower(trim(i.name));


-- ---------------------------------------------------------------------------
-- v_item_consumption_monthly - the demand signal, per item per month
--
-- Consumption is everything issued: EVERY issuance status counts (Issue, Hold,
-- HoldIssuence), as the dashboards count it (ERP admin, 2026-12-03;
-- calculations.md, "Consumption and issued").
--
-- CREATE OR REPLACE, not drop-then-create, so the read-only role's grant
-- survives. Keep the columns, their order and their types unchanged.
-- ---------------------------------------------------------------------------
CREATE OR REPLACE VIEW v_item_consumption_monthly AS
SELECT iss.item_code,
       date_trunc('month', iss.from_date)::date AS period,
       SUM(COALESCE(iss.quantity, 0))           AS quantity,
       SUM(COALESCE(iss.total_price, 0))        AS value,
       COUNT(*)                                 AS issue_lines
FROM issuance AS iss
WHERE iss.from_date IS NOT NULL
GROUP BY iss.item_code, date_trunc('month', iss.from_date);




-- ---------------------------------------------------------------------------
-- v_item_demand_picture - everything an "how are we doing on <item>" question
-- needs, in one row per item.
--
-- Exists because the four-lens answer for an item always wants the same six
-- figures, and assembling them from five tables per question produced a
-- different query (and a different number) every run:
--
--   DESCRIPTIVE   current stock, what we issued lately, how many days that
--                 stock covers
--   DIAGNOSTIC    is there open demand, how big, and when is the next delivery
--   PRESCRIPTIVE  how much short we are once stock and incoming are counted
--
-- DAYS OF COVER (ERP admin, 2026-12-03; calculations.md, "Days of cover") is
-- the Stores dashboard's rule (inventory.calculations.days_of_cover over
-- inventory.helpers.consumption_map), restated here and held equal to it by
-- the parity tests:
--   * available quantity, summed over the branches holding the item,
--   * divided by the average daily quantity issued over the 90 days ending at
--     the latest issuance in the data, every status, counted only at the
--     branches that hold the item (issuance elsewhere cannot deplete it),
--   * NULL when nothing is available or nothing was issued: "we cannot tell",
--     never zero and never infinity,
--   * rounded half up to one decimal, after rounding to six.
-- Every window here ends at the latest issuance in the data, not today: the
-- issuance table is historical. data_through says where it ends.
--
-- suggested_buy_qty is DEMAND-DRIVEN, not a reorder policy: it is what open
-- requisitions ask for that stock and incoming shipments do not already cover.
-- No safety-stock target is invented here, because nobody has set one. To add
-- a cover target, multiply daily_burn by the days wanted and add it.
-- ---------------------------------------------------------------------------
-- Dropped rather than replaced: CREATE OR REPLACE cannot insert a column into
-- the middle of an existing view's column list, and this view gains columns as
-- the answer it feeds grows.
CREATE VIEW v_item_demand_picture AS
WITH win AS (
    SELECT MAX(i.from_date)          AS data_through,
           MAX(i.from_date) - 90     AS cover_start,
           MAX(i.from_date) - 365    AS year_start
    FROM issuance AS i
),
-- Issued in the cover window (the "3 months" of issued_qty_3m: the 90 days
-- ending at the latest issuance), at every branch, every status.
recent AS (
    SELECT i.item_code,
           SUM(COALESCE(i.quantity, 0))            AS issued_qty_3m,
           COUNT(*)                                AS issue_lines_3m
    FROM issuance AS i
    CROSS JOIN win AS w
    WHERE i.from_date BETWEEN w.cover_start AND w.data_through
    GROUP BY i.item_code
),
last_issue AS (
    SELECT i.item_code, MAX(i.from_date) AS last_issued_on
    FROM issuance AS i
    GROUP BY i.item_code
),
-- Issued in the 365 days ending at the latest issuance, every status.
yearly AS (
    SELECT i.item_code,
           SUM(COALESCE(i.quantity, 0))            AS issued_qty_12m,
           COUNT(*)                                AS issue_lines_12m
    FROM issuance AS i
    CROSS JOIN win AS w
    WHERE i.from_date BETWEEN w.year_start AND w.data_through
    GROUP BY i.item_code
),
-- The burn behind days of cover: the cover window's issued quantity at the
-- branches holding the item.
burn AS (
    SELECT i.item_code,
           SUM(i.quantity)                         AS burn_qty
    FROM issuance AS i
    CROSS JOIN win AS w
    WHERE i.from_date BETWEEN w.cover_start AND w.data_through
      AND i.quantity IS NOT NULL
      AND EXISTS (SELECT 1 FROM stock AS s
                  WHERE s.item_code = i.item_code AND s.branch = i.branch)
    GROUP BY i.item_code
),
demand AS (
    SELECT sr.item_code,
           SUM(COALESCE(sr.pending_quantity, 0))   AS open_demand_qty,
           COUNT(*)                                AS open_requisitions,
           MIN(sr.required_date)                   AS earliest_required_date,

           -- How much of the open demand has ALREADY been bought. Without this
           -- an answer says "buy 18,660 kg" while a purchase is half done.
           SUM(COALESCE(sr.pur_quantity, 0))       AS demand_purchased_qty,

           -- WHERE each requisition has got to, worst-first is not knowable
           -- here so they are listed alphabetically with their counts. This is
           -- a SUMMARY column on an already per-item row, not a rollup of
           -- records that should have stayed separate.
           STRING_AGG(
               DISTINCT sr.status || ' x' || sr.n::text, ', '
           )                                       AS demand_statuses,
           bool_or(sr.overdue)                     AS demand_overdue
    FROM (
        SELECT sr2.item_code,
               sr2.pending_quantity,
               sr2.pur_quantity,
               sr2.required_date,
               COALESCE(sr2.status, 'Unknown')     AS status,
               COUNT(*) OVER (
                   PARTITION BY sr2.item_code, COALESCE(sr2.status, 'Unknown')
               )                                   AS n,
               CASE
                   WHEN sr2.required_date IS NOT NULL
                    AND sr2.required_date < CURRENT_DATE THEN true
                   ELSE false
               END                                 AS overdue
        FROM store_requisition sr2
        WHERE COALESCE(sr2.pending_quantity, 0) > 0
          -- A rejected line is never pending (ERP admin, 2026-12-03).
          AND sr2.status IS DISTINCT FROM 'StoreRejected'
    ) sr
    GROUP BY sr.item_code
),
-- item_code moved off consignment_items onto consignment_order_items (see
-- the note on v_import_shafts above) - joined via the NOT NULL
-- order_item_id, so this stays an INNER JOIN. quantity, eta and
-- current_status are per-batch facts and stay where they were.
incoming AS (
    SELECT oi.item_code,
           SUM(COALESCE(ci.quantity, 0))           AS incoming_qty,
           COUNT(DISTINCT c.id)                    AS incoming_consignments,
           MIN(c.eta)                              AS earliest_eta,
           STRING_AGG(
               DISTINCT c.current_status, ', ' ORDER BY c.current_status
           )                                       AS incoming_statuses
    FROM consignment_items ci
    JOIN consignments c
      ON c.id = ci.consignment_id
     AND c.is_deleted = false
     AND c.current_status NOT IN ('Arrived at Works', 'Order Cancelled')
    JOIN consignment_order_items oi
      ON oi.id = ci.order_item_id
    WHERE ci.is_deleted = false
      AND oi.item_code IS NOT NULL
    GROUP BY oi.item_code
)
SELECT p.item_code,
       p.item_name,
       p.rank,
       p.branch_ranks,
       p.available_qty,
       p.stock_qty,
       p.hold_qty,

       COALESCE(r.issued_qty_3m, 0)                AS issued_qty_3m,
       COALESCE(r.issue_lines_3m, 0)               AS issue_lines_3m,
       li.last_issued_on,
       w.cover_start                               AS issued_since,
       w.data_through,

       COALESCE(y.issued_qty_12m, 0)               AS issued_qty_12m,
       COALESCE(y.issue_lines_12m, 0)              AS issue_lines_12m,

       -- Average daily quantity issued over the cover window at the branches
       -- holding the item.
       ROUND(COALESCE(bu.burn_qty, 0) / 90.0, 4)   AS daily_burn,

       CASE
           WHEN p.available_qty <= 0 OR COALESCE(bu.burn_qty, 0) <= 0 THEN NULL
           ELSE ROUND(ROUND(p.available_qty * 90 / bu.burn_qty, 6), 1)
       END                                         AS days_of_cover,

       COALESCE(d.open_demand_qty, 0)              AS open_demand_qty,
       COALESCE(d.open_requisitions, 0)            AS open_requisitions,
       d.earliest_required_date,
       d.demand_statuses,
       COALESCE(d.demand_purchased_qty, 0)         AS demand_purchased_qty,
       COALESCE(d.demand_overdue, false)           AS demand_overdue,

       COALESCE(i.incoming_qty, 0)                 AS incoming_qty,
       COALESCE(i.incoming_consignments, 0)        AS incoming_consignments,
       i.earliest_eta,
       i.incoming_statuses,

       GREATEST(
           0,
           COALESCE(d.open_demand_qty, 0)
           - p.available_qty
           - COALESCE(i.incoming_qty, 0)
       )                                           AS suggested_buy_qty
FROM v_item_stock_position p
CROSS JOIN win w
LEFT JOIN recent     r  ON r.item_code = p.item_code
LEFT JOIN last_issue li ON li.item_code = p.item_code
LEFT JOIN yearly     y  ON y.item_code = p.item_code
LEFT JOIN burn       bu ON bu.item_code = p.item_code
LEFT JOIN demand   d ON d.item_code = p.item_code
LEFT JOIN incoming i ON i.item_code = p.item_code;
