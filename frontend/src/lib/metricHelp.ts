import type { MetricHelp } from '@/components/MetricInfo'

export function withBasis(help: MetricHelp, basis?: string | null): MetricHelp {
  return basis ? { ...help, basis } : help
}


export function withStandard(help: MetricHelp, standard?: string | null): MetricHelp {
  return standard ? { ...help, standard } : help
}


export function measuredOn(n: number | null | undefined, total: number, noun: string) {
  if (n === null || n === undefined) return undefined
  return `Measured on ${n.toLocaleString()} of ${total.toLocaleString()} ${noun} that carry both dates needed.`
}

/* ---------------------------------------------------------------- imports */

export const IMPORTS_HELP: Record<string, MetricHelp> = {
  totalValue: {
    what: 'What the imports in this period are worth, in rupees.',
    how: 'The PKR total booked against each consignment. Where none was booked, the value is rebuilt from the item lines (quantity x unit price at that consignment’s own rate) rather than counted as zero. Never a live rate, so a printed figure does not change afterwards.',
    differs: 'Covers EVERY status, arrived consignments included — so it is the same figure, on the same population, as Import Value on the Overview. In Process, Arrived and Cancelled split it three ways. Shafts Value covers only the shaft item lines.',
  },
  arrived: {
    what: 'The money that has landed at works, and how many consignments it is.',
    how: 'Consignments in the window at "Arrived at Works".',
    differs: 'Cancelled is the other terminal state — work abandoned rather than completed — so the two are never folded together.',
  },
  cancelled: {
    what: 'Consignments cancelled rather than delivered, and what they were worth.',
    how: 'Status is "Order Cancelled". They are still shown because the order existed, but they carry no arrival date so they never enter the delay figures.',
    differs: 'Arrived is work that completed; this is work that stopped. Both are terminal, which is why neither is in In Process.',
  },
  shaftsValue: {
    what: 'What the shaft items specifically are worth — the material the business tracks most closely.',
    how: 'Quantity x unit price at the booked rate, for the shaft lines: every import line whose item name says forged and bar (a forged steel bar or round bar), the one shaft definition. This is the one figure here read from the ITEM LINES rather than the consignment total — a consignment-level total cannot say what the shafts inside it were worth.',
    differs: 'Total Value is every item imported; this is the shaft lines alone, which is a much smaller number.',
  },
  efs: {
    what: 'How many consignments came in under the EFS scheme rather than as regular imports.',
    how: 'Read from the EFS column on the imports sheet. Records where the sheet says nothing are shown as "Not stated" rather than counted as regular.',
    differs: 'The percentage of stated records is shown separately — most records do not state it, so a share of everything and a share of the stated ones are very different numbers.',
  },
  inProcess: {
    what: 'The money still moving through the pipeline, and how many consignments it is.',
    how: 'Consignments in the window whose status is not "Arrived at Works" or "Order Cancelled", valued exactly as Total Import Value is.',
    differs: 'In Process + Arrived + Cancelled = Total Import Value. This screen used to hide arrived consignments entirely, which is why it disagreed with the Overview by Rs 52.7m.',
  },
  demandsReceived: {
    what: 'Every import demand in this period, finished or not.',
    how: 'A count of consignments. Processed plus In Process always adds back to this.',
    differs: 'In Process is the unfinished subset of this figure.',
  },
  deliveryDelay: {
    what: 'How often imports reach the factory meaningfully later than they were needed.',
    how: 'ETA Works minus the required date. More than SEVEN days late counts as delayed; anything from arriving early up to a week late is on time, because a day or two of slip is normal port and sailing scheduling rather than a problem to chase. Only consignments carrying both dates can be measured.',
    differs: 'Average Days Late describes only the delayed ones — how bad they are, not how often.',
  },
  avgDaysLate: {
    what: 'When an import is late, how late it typically is.',
    how: 'The average of (ETA Works minus required date) across the delayed consignments only. Early arrivals are excluded so they cannot cancel out the late ones.',
    differs: 'Delivery Delay % is how OFTEN imports are late; this is how MUCH.',
  },
  suppliers: {
    what: 'How many distinct suppliers these imports came from.',
    how: 'Distinct suppliers on the consignments in this period.',
  },
}

/* -------------------------------------------------------------- purchases */


