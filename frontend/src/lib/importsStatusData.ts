import { STAGE_GROUPS, stageOf, type StageKey } from './importsStages'
import { COUNTRIES } from './countries'
import {
  CONSIGNMENT_STATUSES,
  CLOSED_STATUS,
  DRAFT_DEFAULT_VALUES,
  SUBMITTED,
  emptyItem,
  type ConsignmentStatus,
  type ConsignmentDraft,
  type RequisitionType,
} from '@/features/importsStatus/schema'

/* -- self-contained seeded RNG so rows are deterministic ------------- */
function mulberry32(seed: number) {
  return () => {
    seed |= 0
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}
const rng = mulberry32(31)
const randInt = (lo: number, hi: number) => lo + Math.floor(rng() * (hi - lo + 1))
const pick = <T>(arr: readonly T[]): T => arr[Math.floor(rng() * arr.length)]
const iso = (d: Date) => d.toISOString().slice(0, 10)
const addDays = (from: string, n: number) => iso(new Date(+new Date(from) + n * 86_400_000))

export const BRANCHES = ['DemoCast', 'Northstar Brothers Unit 2', 'Northstar Engineering', 'Blueforge Engineering'] as const
export const SUPPLIERS = ['Demo Supplier 1', 'Demo Supplier 2', 'Demo Supplier 3', 'Demo Supplier 4', 'Demo Supplier 5', 'Demo Supplier 6', 'Demo Supplier 7', 'Demo Supplier 8'] as const
const SAMPLE_ORIGIN_CODES = ['CN', 'DE', 'SE', 'JP', 'KR', 'US']
export const ORIGINS = SAMPLE_ORIGIN_CODES.map(
  (code) => COUNTRIES.find((c) => c.code === code)!.name,
)
export const CURRENCIES = ['USD', 'EUR', 'JPY'] as const
export const REQUISITION_LABELS = ['Store', 'Engineering', 'Others'] as const
export const PAYMENT_INSTRUMENTS = ['LC', 'Adv', 'DP', 'CAD'] as const

const CATALOGUE = [
  ['Ball bearing 6205-2RS', 'BRG-6205', 'Pcs'],
  ['Oil seal TC 35x52x7', 'SEL-3552', 'Pcs'],
  ['V-belt SPB 2000', 'VBT-SPB2000', 'Pcs'],
  ['PLC S7-1500 CPU', 'PLC-1515', 'Pcs'],
  ['Proportional valve 4WRE', 'HYD-VLV4WRE', 'Pcs'],
  ['Alloy steel round bar 80mm', 'STL-RB80', 'Kg'],
  ['Servo drive SGD7S', 'SRV-SGD7S', 'Pcs'],
  ['Hydraulic seal kit', 'HYD-KIT01', 'Set'],
] as const

export interface ConsignmentItemRow {
  itemName: string
  itemCode: string
  quantity: number
  uom: string
  requisitionType: string
  referenceNo: string
  hsCode: string | null
  netWeight: number | null   // kg for the line's full quantity
  grossWeight: number | null // kg incl. packaging
  length: number | null      // cm
  width: number | null
  height: number | null
}

export interface ConsignmentRow {
  systemId: string
  branch: string
  supplier: string
  origin: string
  currency: string

  incoterm: string | null
  items: ConsignmentItemRow[]
  requisitionSummary: string // "Store", or "Store + Engineering" for a mixed consignment
  status: ConsignmentStatus
  requisitionDate: string | null
  requiredDate: string | null
  etd: string | null
  eta: string | null
  etaHistory: string[] // oldest first; slippage is current minus the first
  foreignValue: number
  exchangeRate: number
  rateDate: string
  paymentInstrument: string

  instrumentNo: string | null
  paymentLabel: string
  paymentState: 'paid' | 'partial' | 'unpaid'
  outstanding: number
  clearingAgent: string | null
  arrivedAtPort: string | null
  gateOut: string | null
  freeDays: number | null
  bankChargesPkr: number   // sum of swift/negotiation/commission across payments
  demurragePkr: number     // detention/demurrage billed at the port
  missing: string[] // named gaps, not a count
}

function makeRow(i: number): ConsignmentRow {
  const status = pick(CONSIGNMENT_STATUSES)
  const stageIndex = CONSIGNMENT_STATUSES.indexOf(status)
  const currency = pick(CURRENCIES)
  const instrument = pick(PAYMENT_INSTRUMENTS)
  const instrumentNo = rng() > 0.1
    ? `${instrument}-2026-${randInt(1000, 9999)}`
    : null

  const lineCount = randInt(1, 3)
  const items: ConsignmentItemRow[] = Array.from({ length: lineCount }, () => {
    const [name, code, uom] = pick(CATALOGUE)
    const req = pick(REQUISITION_LABELS)
    const qty = randInt(4, 400)
    const hasWtl = rng() > 0.3
    const net = hasWtl ? qty * (randInt(5, 60) / 10) : null // ~0.5–6 kg/unit
    return {
      itemName: name, itemCode: code, quantity: qty, uom,
      requisitionType: req,
      referenceNo:
        req === 'Store' ? `STR-2026-${randInt(800, 999)}`
        : req === 'Engineering' ? `ENG-2026-${randInt(400, 499)}` : '',
      hsCode: rng() > 0.25 ? `${randInt(7000, 8500)}.${randInt(10, 99)}.00` : null,
      netWeight: net,
      grossWeight: net !== null ? Math.round(net * (1.05 + rng() * 0.15)) : null,
      length: hasWtl ? randInt(20, 120) : null,
      width: hasWtl ? randInt(20, 100) : null,
      height: hasWtl ? randInt(15, 90) : null,
    }
  })
  const requisitionSummary = [...new Set(items.map((it) => it.requisitionType))].join(' + ')

  const requisitionDate = rng() > 0.15 ? addDays('2026-02-15', randInt(0, 45)) : null
  const requiredDate = requisitionDate ? addDays(requisitionDate, randInt(60, 150)) : null

  const hasSchedule = stageIndex >= 2
  const etd = hasSchedule ? addDays('2026-04-01', randInt(30, 110)) : null
  const eta = etd ? addDays(etd, randInt(18, 42)) : null

  const revisionCount = eta ? randInt(0, 2) : 0
  const etaHistory: string[] = []
  if (eta && revisionCount) {
    let cursor = eta
    for (let r = 0; r < revisionCount; r++) {
      cursor = addDays(cursor, -randInt(4, 9))
      etaHistory.unshift(cursor)
    }
  }

  const arrived = stageIndex >= 4 && eta ? addDays(eta, randInt(-2, 3)) : null
  const cleared = stageIndex >= 8 && arrived ? addDays(arrived, randInt(3, 14)) : null

  const foreignValue = randInt(3_000, 78_000)
  const exchangeRate =
    currency === 'JPY' ? 1.84 + rng() * 0.06 : currency === 'EUR' ? 318 + rng() * 10 : 279 + rng() * 6

  const roll = rng()
  const paymentState: ConsignmentRow['paymentState'] = roll > 0.62 ? 'paid' : roll > 0.3 ? 'partial' : 'unpaid'
  const outstanding = paymentState === 'paid' ? 0 : paymentState === 'partial' ? foreignValue / 2 : foreignValue
  const paymentLabel =
    instrument === 'LC'
      ? paymentState === 'paid' ? 'LC retired' : paymentState === 'partial' ? 'LC · partial' : 'LC pending'
      : instrument === 'Adv'
        ? paymentState === 'paid' ? 'Advance paid' : paymentState === 'partial' ? 'Advance · partial' : 'Advance due'
        : `${instrument} ${paymentState === 'paid' ? 'paid' : 'unpaid'}`

  const missing: string[] = []
  items.forEach((it, n) => {
    if (!it.hsCode) missing.push(`H.S. code on item ${n + 1}`)
    if (!it.referenceNo && it.requisitionType !== 'Others') missing.push(`Reference no. on item ${n + 1}`)
  })
  if (!etd) missing.push('ETD')
  if (!eta) missing.push('ETA')
  if (!requiredDate) missing.push('Required date')
  if (stageIndex >= 4 && !cleared) missing.push('Gate out date')

  const incoterm = rng() > 0.35 ? pick(['FOB', 'CIF', 'CFR', 'EXW', 'DAP']) : null

  return {
    systemId: `QC-2026-${String(160 - i).padStart(4, '0')}`,
    branch: pick(BRANCHES), supplier: pick(SUPPLIERS), origin: pick(ORIGINS), currency,
    incoterm,
    items, requisitionSummary, status, requisitionDate, requiredDate, etd, eta, etaHistory,
    foreignValue, exchangeRate: Number(exchangeRate.toFixed(2)), rateDate: etd ?? '2026-05-01',
    paymentInstrument: instrument, instrumentNo, paymentLabel, paymentState, outstanding,
    clearingAgent: stageIndex >= 4 ? pick(['Demo Partner 10', 'Demo Partner 11', 'Demo Partner 12']) : null,
    arrivedAtPort: arrived, gateOut: cleared,
    freeDays: stageIndex >= 4 ? randInt(0, 9) : null,
    bankChargesPkr: Math.round(foreignValue * exchangeRate * (0.002 + rng() * 0.004)),
    demurragePkr: stageIndex >= 4 && rng() > 0.6 ? randInt(20000, 180000) : 0,
    missing,
  }
}

const ALL: ConsignmentRow[] = Array.from({ length: 34 }, (_, i) => makeRow(i))

/* -- derived --------------------------------------------------------- */
export const pkrValue = (r: ConsignmentRow) => r.foreignValue * r.exchangeRate


export const consignmentGrossWeight = (r: Pick<ConsignmentRow, 'items'>): number | null => {
  const withWt = r.items.filter((it) => it.grossWeight != null)
  if (withWt.length === 0) return null
  return withWt.reduce((s, it) => s + (it.grossWeight ?? 0), 0)
}
export const consignmentNetWeight = (r: Pick<ConsignmentRow, 'items'>): number | null => {
  const withWt = r.items.filter((it) => it.netWeight != null)
  if (withWt.length === 0) return null
  return withWt.reduce((s, it) => s + (it.netWeight ?? 0), 0)
}

export const consignmentWeightPending = (r: Pick<ConsignmentRow, 'items'>): boolean =>
  r.items.some((it) => it.grossWeight == null)

export const slippageDays = (r: ConsignmentRow) =>
  r.etaHistory.length && r.eta
    ? Math.round((+new Date(r.eta) - +new Date(r.etaHistory[0])) / 86_400_000)
    : null


export const requiredDelayDays = (r: ConsignmentRow) =>
  r.requiredDate && r.eta
    ? Math.round((+new Date(r.eta) - +new Date(r.requiredDate)) / 86_400_000)
    : null

export const daysAtPort = (r: ConsignmentRow, today = '2026-07-24') =>
  r.arrivedAtPort ? Math.round((+new Date(r.gateOut ?? today) - +new Date(r.arrivedAtPort)) / 86_400_000) : null

export const freeDaysLeft = (r: ConsignmentRow) => {
  const at = daysAtPort(r)
  return at === null || r.freeDays === null ? null : r.freeDays - at
}

/* -- stage grouping: 11 statuses roll into 6 scannable stages --------
   Moved to lib/importsStages.ts (pure logic, no mock data) so the live list
   screen can use it without pulling this module in. Re-exported here for the
   screens still reading mock rows. */
export { STAGE_GROUPS, stageOf, type StageKey }

export function stageCounts(includeClosed: boolean): { key: StageKey; count: number }[] {
  const openTotal = ALL.filter((r) => includeClosed || r.status !== CLOSED_STATUS).length
  return [
    { key: 'all' as StageKey, count: openTotal },
    ...STAGE_GROUPS.map((g) => ({
      key: g.key as StageKey,
      count: ALL.filter((r) => (g.statuses as readonly string[]).includes(r.status)).length,
    })),
  ]
}

/* -- filtering ------------------------------------------------------- */
export interface ConsignmentFilters {
  search?: string
  branch?: string[]
  status?: string[]
  requisition?: string[]
  supplier?: string[]
  stage?: StageKey
  includeClosed?: boolean
  missingOnly?: boolean

  etdFrom?: string
  etdTo?: string
}

const inSet = (v: string, s?: string[]) => !s || s.length === 0 || s.includes(v)

export function getConsignments(f: ConsignmentFilters = {}): ConsignmentRow[] {
  const q = (f.search ?? '').trim().toLowerCase()
  const stageStatuses =
    f.stage && f.stage !== 'all'
      ? (STAGE_GROUPS.find((g) => g.key === f.stage)?.statuses as readonly string[] | undefined)
      : undefined

  return ALL.filter((r) => {
    if (!f.includeClosed && r.status === CLOSED_STATUS && f.stage !== 'Closed' && !f.status?.includes(CLOSED_STATUS)) return false
    if (stageStatuses && !stageStatuses.includes(r.status)) return false
    if (!inSet(r.branch, f.branch)) return false
    if (!inSet(r.status, f.status)) return false
    if (!inSet(r.supplier, f.supplier)) return false
    if (f.requisition?.length && !f.requisition.some((x) => r.requisitionSummary.includes(x))) return false
    if (f.missingOnly && r.missing.length === 0) return false
    if (f.etdFrom && (!r.etd || r.etd < f.etdFrom)) return false
    if (f.etdTo && (!r.etd || r.etd > f.etdTo)) return false
    if (q) {
      const hay = [r.systemId, r.supplier, r.origin, r.branch, r.instrumentNo ?? '', ...r.items.map((i) => `${i.itemName} ${i.referenceNo}`)]
        .join(' ').toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
}

export const getConsignment = (systemId: string) => ALL.find((r) => r.systemId === systemId)

export const branchList = [...BRANCHES]
export const statusList = [...CONSIGNMENT_STATUSES]
export const supplierList = [...SUPPLIERS]
export const requisitionList = [...REQUISITION_LABELS]
export const paymentInstrumentList = [...PAYMENT_INSTRUMENTS]

/* ------------------------------------------------------------------ */
/* Wizard draft bridge                                                 */
/* ------------------------------------------------------------------ */


const DRAFTS: Record<string, ConsignmentDraft> = {}

const REQ_LABEL_TO_TYPE: Record<string, RequisitionType> = {
  Store: 'store', Engineering: 'engineering', Others: 'others',
}
const REQ_TYPE_TO_LABEL: Record<string, string> = {
  store: 'Store', engineering: 'Engineering', others: 'Others',
}

function rowToDraft(row: ConsignmentRow): ConsignmentDraft {
  return {
    ...DRAFT_DEFAULT_VALUES,
    systemId: row.systemId,
    branch: row.branch,
    supplier: row.supplier,
    origin: row.origin,
    currency: row.currency,
    incoterm: (row.incoterm ?? '') as ConsignmentDraft['incoterm'],
    requisitionDate: row.requisitionDate ?? '',
    requiredDate: row.requiredDate ?? '',
    items: row.items.map((it, i) => ({
      ...emptyItem(`item-${row.systemId}-${i}`),
      itemName: it.itemName,
      itemCode: it.itemCode,
      quantity: it.quantity,
      uom: it.uom,
      requisitionType: REQ_LABEL_TO_TYPE[it.requisitionType],
      referenceNo: it.referenceNo,
      hsCode: it.hsCode ?? '',
      netWeight: it.netWeight ?? undefined,
      grossWeight: it.grossWeight ?? undefined,
      length: it.length ?? undefined,
      width: it.width ?? undefined,
      height: it.height ?? undefined,
    })),
    paymentInstrument: row.paymentInstrument as ConsignmentDraft['paymentInstrument'],
    instrumentNo: row.instrumentNo ?? '',
    exchangeRate: row.exchangeRate,
    rateDate: row.rateDate,
    etd: row.etd ?? '',
    eta: row.eta ?? '',
    status: row.status,
    clearingAgent: row.clearingAgent ?? '',
    freeDays: row.freeDays ?? undefined,
    gateOutDate: row.gateOut ?? '',
    recordState: SUBMITTED,
  }
}


export function getConsignmentDraft(systemId: string): ConsignmentDraft | undefined {
  if (DRAFTS[systemId]) return DRAFTS[systemId]
  const row = getConsignment(systemId)
  if (!row) return undefined
  const draft = rowToDraft(row)
  DRAFTS[systemId] = draft
  return draft
}

export interface ForwardRecord {
  systemId: string

  id: number
  supplier: string
  origin: string
  itemSummary: string
  sentToLogisticsAt: string | null
  sentToTruckingAt: string | null
}

const FORWARDS: Record<string, ForwardRecord> = {}

function ensureForward(row: { id: number; systemId: string; supplier?: string; origin?: string; items?: { itemName: string }[] }): ForwardRecord {
  let rec = FORWARDS[row.systemId]
  if (!rec) {
    const first = row.items?.[0]?.itemName
    const more = (row.items?.length ?? 0) - 1
    rec = {
      systemId: row.systemId,
      id: row.id,
      supplier: row.supplier ?? '',
      origin: row.origin ?? '',
      itemSummary: first ? `${first}${more > 0 ? ` +${more} more` : ''}` : '',
      sentToLogisticsAt: null,
      sentToTruckingAt: null,
    }
    FORWARDS[row.systemId] = rec
  }
  return rec
}


export function sendToLogistics(row: { id: number; systemId: string; supplier?: string; origin?: string; items?: { itemName: string }[] }): void {
  ensureForward(row).sentToLogisticsAt = new Date().toISOString()
}
export function sendToTrucking(row: { id: number; systemId: string; supplier?: string; origin?: string; items?: { itemName: string }[] }): void {
  ensureForward(row).sentToTruckingAt = new Date().toISOString()
}
export function unsendFromLogistics(systemId: string): void {
  if (FORWARDS[systemId]) FORWARDS[systemId].sentToLogisticsAt = null
}
export function unsendFromTrucking(systemId: string): void {
  if (FORWARDS[systemId]) FORWARDS[systemId].sentToTruckingAt = null
}


export function forwardStateOf(systemId: string): { logistics: boolean; trucking: boolean } {
  const rec = FORWARDS[systemId]
  return { logistics: !!rec?.sentToLogisticsAt, trucking: !!rec?.sentToTruckingAt }
}


export function getForwardedConsignments(): ForwardRecord[] {
  return Object.values(FORWARDS).filter((r) => r.sentToLogisticsAt || r.sentToTruckingAt)
}

export function updateConsignment(systemId: string, data: ConsignmentDraft): void {
  DRAFTS[systemId] = data

  const row = ALL.find((r) => r.systemId === systemId)
  if (!row) return
  row.branch = data.branch || row.branch
  row.supplier = data.supplier || row.supplier
  row.origin = data.origin || row.origin
  row.currency = data.currency || row.currency
  row.incoterm = data.incoterm || row.incoterm
  row.requisitionDate = data.requisitionDate || row.requisitionDate
  row.requiredDate = data.requiredDate || row.requiredDate
  row.status = (data.status || row.status) as ConsignmentStatus
  row.etd = data.etd || row.etd
  row.eta = data.eta || row.eta
  row.exchangeRate = data.exchangeRate ?? row.exchangeRate
  row.rateDate = data.rateDate || row.rateDate
  row.clearingAgent = data.clearingAgent || row.clearingAgent
  row.instrumentNo = data.instrumentNo || row.instrumentNo
  row.freeDays = data.freeDays ?? row.freeDays
  row.gateOut = data.gateOutDate || row.gateOut

  if (data.items?.length) {
    row.items = data.items.map((it) => ({
      itemName: it.itemName ?? '',
      itemCode: it.itemCode ?? '',
      quantity: it.quantity ?? 0,
      uom: it.uom ?? '',
      requisitionType: REQ_TYPE_TO_LABEL[it.requisitionType ?? ''] ?? it.requisitionType ?? '',
      referenceNo: it.referenceNo ?? '',
      hsCode: it.hsCode || null,
      netWeight: it.netWeight ?? null,
      grossWeight: it.grossWeight ?? null,
      length: it.length ?? null,
      width: it.width ?? null,
      height: it.height ?? null,
    }))
    row.requisitionSummary = [...new Set(row.items.map((it) => it.requisitionType))].join(' + ')
  }
}
