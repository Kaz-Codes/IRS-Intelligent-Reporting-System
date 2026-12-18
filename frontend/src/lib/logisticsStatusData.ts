import {
  ORDER_TYPES,
  DEPARTMENTS,
  SHIPMENT_MODES,
  INCOTERMS,
  PACKING_STATUSES,
  DRAFT_DEFAULT_VALUES,
  emptyJob,
  emptyJobItem,
  statusesFor,
  nextBatchNo,
  batchDisplayLabel,
  outstandingByItem,
  type LogisticsDraft,
  type LogisticsJob,
  type LogisticsJobItem,
  type LogisticsContainer,
  type LogisticsPackage,
  type RemarkEntry,
  type OrderType,
  type Department,
  type CrossBatchItem,
} from '@/features/logisticsStatus/schema'
import { DOCUMENTATION_DEFAULTS } from '@/features/logisticsStatus/schema'
import { IRS_FACTORIES } from '@/features/truckingStatus/schema'
import * as importsData from '@/lib/importsStatusData'
import { CONSIGNMENT_STATUSES } from '@/features/importsStatus/schema'

function mulberry32(seed: number) {
  return () => {
    seed |= 0
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}
const rng = mulberry32(77)
const randInt = (lo: number, hi: number) => lo + Math.floor(rng() * (hi - lo + 1))
const pick = <T>(arr: readonly T[]): T => arr[Math.floor(rng() * arr.length)]
const iso = (d: Date) => d.toISOString().slice(0, 10)
const addDays = (from: string, n: number) => iso(new Date(+new Date(from) + n * 86_400_000))

export const CUSTOMERS = ['Demo Customer 1', 'Demo Customer 2', 'Demo Customer 3', 'Demo Customer 4', 'Demo Customer 5', 'Demo Customer 6', 'Demo Customer 7', 'Demo Customer 8', 'Demo Customer 9'] as const
const CATALOGUE = [
  'Cotton yarn — 30s combed', 'Surgical instruments — assorted', 'Auto parts — brake assemblies',
  'Sports goods — footballs', 'Leather goods — finished hides', 'Cutlery — stainless steel sets',
  'Rice — Basmati 1121', 'Textile machinery spares', 'Cement bags — 50kg', 'Refined sugar — 50kg bags',
] as const
const COUNTRIES = ['United Arab Emirates', 'Germany', 'United Kingdom', 'Türkiye', 'Japan', 'United States'] as const
const CITIES: Record<string, string> = {
  Punjab: 'Lahore', Sindh: 'Karachi', 'Khyber Pakhtunkhwa': 'Peshawar',
}
const PROVINCES = ['Punjab', 'Sindh', 'Khyber Pakhtunkhwa'] as const
const SHIPPING_LINES = ['Demo Shipping Line 1', 'Demo Shipping Line 2', 'Demo Shipping Line 3', 'Demo Shipping Line 4'] as const
const CONTAINER_TYPES = ["20' Dry", "40' Dry", "40' High Cube"] as const
const CLEARING_AGENTS = ['Demo Clearing Agent 1', 'Demo Clearing Agent 2', 'Demo Clearing Agent 3'] as const
const DESTINATIONS = ['Jebel Ali, UAE', 'Hamburg, Germany', 'Felixstowe, UK', 'Mersin, Türkiye', 'Yokohama, Japan'] as const
const STAFF = ['Demo Staff 1', 'Demo Staff 2', 'Demo Staff 3', 'Demo Staff 4'] as const
const REMARK_TEXTS = [
  'Customer confirmed final artwork.',
  'Awaiting fabric dyeing lot approval.',
  'Packing schedule moved up a week.',
  'Container booking confirmed with shipping line.',
  'Buyer requested revised carton markings.',
] as const

export interface LogisticsOrder extends LogisticsDraft {
  systemId: string
}


function makeJobs(orderKey: string): LogisticsJob[] {
  const jobCount = randInt(1, 3)
  return Array.from({ length: jobCount }, (_, n) => {
    const jobKey = `${orderKey}-${n}`
    const itemCount = randInt(1, 2)
    const items: LogisticsJobItem[] = Array.from({ length: itemCount }, (_, m) => {
      const quantity = randInt(50, 5000)
      const unitWeight = randInt(2, 40)
      return {
        id: `jobitem-${jobKey}-${m}`,
        itemName: pick(CATALOGUE),
        quantity,
        netWeight: quantity * unitWeight,
      }
    })
    return {
      id: `job-${jobKey}`,
      jobNo: rng() > 0.2 ? `JOB-${randInt(1000, 9999)}` : '',
      componentDetail: pick(CATALOGUE),
      items,
    }
  })
}


function makePackages(orderKey: string, items: LogisticsJobItem[], stageIndex: number): LogisticsPackage[] {
  if (stageIndex < 1 && rng() > 0.3) return [] // early-stage orders often have none yet
  const count = randInt(1, 3)
  const packages: LogisticsPackage[] = Array.from({ length: count }, (_, p) => ({
    id: `package-${orderKey}-${p}`,
    boxWeight: randInt(50, 500),
    allocations: [],
  }))

  items.forEach((item) => {
    if (item.quantity === undefined || item.quantity <= 0) return
    const fullyAllocate = rng() > 0.5
    let remaining = item.quantity
    const nTargets = randInt(1, Math.min(2, packages.length))
    const targets = [...packages].sort(() => rng() - 0.5).slice(0, nTargets)
    targets.forEach((pkg, idx) => {
      if (remaining <= 0) return
      const isLast = idx === targets.length - 1
      const portion = Math.min(
        remaining,
        isLast && fullyAllocate ? remaining : Math.max(1, Math.floor(remaining * (0.3 + rng() * 0.3))),
      )
      pkg.allocations.push({ id: `alloc-${pkg.id}-${item.id}`, itemId: item.id, quantity: portion })
      remaining -= portion
    })
  })

  return packages
}

function makeRemarksLog(orderKey: string): RemarkEntry[] {
  if (rng() > 0.5) return []
  const count = randInt(1, 2)
  return Array.from({ length: count }, (_, r) => ({
    id: `remark-seed-${orderKey}-${r}`,
    text: pick(REMARK_TEXTS),
    authoredBy: pick(STAFF),
    authoredAt: `${addDays('2026-04-01', randInt(0, 90))}T10:30:00.000Z`,
    system: false,
  }))
}


const MO_GROUPS = [
  { moNo: 'MO-2026-1001', batches: 3 },
  { moNo: 'MO-2026-1002', batches: 2 },
  { moNo: 'MO-2026-1003', batches: 2 },
  { moNo: 'MO-2026-1004', batches: 3 },
] as const

interface OrderPlan {
  moNo?: string
  batchNo: number
}

function buildOrderPlans(total: number): OrderPlan[] {
  const plans: OrderPlan[] = []
  for (const g of MO_GROUPS) {
    for (let b = 1; b <= g.batches; b++) plans.push({ moNo: g.moNo, batchNo: b })
  }
  while (plans.length < total) {
    plans.push({ moNo: rng() > 0.5 ? `MO-2026-${randInt(2000, 2999)}` : undefined, batchNo: 1 })
  }
  return plans
}

function makeOrder(i: number, plan: OrderPlan): LogisticsOrder {
  const orderKey = String(240 - i)
  const systemId = moBasedSystemId(plan.moNo, plan.batchNo) ?? `LOG-2026-${orderKey.padStart(4, '0')}`
  const orderType: OrderType = pick(ORDER_TYPES)
  const department: Department = pick(DEPARTMENTS)
  const shipmentMode = pick([...SHIPMENT_MODES])
  const isExport = orderType === 'Export'
  const statuses = statusesFor(orderType)
  const status = pick(statuses)
  const stageIndex = statuses.indexOf(status)

  const jobs = makeJobs(orderKey)
  const packages = makePackages(orderKey, jobs.flatMap((j) => j.items), stageIndex)

  const hasProgressed = stageIndex >= 2
  const gateOutDate = hasProgressed ? addDays('2026-04-01', randInt(20, 100)) : ''

  const province = pick(PROVINCES)
  const hasContainers = isExport && stageIndex >= 3
  const containers: LogisticsContainer[] = hasContainers
    ? Array.from({ length: randInt(1, 4) }, (_, n) => ({
        id: `container-${orderKey}-${n}`,
        containerType: pick(CONTAINER_TYPES),
        containerNo: rng() > 0.3 ? `MSKU${randInt(1000000, 9999999)}` : '',
        packageIds: [],
      }))
    : []

  return {
    systemId,
    orderType,
    department,
    shipmentMode,
    jobKind: 'standard',
    originCountry: isExport ? pick(COUNTRIES) : '',
    originCity: isExport ? '' : CITIES[province],
    originProvince: isExport ? '' : province,
    customerName: pick(CUSTOMERS),
    moNo: plan.moNo ?? '',
    batchNo: plan.batchNo,
    batchLabel: rng() > 0.7 ? `${department} run ${plan.batchNo}` : '',
    incoterm: rng() > 0.4 ? pick(INCOTERMS) : undefined,
    importedFromExcel: false,
    actualRfdDate: rng() > 0.5 ? addDays('2026-04-10', randInt(0, 95)) : '',
    firstRfdDate: '',
    jobs,

    colourCode: rng() > 0.4 ? pick(['Red', 'Blue', 'Grey', 'Natural']) : '',
    packingWorks: packages.length ? [pick(IRS_FACTORIES)] : [],
    targetPackingDate: packages.length ? addDays('2026-04-01', randInt(0, 60)) : '',
    packingDate: stageIndex >= 1 && rng() > 0.3 ? addDays('2026-04-05', randInt(0, 65)) : '',
    targetPackingMaterialMfgDate: '',
    actualPackingMaterialMfgDate: '',
    quotedPackingCost: packages.length ? randInt(2_000, 15_000) : undefined,
    packingStatus: packages.length ? pick(PACKING_STATUSES) : '',
    packages,

    containers,
    pol: isExport && stageIndex >= 3 ? 'Port Qasim, Karachi' : '',
    pod: isExport && stageIndex >= 3 ? pick(DESTINATIONS) : '',
    shippingLine: isExport && stageIndex >= 3 ? pick(SHIPPING_LINES) : '',
    clearingAgent: isExport && stageIndex >= 3 ? pick(CLEARING_AGENTS) : '',
    bookingNo: isExport && stageIndex >= 3 ? `BK-${randInt(10000, 99999)}` : '',
    portInDate: isExport && stageIndex >= 4 ? addDays(gateOutDate || '2026-05-01', randInt(1, 5)) : '',
    etdSailingDate: isExport && stageIndex >= 4 ? addDays(gateOutDate || '2026-05-01', randInt(3, 8)) : '',
    croArrivalDate: isExport && stageIndex >= 5 ? addDays(gateOutDate || '2026-05-01', randInt(20, 35)) : '',
    actualArrivalDate: isExport && stageIndex >= statuses.length - 1 ? addDays(gateOutDate || '2026-05-01', randInt(22, 40)) : '',

    packingCost: randInt(2_000, 15_000),
    transportationCharges: !isExport ? randInt(5_000, 25_000) : 0,
    containerDetention: hasContainers && rng() > 0.5 ? randInt(3_000, 20_000) : 0,
    insurance: isExport ? randInt(3_000, 12_000) : 0,
    truckingLhrToKhi: isExport ? randInt(8_000, 20_000) : 0,
    fumigationCost: isExport && rng() > 0.5 ? randInt(2_000, 6_000) : 0,
    lashing: isExport ? randInt(1_000, 4_000) : 0,
    hubCharges: isExport ? randInt(3_000, 9_000) : 0,
    hubContainerMovement: isExport ? randInt(2_000, 7_000) : 0,
    customClearanceCharges: isExport ? randInt(5_000, 18_000) : 0,
    portCharges: isExport ? randInt(4_000, 14_000) : 0,
    dhlCharges: rng() > 0.6 ? randInt(500, 3_000) : 0,
    seaAirFreight: isExport ? randInt(40_000, 220_000) : 0,

    status,
    remarksLog: makeRemarksLog(orderKey),
    systemRemarks: '',
    gateOutDate,
    sentToTrucking: hasProgressed && rng() > 0.4,
    ...DOCUMENTATION_DEFAULTS,
  }
}

const ORDER_PLANS = buildOrderPlans(24)


const REWORK_SEED_ORDERS: LogisticsOrder[] = [
  {
    ...DRAFT_DEFAULT_VALUES,
    systemId: 'SVC-2026-0001',
    jobKind: 'rework',
    orderType: 'Local',
    department: 'General',
    shipmentMode: 'Regular',
    originCity: 'Lahore',
    originProvince: 'Punjab',
    customerName: 'Demo Partner 8',
    jobs: [
      {
        ...emptyJob('job-svc1-0'),
        componentDetail: 'Used kraft paper rolls — re-slitting',
        items: [{ ...emptyJobItem('jobitem-svc1-0'), itemName: 'Used kraft paper rolls — re-slitting', quantity: 24, netWeight: 24 * 8 }],
      },
      {
        ...emptyJob('job-svc1-1'),
        componentDetail: 'Core tubes — re-use inspection',
        items: [{ ...emptyJobItem('jobitem-svc1-1'), itemName: 'Core tubes — re-use inspection', quantity: 40, netWeight: 40 * 1.2 }],
      },
    ],
    status: 'Under Production',
    remarksLog: [{
      id: 'remark-svc1-0', text: 'Customer-owned stock', authoredBy: 'Demo Partner 7',
      authoredAt: '2026-05-02T09:00:00.000Z', system: false,
    }],
  },
  {
    ...DRAFT_DEFAULT_VALUES,
    systemId: 'SVC-2026-0002',
    jobKind: 'rework',
    orderType: 'Local',
    department: 'General',
    shipmentMode: 'Regular',
    originCity: 'Kasur',
    originProvince: 'Punjab',
    customerName: 'Demo Partner 9',
    jobs: [
      {
        ...emptyJob('job-svc2-0'),
        componentDetail: 'Old film rolls — re-winding + inspection',
        items: [{ ...emptyJobItem('jobitem-svc2-0'), itemName: 'Old film rolls — re-winding + inspection', quantity: 12, netWeight: 12 * 5 }],
      },
    ],
    status: '',
  },
]

const ALL: LogisticsOrder[] = [...ORDER_PLANS.map((plan, i) => makeOrder(i, plan)), ...REWORK_SEED_ORDERS]

/* -- filtering ------------------------------------------------------- */
export interface LogisticsFilters {
  search?: string
  orderType?: OrderType[]
  status?: string[]
  customer?: string[]

  gateOutFrom?: string
  gateOutTo?: string
}

const inSet = <T extends string>(v: T, s?: T[]) => !s || s.length === 0 || s.includes(v)

export function getLogisticsOrders(f: LogisticsFilters = {}): LogisticsOrder[] {
  const q = (f.search ?? '').trim().toLowerCase()
  return ALL.filter((o) => {
    if (!inSet(o.orderType, f.orderType)) return false
    if (!inSet(o.status, f.status as string[] | undefined)) return false
    if (f.customer?.length && !f.customer.includes(o.customerName)) return false
    if (f.gateOutFrom && (!o.gateOutDate || o.gateOutDate < f.gateOutFrom)) return false
    if (f.gateOutTo && (!o.gateOutDate || o.gateOutDate > f.gateOutTo)) return false
    if (q) {
      const hay = [
        o.systemId, o.customerName, o.moNo ?? '', batchDisplayLabel(o.batchNo, o.batchLabel),
        ...o.jobs.flatMap((j) => j.items.map((it) => `${it.itemName} ${j.jobNo}`)),
      ].join(' ').toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
}

export const getLogisticsOrder = (systemId: string): LogisticsOrder | undefined =>
  ALL.find((o) => o.systemId === systemId)


export function getCrossBatchItems(moNo: string, currentSystemId: string): CrossBatchItem[] {
  if (!moNo) return []
  return ALL
    .filter((o) => o.moNo === moNo && o.systemId !== currentSystemId)
    .flatMap((o) => o.jobs.flatMap((j) => j.items.map((item): CrossBatchItem => ({
      sourceOrderId: o.systemId,
      sourceBatchLabel: batchDisplayLabel(o.batchNo, o.batchLabel),
      sourceJobId: j.id,
      sourceJobNo: j.jobNo,
      item,
    }))))
}


export function nextBatchNoForMo(moNo: string): number {
  return nextBatchNo(moNo, ALL.map((o) => ({ moNo: o.moNo, batchNo: o.batchNo })))
}


function moBasedSystemId(moNo: string | undefined, batchNo: number): string | null {
  const trimmed = moNo?.trim()
  if (!trimmed) return null
  return batchNo > 1 ? `${trimmed}-B${batchNo}` : trimmed
}


function nextSequentialSystemId(): string {
  const prefix = `LOG-${new Date().getFullYear()}-`
  const seqs = ALL
    .map((o) => o.systemId)
    .filter((sid) => sid.startsWith(prefix))
    .map((sid) => Number(sid.slice(prefix.length)))
    .filter((n) => Number.isFinite(n))
  const next = seqs.length ? Math.max(...seqs) + 1 : 1
  return `${prefix}${String(next).padStart(4, '0')}`
}


export function generateLogisticsSystemId(moNo: string | undefined, batchNo: number): string {
  return moBasedSystemId(moNo, batchNo) ?? nextSequentialSystemId()
}


export function getSiblingPackages(moNo: string | undefined, excludeSystemId: string): LogisticsPackage[] {
  if (!moNo) return []
  return ALL
    .filter((o) => o.moNo === moNo && o.systemId !== excludeSystemId)
    .flatMap((o) => o.packages)
}


export function outstandingByItemAcrossMo(
  items: LogisticsJobItem[],
  ownPackages: LogisticsPackage[],
  moNo: string | undefined,
  excludeSystemId: string,
): Record<string, number> {
  const allPackages = [...ownPackages, ...getSiblingPackages(moNo, excludeSystemId)]
  return outstandingByItem(items, allPackages)
}


export function getMoGroupSummary(moNo: string, excludeSystemId: string): { batchCount: number; itemCount: number } | null {
  if (!moNo.trim()) return null
  const siblings = ALL.filter((o) => o.moNo === moNo && o.systemId !== excludeSystemId)
  if (siblings.length === 0) return null
  return {
    batchCount: siblings.length,
    itemCount: siblings.reduce((s, o) => s + o.jobs.reduce((s2, j) => s2 + j.items.length, 0), 0),
  }
}


export function updateLogisticsOrder(systemId: string, data: LogisticsDraft, _changedBy: string): void {
  const idx = ALL.findIndex((o) => o.systemId === systemId)
  if (idx === -1) return
  ALL[idx] = { ...data, systemId }
}


export function createLogisticsOrder(systemId: string, data: LogisticsDraft): void {
  ALL.push({ ...data, systemId })
  delete DRAFTS[systemId]
}


const DRAFTS: Record<string, LogisticsDraft> = {}

export function saveLogisticsDraft(systemId: string, data: LogisticsDraft): void {
  DRAFTS[systemId] = data
}

export function getLogisticsDraft(systemId: string): LogisticsDraft | undefined {
  return DRAFTS[systemId]
}


export function isKnownLogisticsOrder(systemId: string): boolean {
  return ALL.some((o) => o.systemId === systemId)
}


export interface LogisticsFobRequest {
  systemId: string           // TR-style synthetic id, e.g. LOG-REQ-QC-2026-0148
  sourceRef: string          // the real consignment systemId in Imports
  customerName: string       // the branch taking delivery
  itemSummary: string
  origin: string             // origin port / country
  status: string             // the consignment's current status
  needsClearingAgent: boolean
  open: true
}


export function deriveImportFobRequests(): LogisticsFobRequest[] {
  try {
    const rows = importsData.getConsignments() ?? []
    const productionIdx = CONSIGNMENT_STATUSES.indexOf('Under Production')
    return rows
      .filter((r) => r.incoterm === 'FOB' && CONSIGNMENT_STATUSES.indexOf(r.status) > productionIdx)
      .map((r): LogisticsFobRequest => {
        const first = r.items[0]
        const more = r.items.length - 1
        return {
          systemId: `LOG-REQ-${r.systemId}`,
          sourceRef: r.systemId,
          customerName: r.branch,
          itemSummary: first ? `${first.itemName}${more > 0 ? ` +${more} more` : ''}` : 'No items',
          origin: r.origin,
          status: r.status,
          needsClearingAgent: !r.clearingAgent,
          open: true,
        }
      })
  } catch {
    return []
  }
}


export type ServiceJobType = 'import-fob' | 'customer-rework'

export interface ServiceJob {
  systemId: string
  jobType: ServiceJobType
  customerName: string
  itemDetails: string       // summary string — see getReworkOrders() for the
  quantity?: number         // real per-item shape rework rows render from
  origin: string
  status: string
  clearingAgent?: string

  sourceRef?: string
}


export function getReworkOrders(): LogisticsOrder[] {
  return ALL.filter((o) => o.jobKind === 'rework')
}


export function getServiceJobs(jobType?: ServiceJobType): ServiceJob[] {
  const fob: ServiceJob[] = deriveImportFobRequests().map((r) => ({
    systemId: r.systemId,
    jobType: 'import-fob' as const,
    customerName: r.customerName,
    itemDetails: r.itemSummary,
    origin: r.origin,
    status: r.status,
    clearingAgent: r.needsClearingAgent ? undefined : 'Assigned',
    sourceRef: r.sourceRef,
  }))
  const rework: ServiceJob[] = getReworkOrders().map((o) => {
    const allItems = o.jobs.flatMap((j) => j.items)
    const first = allItems[0]
    const more = allItems.length - 1
    return {
      systemId: o.systemId,
      jobType: 'customer-rework' as const,
      customerName: o.customerName,
      itemDetails: first ? `${first.itemName}${more > 0 ? ` +${more} more` : ''}` : 'No items',
      origin: o.orderType === 'Export' ? (o.originCountry ?? '') : (o.originCity ?? ''),
      status: o.status || 'Draft',
      clearingAgent: o.clearingAgent || undefined,
      sourceRef: o.systemId,
    }
  })
  const all = [...fob, ...rework]
  return jobType ? all.filter((j) => j.jobType === jobType) : all
}

export const customerList = [...CUSTOMERS]
export const orderTypeList = [...ORDER_TYPES]
export const departmentList = [...DEPARTMENTS]

export const statusList = [...new Set([...statusesFor('Export'), ...statusesFor('Local')])]