export const PURCHASES_HELP: Record<string, MetricHelp> = {
  totalValue: {
    what: 'What local procurement spent in this period.',
    how: 'The sum of the amount on every purchase line falling in the window, except Import (HQ1), the in-house import channel. Which date the window measures is yours to choose: PO date (when the order was placed) or purchase date (when it was bought).',
    differs: 'Like Top Supplier and the supplier chart, it leaves out Import (HQ1), the in-house import channel. Lines with no supplier (in-house companies) are in this total but in no supplier figure.',
  },
  orders: {
    what: 'How many purchase orders the lines in this period belong to.',
    how: 'Distinct PO numbers. One PO usually covers several item lines; nothing on this screen counts lines.',
    differs: 'The delayed and completed figures count LINES, not orders.',
  },
  avgOrderValue: {
    what: 'What a typical purchase order is worth.',
    how: 'Total value divided by the number of distinct POs.',
  },
  delayed: {
    what: 'How many purchase lines were bought after the date they were required.',
    how: 'An ORDER is Delayed when any of its lines was bought after the date it was required. Worst case wins: an order is not on time while any part of it is late.',
    differs: 'Average Delay tells you how many days late those lines were; this is just how many.',
  },
  onTimeRate: {
    what: 'The share of purchased lines that were bought by the date they were needed.',
    how: 'On Time orders divided by all orders that have actually been purchased. Counted over ORDERS (distinct POs), not item lines.',
    differs: 'This counts lines; Orders counts POs.',
  },
  avgDelay: {
    what: 'When purchasing runs late, how late it typically is.',
    how: 'The average of (purchase date minus required date) across the LATE orders only, so orders bought early do not mask them. Each order’s own figure is the average of ITS late lines, so one very late line no longer speaks for a whole order. Open the list icon for the per-line breakdown — the PO, the item and how late each one was.',
    differs: 'Delayed Orders is how MANY ran late; this is how late they ran.',
  },
  topSupplier: {
    what: 'The vendor the business spent most with in this period.',
    how: 'Highest total amount, excluding Import (HQ1) — that is the in-house import channel, not a supplier, and it is the largest line in the table.',
    differs: 'Total Value leaves out Import (HQ1) too, but also counts lines with no supplier.',
  },
}

/* --------------------------------------------------------------- overview */

export const OVERVIEW_HELP: Record<string, MetricHelp> = {
  importValue: {
    what: 'The import book: what is still moving, plus what landed in this period.',
    how: 'In Process (all time) + Arrived (this period). The two never overlap — in process is everything that is neither arrived nor cancelled — so the counts add up as well as the money. Only the Arrived half follows the period and the date selector.',
    differs: 'Procurement Value is what was bought locally; this is what was imported. Cancelled consignments are in neither half and are not counted here.',
  },
  importsInProcess: {
    what: 'The money still moving through the pipeline, and how many consignments it is.',
    how: 'Every live consignment that has not reached "Arrived at Works" and was not cancelled, valued at its booked PKR total (or its item lines at the booked rate where no total was entered). ALL TIME: a pipeline is where things are right now, so this does not move when you change the period.',
    differs: 'Equal to the "All in process" tile on the Imports dashboard, to the rupee. Arrived follows the period; this does not.',
  },
  importsArrived: {
    what: 'The money that landed at works in this period, and how many consignments it is.',
    how: 'Item LINES at "Arrived at Works" whose consignment\'s ETA at works falls in the period, valued per line. A consignment falls in one period, with all of its lines.',
    differs: 'Equal to the Imports dashboard\'s headline and its "Arrived at Works" tile, to the rupee. Cancelled is the other terminal state — work abandoned rather than completed — so the two are never folded together.',
  },
  importsCancelled: {
    what: 'Consignments that were cancelled, and what they were worth.',
    how: 'Consignments in the window at "Order Cancelled".',
    differs: 'Arrived is work that completed; this is work that stopped. Both are terminal, which is why neither is in the In Process figure.',
  },
  importsDelayed: {
    what: 'Consignments that landed materially later than they were needed, and what they were worth.',
    how: 'ETA at works minus the required date, counted as delayed only beyond a 7-day grace — a slip of a day or two is normal port scheduling, not a problem to chase. Only consignments carrying both dates can be measured.',
    differs: 'In Process says what has not arrived yet; this says what did arrive, late. The two overlap only where a consignment is both still moving and already past its date.',
  },
  shafts: {
    what: 'How the shaft material — the item the business watches most closely — is moving.',
    how: 'Consignments carrying a shaft line, split by whether they have reached works yet. A shaft is any forged steel bar or round bar: the item name says forged and bar.',
    differs: 'Counted in consignments, not item lines: one consignment carrying six shaft rows is one.',
  },
  procurementValue: {
    what: 'What local procurement spent in this period.',
    how: 'Total amount on purchase lines in the window, except Import (HQ1), the in-house import channel, counted as ORDERS (distinct POs) rather than lines. The window measures the PO date by default; switch it to the purchase date with the control above.',
    differs: 'Import Value covers goods bought abroad; this is domestic purchasing only.',
  },
  procurementDelay: {
    what: 'How often local purchasing lands after the date it was needed.',
    how: 'Orders bought after the date they were required, over the orders that have a required date at all. Both are counted within whichever date the section is filtered on.',
    differs: 'Cycle Time is how LONG buying takes; this is how often it is late.',
  },
  cycleTime: {
    what: 'How long it takes from a store raising demand to the purchase being made.',
    how: 'Average days from the store demand date to the purchase date. Orders where the demand date falls after the purchase are excluded as data errors rather than counted as negative time.',
    differs: 'Delay Rate measures lateness against a required date; this measures duration regardless of whether it was late.',
  },
  truckingCost: {
    what: 'What has been spent moving goods by road.',
    how: 'Actual freight summed across the trucking jobs in the window. ETD means the job’s execution date; ETA means its arrival at works. Jobs with no movement type are shown separately as Unclassified rather than folded into a category they may not belong to.',
    differs: 'There is no "Local" movement type in the data and none can be inferred, so those jobs are Unclassified rather than guessed at.',
  },
  shipmentsHandled: {
    what: 'How many logistics orders (batches) have moved in the window.',
    how: 'Export logistics orders falling in the window, every job kind included (standard and customer-rework). Import consignments are not counted here — they have their own figures in the Imports section of this screen. Most logistics orders carry no ETD or arrival date, so this covers only the dated ones; the note above the section says how many.',
    differs: 'Unlike Trucking Cost this counts shipments, not money.',
  },
  stockValue: {
    what: 'What is sitting in the stores right now.',
    how: 'Stock value summed across every store, counted as distinct ITEMS rather than item-at-a-branch records.',
  },
  stockDays: {
    what: 'How long available stock would last at the rate it is being used.',
    how: 'AVAILABLE value divided by the average value issued per day over THIS SECTION’S PERIOD — the same window the Issued tile beside it uses. In rupees, because a store holds many units that cannot be added together. The period is clipped to the span the issuance data actually covers, so selecting a range that runs past the end of the data does not inflate the figure.',
    differs: 'The numerator is Available Value, not the Stock Value tile beside it — stock on hold is owned but cannot be issued, so it is not cover. The Stores dashboard’s own Stock Days divides the same available value but over a FIXED 12-month window rather than a period, so the two screens will differ whenever this period is not those 12 months. That is deliberate, not a discrepancy.',
  },
  byFactoryStockValue: {
    what: 'What each factory could issue off its shelves right now.',
    how: 'AVAILABLE value summed over that factory’s own stock rows — what is on hold is owned but cannot be issued. A snapshot of today; it does not move with the period. The five columns add up to the Available Value figure on the Stock Value card above, NOT to the stock value beside it.',
    differs: 'The Stock Value card is the only figure in this section that still counts held stock. Every row of this table, and every movement share in it, is the available figure.',
  },
  byFactoryStockDays: {
    what: 'How long each factory’s available stock lasts at the rate that factory is using it.',
    how: 'The same figure as the Stock Days card, computed per factory: that factory’s AVAILABLE value divided by its average value issued per day over the section’s period. Follows the period.',
    differs: 'It divides the Available Value row above it — the same column, so the two reconcile. The card above is the whole business, not an average of these five.',
  },
  byFactoryFast: {
    what: 'What each factory holds in stock that is genuinely turning over.',
    how: 'Positions (an item at a factory) issued from in the last 3 months, judged at each factory on its own issuance, valued at their AVAILABLE value — what is on hold cannot move, so it is in no class. Fixed 3- and 12-month windows ending at the latest issuance: this does NOT change with the period.',
    differs: 'The three Movement rows do not add up to the Available Value row above. A position bought within the last 12 months is unclassified and appears in no row — it has not had the chance to move yet. Positions with nothing available are in no row either, and are not in that Available Value row either, so they are not the gap.',
  },
  byFactorySlow: {
    what: 'Stock that moved within the year but not in the last 3 months.',
    how: 'Positions with issuance in the last 12 months but none in the last 3, judged at each factory on its own issuance, valued at their AVAILABLE value. Fixed windows — unaffected by the period.',
    differs: 'Fast-moving moved within 3 months; Dead has not moved at all.',
  },
  byFactoryDead: {
    what: 'Money standing still at each factory.',
    how: 'Positions (an item at a factory) with stock available, NO issuance there in the 12 months ending at the latest issuance (any status), and not purchased for that factory in that time either, valued at their AVAILABLE value. Judged per factory: an item dead here is dead here whatever another factory does. Fixed windows, so it does not change with the period.',
    differs: 'The four columns add up to the Dead Stock card above, and match the Stores dashboard’s own by-branch chart exactly.',
  },
  byFactoryTurnover: {
    what: 'How many times a year that factory’s stock turns over.',
    how: '365 divided by Stock Days, so it follows the section’s period and is ANNUALISED — a one-month period still answers “at this month’s rate, how many times per year”. Multiplying this row by the Stock Days row above returns 365.',
    differs: 'It is the reciprocal of the row above, not a separate measurement, and so rests on available value too. Blank wherever Stock Days is blank.',
  },
  deadStock: {
    what: 'Stock that has not moved at all — the money standing still.',
    how: 'Positions (an item at a store) with stock available, no issuance there within the threshold (ending at the latest issuance in the data) and no purchase for that store in it, valued at their available value. Judged per store: an item dead at one store is dead there whatever another store does.',
    differs: 'Stock Value is everything held; this is the part of it nobody has drawn on.',
  },
  exportOrders: {
    what: 'How many logistics orders in this period are export business.',
    how: 'Orders with order type "Export" whose chosen date falls in the window.',
    differs: 'Only exports carry dates, so in practice this is nearly the whole windowed count. The Undated tile holds the rest.',
  },
  localOrders: {
    what: 'How many logistics orders are local business, across the whole book.',
    how: 'Every order with order type "Local". NOT filtered by the period above, deliberately: not one local order records a sailing, arrival, gate-out or port-in date, so a windowed count would read zero in every period there has ever been \u2014 which says "no local business" rather than "local orders are undated".',
    differs: 'Export Orders beside it IS windowed. The two sit on different bases, which is why this one says "all time" on its face instead of leaving you to assume they match.',
  },
  packedTonnage: {
    what: 'How much packed, undispatched weight is sitting ready to go in this period.',
    how: 'Gross weight summed across the packages packed in the window, in tonnes — only for orders still at "Under Production" or "Under Packing". Once an order reaches "Dispatched" or later its packed weight has already left, so it drops out of this figure.',
    differs: 'This is what PACKING handled and hasn’t yet shipped; Trucking Cost is what ROAD movement cost. A package can be packed in one month and trucked (dispatched) in the next — the two numbers are never meant to describe the same shipment at the same time.',
  },
  transitTime: {
    what: 'How long a shipment takes from sailing to arrival.',
    how: 'Average days from ETD to actual arrival. Orders arriving before they sailed are excluded as data errors rather than counted as negative transit.',
    differs: 'Measured only on the orders recording BOTH dates, which is a minority of the book — the basis line says how many.',
  },
  issued: {
    what: 'What left the stores in this period, and across how many distinct items.',
    how: 'Issuance value summed over the window, with items counted by ITEM CODE folded across the branches that issued them — the same unit the Inventory dashboard counts, so the figure is identical on both screens.',
    differs: 'Stock Value is what is on the shelf right now; this is what went out over the period. Days of Stock is the two divided into each other.',
  },
}

/* -------------------------------------------------------------- inventory */

export const INVENTORY_HELP: Record<string, MetricHelp> = {
  issued: {
    what: 'What left the stores in the chosen period, and across how many distinct items.',
    how: 'Issuance value summed over the window, with items counted by ITEM CODE folded across the branches that issued them — the same unit the Overview’s Stores section uses, so the figure is identical on both screens.',
    differs: 'This replaced the fixed 12-month and 3-month tiles, which asked one question at two lengths nobody chose. Those windows still drive the movement split and the days-of-stock runway; they are just no longer tiles. Stock Value is what is on the shelf now, this is what went out.',
  },
  stockValue: {
    what: 'What the stock on hand is worth across every store.',
    how: 'Stock value summed across every store, counted as distinct ITEMS rather than item-at-a-branch records. A snapshot of today, not a period figure.',
    differs: 'Available Value excludes stock that is held or reserved.',
  },
  availableValue: {
    what: 'What of the stock is actually free to use.',
    how: 'Available value summed per item across the stores holding it — stock value less anything held.',
    differs: 'Total Stock Value counts everything, including held stock.',
  },
  stockDays: {
    what: 'How long available stock would last at the rate it is being used.',
    how: 'AVAILABLE value — the Available Value tile’s own figure — divided by the average value issued per day over the last 12 months. Measured in rupees because a store holds many different units — adding kilograms to pieces would mean nothing.',
    differs: 'It divides Available Value, not Total Stock Value: stock on hold is owned but cannot be issued, so it is not cover. This is the whole business; the per-branch chart breaks the same figure down by store.',
  },
  issued12m: {
    what: 'What left the stores over the last 12 months.',
    how: 'The total value issued in the 12 months up to the most recent issuance in the data.',
    differs: 'The 3-month figure is the recent slice of this one — it is not a separate total to be added.',
  },
  issued3m: {
    what: 'What left the stores over the last 3 months — the recent run rate.',
    how: 'The total value issued in the 92 days up to the most recent issuance in the data.',
    differs: 'This is INCLUDED in the 12-month figure, not additional to it.',
  },
  deadStock: {
    what: 'Stock that has not moved at all in a year — the money sitting still.',
    how: 'POSITIONS with something AVAILABLE and no issuance at all in the last 12 months, valued at their available value. A position with nothing issuable is not dead stock, it is no stock, and it is counted by the Out of Stock tile instead.',
    differs: 'Slow moving positions DID move in the last year, just not in the last 3 months.',
  },
  fastMoving: {
    what: 'Positions that have been issued recently and are genuinely turning over.',
    how: 'Positions with something AVAILABLE and at least one issuance in the last 3 months at that factory, valued at their available value.',
    differs: 'Slow moving positions moved within the year but not the last 3 months; dead ones have not moved at all. A position with nothing available is in none of the three — what is on hold is not turning over.',
  },
  stockByCategory: {
    what: 'Where the issuable money on the shelves actually sits, by item category.',
    how: 'AVAILABLE value summed per category, over the same positions every other figure on this page counts — so it follows the filters above and the six bars add up to Available Value exactly.',
    differs: 'The bars add up to Available Value, NOT to the Stock Value tile beside it — that tile is the one figure on this page that still counts stock on hold. "Others" is not one category: it combines every category outside the top five, and its tooltip says how many.',
  },
  daysOfCover: {
    what: 'How long this item lasts at the rate it has actually been used.',
    how: 'Available quantity, summed across the stores holding the item, divided by the average quantity issued per day over the LAST 90 DAYS of issuance. Consumption at a store that holds none of the item is not counted — it cannot deplete what we hold.',
    differs: 'NOT the Stock Days tile. That one is RUPEES over a 12-month window for a whole store; this is UNITS over 90 days for one item. Blank means nothing has been issued recently, or nothing is available — not zero days left.',
  },
  movementSplit: {
    what: 'How much of what this section can issue is actually turning over.',
    how: 'Positions holding something AVAILABLE, classed on that factory’s own issuance, and valued at their available value.',
    differs: 'The three shares are of this section’s available value and do NOT add to 100%. A position bought inside the last 12 months is too new to judge and is in none of the three; positions with nothing available are in neither the classes nor the denominator.',
  },
  itemClasses: {
    what: 'Five lenses over the same filtered set of positions.',
    how: 'Dead / Slow / Fast come from the movement split above and cover exactly what it counted — positions holding something available. "Out of stock" is the opposite set: nothing available. "Running out soon" is 30 days of cover or less — a figure the business chose, not one derived from the data.',
    differs: 'THE OPTIONS OVERLAP. Dead, Slow and Fast divide the classified items between them, but Out of stock and Running out soon cut across all three — an item can be fast-moving and about to run out, which is the case worth finding. The counts will not add up to the total, and are not meant to.',
  },
  outOfStock: {
    what: 'Lines with nothing available to issue.',
    how: 'Available quantity is zero or less.',
    differs: 'Below Reorder still has stock, just less than its reorder level.',
  },
  belowReorder: {
    what: 'Lines that still have stock but have dropped under their reorder level.',
    how: 'Available quantity is below the reorder level derived from requisition demand and lead time.',
    differs: 'Out of Stock has already run out; these have not yet.',
  },
}


/* -------------------------------------------------------------- logistics */

export const LOGISTICS_HELP: Record<string, MetricHelp> = {
  shipments: {
    what: 'How many shipment batches on the shipping plan fall in this period.',
    how: 'Batches with their own row on the shipping plan whose chosen date — sailing (ETD) or arrival (ETA) — lands in the window. The Shipments picker narrows them to FOB or to every other incoterm.',
    differs: 'Packages on the Packing tab counts PACKAGES, several of which can sit under one batch, so the two numbers are not meant to match.',
  },
  onTimeArrival: {
    what: 'Shipments that reached the port of discharge on or before the date the carrier '
      + 'gave. This is the promise the customer is told, so it is the figure this team is '
      + 'asked about even where the cause lies with the shipping line.',
    how: 'Actual arrival on or before CRO arrival. The denominator is NOT the Shipments '
      + 'tile — only shipments carrying BOTH dates can be judged, which is why the count '
      + 'beneath the figure states its own total.',
    differs: 'It pairs with "Arrived late" over the same denominator, so the two sum to '
      + '100%. Part of the gap is a recording artefact rather than a late ship: the CRO '
      + 'date is written once and is never revised when the line reschedules.',
  },
  lateArrival: {
    what: 'Shipments that reached the port of discharge after the date the carrier gave, '
      + 'and by how long on average.',
    how: 'Actual arrival after CRO arrival, over the shipments carrying both dates. The '
      + 'average is over the late ones only, not over everything.',
    differs: 'The mirror of "Arrived on time" — same denominator, and the two sum to '
      + '100%. Read the average with the caveat that the CRO date is never revised when '
      + 'a line reschedules, so some of this is bookkeeping rather than delay.',
  },
  delivered: {
    what: 'Shipments that have reached the customer.',
    how: 'Orders at status "Delivered" within the period.',
    differs: 'Transport’s Delivered counts trucking JOBS, which is a different unit and a different table.',
  },
  countries: {
    what: 'How many destination countries these shipments went to.',
    how: 'Distinct origin/destination countries on the orders in the period.',
  },
  orderTypes: {
    what: 'The orders in this period, split into export, local and not stated.',
    how: 'Counted in the window on the date you chose above.',
    differs: 'Local reads zero in every period because local orders carry no date at all — not because there is no local business. The basis line says how many exist outside every window.',
  },
  packages: {
    what: 'How many boxes are packed and still undispatched in this period.',
    how: "The packing sheet's Pkgs. count SUMMED, for Packed-status lines whose batch's chosen date — packing date, or Actual RFD — falls in the window, AND whose order hasn't reached \"Dispatched\" or later. Not a row count: one packing line covers a whole job and routinely stands for several boxes, so the list behind this tile is a smaller number of LINES.",
    differs: 'Orders Packed counts ORDERS. One order carries many boxes. Once an order is dispatched, its boxes drop out of this tile even though they were genuinely packed.',
  },
  packed: {
    what: 'Orders whose packing is finished, against the orders in this period.',
    how: 'Orders (batches) at packing status "Packed" within the window. Counted per ORDER, not per box — the tile beside it counts boxes.',
    differs: 'Packages counts BOXES. A single packed order can hold dozens.',
  },
  packingMaterialReadiness: {
    what: 'The share of batches whose packing material was manufactured by its own target date.',
    how: 'Actual packing-material date on or before its target, over batches carrying both. The target is set at Actual RFD minus five days.',
    differs: 'Packing Material Delays is the same measure as a count. Both are shown so this screen reconciles with the Packing KPI tab, which reports the rate.',
  },
  biltyStatus: {
    what: 'Where every trip stands on its bill / bilty paperwork.',
    how: 'Per TRIP. Cleared means the Bill/Builty Status column records Yes (matched case-insensitively \u2014 the column is free text). A trip IRS pays for with nothing recorded counts as NOT cleared, because the business counts unrecorded paperwork against itself. A trip the customer settles direct with the carrier has no IRS bill to chase and is its own bucket, as is a trip whose payment term is not recorded at all.',
    differs: 'Cut by movement type, because the flows are nothing alike \u2014 inbound and outbound clear about 88% of what they are billed for while intrafactory clears 27%, and intrafactory is two thirds of the book, so it drags the overall rate down on its own. There is no per-vehicle version of this and there cannot be one: the status lives on the trip, no vehicle table carries an equivalent, and every trip in the book has exactly one vehicle. The headline rate counts only the trips IRS is billed for, which is the same denominator the Transport KPI uses.',
  },
  savingsByMonth: {
    what: 'Quoted freight minus what was actually paid, month by month.',
    how: 'The Total Savings tile\u2019s own rule cut by month \u2014 compared PER TRUCK, over trucks carrying both a quote and a cost, and signed so an overrun counts against the month. A zero on either side is an unfilled cell, not a figure, so that truck is not comparable.',
    differs: 'It rests on the 249 trips that are comparable at all, not the full trip count on the chart above \u2014 each point carries its own. An overrun shows as a dip below the axis rather than being floored at zero.',
  },
  savingsByMovementMonth: {
    what: 'How the monthly savings splits between the flows.',
    how: 'The same savings, per movement type per month, with a separate bar per flow side by side.',
    differs: 'INTRAFACTORY IS ABSENT BY CONSTRUCTION, not missing: its sheet has a single freight column, so an intra trip has no quote to compare and can never appear here \u2014 a flat zero bar would have read as "saved nothing". A bar below the axis is a month that flow ran over quote.',
  },
  tripsByMonth: {
    what: 'How many trips ran each month.',
    how: 'Trips bucketed by their execution date \u2014 every live trip carries one, so none falls out of the series.',
    differs: 'A count of trips only. What those trips cost is the chart beside this one, on its own axis \u2014 the two are deliberately not drawn in one frame, because a month can run fewer trips for more money and a shared frame invites reading a correlation into that.',
  },
  byMovementType: {
    what: 'What share of the trips each movement type takes.',
    how: 'Every trip in view counted against its movement type; the slice is sized by the TRIP COUNT and the percentage is drawn on it. Hovering gives the exact count, the share, and the total freight on those trips.',
    differs: 'The slice size and the freight in its tooltip pull in opposite directions, which is the point: intrafactory is most of the trips and the least of the money. A trip with no movement type recorded is its own Unclassified slice rather than being dropped.',
  },
  tripsByMovementMonth: {
    what: 'How the monthly trip count splits between inbound, outbound and intrafactory.',
    how: 'The same trips as the chart above, counted per movement type per month, with a separate bar per type side by side. The per-type values add up to that month’s total by construction — one server-side aggregate feeds both charts — and the total is in the tooltip heading.',
    differs: 'Read it beside the freight split: intrafactory is most of the TRIPS and the least of the MONEY, which neither chart shows on its own. The bars sit side by side rather than stacked so every flow starts from the same baseline and can be compared directly.',
  },
  freightByMovementMonth: {
    what: 'How the monthly freight splits between inbound, outbound and intrafactory.',
    how: 'The same freight as the chart above, summed per movement type per month, with a separate bar per type side by side. It rests on the same trips that record a figure, and the month total is in the tooltip heading.',
    differs: 'Inbound runs the fewest trips and carries the most freight; intrafactory is the other way round — which is why these bars look nothing like the trip bars above even though they count the same trips.',
  },
  freightByMonth: {
    what: 'What the freight cost on the trips executed in each month.',
    how: 'Actual freight summed over the trips whose execution date falls in the month.',
    differs: 'It rests only on the trips that record a figure \u2014 the tooltip states that per month, and it varies. A trip with no freight recorded adds nothing rather than counting as zero, so a month total is not a claim about every trip in the bar beside it.',
  },
  packingOnTimeTrend: {
    what: 'How on-time packing and delayed packing moved month by month.',
    how: 'Packing lines compared against their TARGET packing date, bucketed by the month they were packed in \u2014 the same rule as the On-Time and Delayed tiles above, so the chart and the tiles cannot disagree. The line count behind each month is in the tooltip.',
    differs: 'The two lines are exact mirrors: every measurable line is either on time or late, so the pair always sums to 100%. A month with nothing measurable is a gap, never a point at zero, and a month resting on fewer than ten lines is drawn hollow \u2014 one late line moves it a long way.',
  },
  packingByWorks: {
    what: 'Which works packed the lines in this view.',
    how: 'Every packing line counted under each works its batch names. The bars count lines; hover a bar for its gross weight and how many of those lines were actually weighed.',
    differs: 'The bars do NOT add up to the tab\u2019s line count: a batch can name more than one works and then counts under each, because no column splits a batch between them. The card states how many batches do this.',
  },
  packingCostPerKg: {
    what: 'What a kilogram costs to pack, at each works.',
    how: 'Total actual packing cost divided by total gross weight, per works \u2014 weighted, not the average of each batch\u2019s own rate. The unweighted average reads PKR 11.3/kg against a weighted 4.4 on General alone, because a few light batches with ordinary costs carry enormous per-kg rates.',
    differs: 'A batch counts only where it has BOTH a cost and a weight, and a recorded cost of zero is treated as an unfilled cell rather than as free packing. Each bar carries the number of batches behind it \u2014 they differ by an order of magnitude between works.',
  },
  packingCost: {
    what: 'What packing these shipments cost.',
    how: 'Actual packing cost summed once per batch across the packages in the period — a batch is costed once, however many packages it holds.',
    differs: 'Savings against the budgeted cost cannot be computed while no actual cost is recorded — it is reported as unavailable rather than as a confident zero.',
  },
  costSavings: {
    what: 'Budgeted packing cost minus what it actually cost.',
    how: 'Quoted minus actual packing cost, summed only over batches that carry BOTH figures — never a budget total compared against a differently-populated actual total.',
    differs: 'Positive means packing cost less than quoted; a batch missing either figure is left out of the basis rather than counted as zero savings.',
  },
  onTimePacking: {
    what: 'The share of batches packed by the date they were due to be packed.',
    how: 'Packing date on or before the TARGET packing date, which the packing sheet sets at Actual RFD plus one day. Counted over batches carrying both dates.',
    differs: 'Measured against the target packing date, not the first RFD — the packing KPI framework\'s KPI 4, and the same rule the Packing KPI tab reports, so the two screens carry one figure. Delayed Packing is its complement; the two sum to 100.',
  },
  delayedPacking: {
    what: 'Share of dated batches packed after their first RFD commitment.',
    how: 'Batches where packing date minus first RFD is positive, over every batch with both dates. Sums to 100% with On-Time Packing.',
  },
  avgRfdDelay: {
    what: 'How much the RFD commitment itself slipped, on average.',
    how: 'Actual RFD minus the FIRST RFD ever promised, averaged over batches that carry both.',
    differs: 'Avg Packing Delay asks whether PACKING kept up with the RFD commitment. This asks whether the commitment itself moved — a batch can be late on one and not the other.',
  },
  missingRfd: {
    what: 'Batches with no first RFD date recorded at all.',
    how: 'A straight count against total orders in scope — these batches cannot be measured for any of the RFD-based figures above.',
  },
  packingMaterialDelays: {
    what: 'Batches where packing material arrived later than its own target date.',
    how: 'Actual packing material mfg date later than the target date, counted over batches that carry both.',
  },
  jobs: {
    what: 'How many trucking trips ran in this period.',
    how: 'Trips whose execution date (or arrival at works, if you switch the filter) falls in the window. Inbound, outbound and intra-factory moves all count.',
    differs: 'Shipments counts sea/air ORDERS. A single export order can generate several road trips.',
  },
  jobsDelivered: {
    what: 'Trucking trips where every vehicle has been delivered.',
    how: 'A trip is Delivered only when all of its trucks are; while any is still moving it is In Progress.',
    differs: 'Shipments’ Delivered is about the sea/air shipment reaching the customer, not about the trucks.',
  },
  inboundFreight: {
    what: 'What INBOUND road movement cost in this period.',
    how: 'Actual freight summed across trips with movement type Inbound, within the window. Trips with no freight recorded count toward "trips" but add nothing.',
    differs: 'The Overview’s own "Trucking Cost" is every movement type, all trips to date — a different basis from this tab’s own window, not a duplicate of it.',
  },
  outboundFreight: {
    what: 'What OUTBOUND road movement cost in this period.',
    how: 'Actual freight summed across trips with movement type Outbound, within the window.',
  },
  intrafactoryFreight: {
    what: 'What INTRA-FACTORY road movement cost in this period.',
    how: 'Actual freight summed across trips with movement type Intrafactory, within the window — moves between the group’s own sites, not to or from a port.',
  },
  savings: {
    what: 'The gap between quoted and actual freight.',
    how: 'Quoted minus actual, summed per TRUCK, over the trucks that carry both figures.',
    differs: 'Intra-factory trips record only one freight figure, so they contribute nothing here by construction, not because they saved nothing.',
  },
}
