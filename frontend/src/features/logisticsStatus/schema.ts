import { z } from 'zod'
import type { KeyboardEvent } from 'react'
import type { SubmitRequirement } from '@/lib/submitRequirements'

export const ORDER_TYPES = ['Export', 'Local'] as const
export type OrderType = (typeof ORDER_TYPES)[number]

export const DEPARTMENTS = ['Cement', 'Sugar', 'General'] as const
export type Department = (typeof DEPARTMENTS)[number]

export const SHIPMENT_MODES = ['EFS', 'Regular', 'Pending'] as const
export type ShipmentMode = (typeof SHIPMENT_MODES)[number]

export const JOB_KINDS = ['standard', 'rework'] as const
export type JobKind = (typeof JOB_KINDS)[number]

export const INCOTERMS = ['FOB', 'CIF', 'CFR', 'EXW', 'DAP'] as const
export type Incoterm = (typeof INCOTERMS)[number]


const optionalNumber = z.preprocess(
  (v) => (v === '' || v === null || Number.isNaN(v) ? undefined : v),
  z.coerce.number().nonnegative().optional(),
)


export function blockNegativeKeyDown(e: KeyboardEvent<HTMLInputElement>): void {
  if (e.key === '-' || e.key === 'e' || e.key === 'E') e.preventDefault()
}

export const logisticsJobItemSchema = z.object({
  id: z.string(),
  itemName: z.string().default(''),
  quantity: optionalNumber,
  netWeight: optionalNumber,
})
export type LogisticsJobItem = z.infer<typeof logisticsJobItemSchema>

export const emptyJobItem = (id: string): LogisticsJobItem => ({
  id, itemName: '', quantity: undefined, netWeight: undefined,
})


export const logisticsJobSchema = z.object({
  id: z.string(),
  jobNo: z.string().default(''),
  componentDetail: z.string().default(''),
  items: z.array(logisticsJobItemSchema).default([]),
})
export type LogisticsJob = z.infer<typeof logisticsJobSchema>

export const emptyJob = (id: string): LogisticsJob => ({
  id, jobNo: '', componentDetail: '', items: [],
})


export const PACKING_STATUSES = [
  'Packing under manufacturing',
  'Under Packing',
  'Under Paint',
  'Under Final Packing',
  'Packed',
] as const
export type PackingStatus = (typeof PACKING_STATUSES)[number]


export const packageAllocationSchema = z.object({
  id: z.string(),
  itemId: z.string(),
  quantity: optionalNumber,
})
export type PackageAllocation = z.infer<typeof packageAllocationSchema>


export const logisticsPackageSchema = z.object({
  id: z.string(),
  boxWeight: optionalNumber,

  boxLength: optionalNumber,
  boxWidth: optionalNumber,
  boxHeight: optionalNumber,
  allocations: z.array(packageAllocationSchema).default([]),
})
export type LogisticsPackage = z.infer<typeof logisticsPackageSchema>

export const emptyPackage = (id: string): LogisticsPackage => ({
  id, boxWeight: undefined, boxLength: undefined, boxWidth: undefined, boxHeight: undefined,
  allocations: [],
})


export const packingSchema = z.object({
  colourCode: z.string().optional(),
  packingWorks: z.array(z.string()).default([]),
  targetPackingDate: z.string().optional(),
  packingDate: z.string().optional(),
  targetPackingMaterialMfgDate: z.string().optional(),
  actualPackingMaterialMfgDate: z.string().optional(),
  quotedPackingCost: optionalNumber,
  packingStatus: z.enum(PACKING_STATUSES).optional().or(z.literal('')),
  packages: z.array(logisticsPackageSchema).default([]),
})


export const logisticsContainerSchema = z.object({
  id: z.string(),
  containerNo: z.string().optional(),
  containerType: z.string().default(''),

  packageIds: z.array(z.string()).default([]),
})
export type LogisticsContainer = z.infer<typeof logisticsContainerSchema>

export const emptyContainer = (id: string): LogisticsContainer => ({ id, containerNo: '', containerType: '', packageIds: [] })

export const shippingSchema = z.object({
  containers: z.array(logisticsContainerSchema).default([]),
  pol: z.string().optional(),
  pod: z.string().optional(),
  shippingLine: z.string().optional(),
  clearingAgent: z.string().optional(),
  bookingNo: z.string().optional(),
  portInDate: z.string().optional(),
  etdSailingDate: z.string().optional(),
  croArrivalDate: z.string().optional(),
  actualArrivalDate: z.string().optional(),

  hubArrivalDate: z.string().optional(),
  hubStayedDays: z.number().optional(),
  ccDocsDate: z.string().optional(),
  shippingAgent: z.string().optional(),
  cutOffDate: z.string().optional(),
  stuffingLocation: z.string().optional(),
  pickupFrom: z.string().optional(),
  vesselVoyage: z.string().optional(),
})


export const expendituresSchema = z.object({
  packingCost: z.number().min(0).optional(),
  transportationCharges: z.number().min(0).optional(),

  containerDetention: z.number().min(0).optional(),
  insurance: z.number().min(0).optional(),
  truckingLhrToKhi: z.number().min(0).optional(),
  fumigationCost: z.number().min(0).optional(),
  lashing: z.number().min(0).optional(),
  hubCharges: z.number().min(0).optional(),

  fobCharges: optionalNumber,
  loloYardCharges: optionalNumber,
  dumpAtYard: optionalNumber,
  dumpingFreight: optionalNumber,
  weighmentCharges: optionalNumber,
  loadingUnloadingCharges: optionalNumber,
  portReturnCharges: optionalNumber,
  portStorageCharges: optionalNumber,
  hubContainerMovement: z.number().min(0).optional(),
  customClearanceCharges: z.number().min(0).optional(),
  portCharges: z.number().min(0).optional(),
  dhlCharges: z.number().min(0).optional(),
  seaAirFreight: z.number().min(0).optional(),

  quotedSeaFreight: z.number().min(0).optional(),
})


export const remarkEntrySchema = z.object({
  id: z.string(),
  text: z.string(),
  authoredBy: z.string(),
  authoredAt: z.string(),
  system: z.boolean().default(false),
})
export type RemarkEntry = z.infer<typeof remarkEntrySchema>

export const statusSchema = z.object({
  status: z.string().min(1, 'Status is required'),
  remarksLog: z.array(remarkEntrySchema).default([]),

  systemRemarks: z.string().default(''),
  gateOutDate: z.string().optional(),
  sentToTrucking: z.boolean().default(false),
})

export const DOCUMENTATION_STATUSES = ['Done', 'In Progress', 'Pending'] as const
export type DocumentationStatus = (typeof DOCUMENTATION_STATUSES)[number]


export const DOCUMENT_ITEMS = [
  { key: 'docDraftsCustomer', api: 'doc_drafts_customer', label: 'Drafts Doc. (Customer)', stage: 'pre' },
  { key: 'docGen3', api: 'doc_gen3', label: 'Gen 3 (customs)', stage: 'pre' },
  { key: 'docGen4', api: 'doc_gen4', label: 'Gen 4', stage: 'post' },
  { key: 'docGen5', api: 'doc_gen5', label: 'Gen 5', stage: 'post' },
  { key: 'docFumigationCertificate', api: 'doc_fumigation_certificate', label: 'Fumigation certificate', stage: 'post' },
  { key: 'docCertificateOfOrigin', api: 'doc_certificate_of_origin', label: 'Certificate of origin', stage: 'post' },
  { key: 'docDhlCourier', api: 'doc_dhl_courier', label: 'DHL courier status', stage: 'post' },
  { key: 'docInsurance', api: 'doc_insurance', label: 'Insurance', stage: 'post' },
  { key: 'docHandedOverToReviewer', api: 'doc_handed_over_to_reviewer', label: 'Handed over to Reviewer', stage: 'post' },
] as const
export type DocumentKey = (typeof DOCUMENT_ITEMS)[number]['key']
export type DocumentApiKey = (typeof DOCUMENT_ITEMS)[number]['api']
export type DocumentStatuses = Record<DocumentKey, DocumentationStatus>

export const DOCUMENT_STAGES = [
  { stage: 'pre', label: 'Pre sailing' },
  { stage: 'post', label: 'Post sailing' },
] as const


export function documentationStatusOf(v: unknown): DocumentationStatus {
  return (DOCUMENTATION_STATUSES as readonly string[]).includes(v as string)
    ? (v as DocumentationStatus) : 'Pending'
}

const docStatus = z.enum(DOCUMENTATION_STATUSES).default('Pending')

export const documentationSchema = z.object({
  bankName: z.string().optional(),
  paymentTerm: z.string().optional(),
  docDraftsCustomer: docStatus,
  docGen3: docStatus,
  docGen4: docStatus,
  docGen5: docStatus,
  docFumigationCertificate: docStatus,
  docCertificateOfOrigin: docStatus,
  docDhlCourier: docStatus,
  docInsurance: docStatus,
  docHandedOverToReviewer: docStatus,
})

export const DOCUMENTATION_DEFAULTS = Object.fromEntries(
  DOCUMENT_ITEMS.map((d) => [d.key, 'Pending']),
) as DocumentStatuses

export interface TruckingReadthrough {
  truckingJobId: string
  transporterName?: string
  vehicleCount: number
  trackingRollupLabel: string
  taken: boolean
}


export const consignmentDraftSchema = z
  .object({
    orderType: z.enum(ORDER_TYPES),
    department: z.enum(DEPARTMENTS),
    shipmentMode: z.enum(SHIPMENT_MODES).default('Regular'),
    jobKind: z.enum(JOB_KINDS).default('standard'),
    originCountry: z.string().optional(),
    originCity: z.string().optional(),
    originProvince: z.string().optional(),
    customerName: z.string().min(1, 'Customer name is required'),
    moNo: z.string().optional(),
    batchNo: z.number().int().min(1).default(1),
    batchLabel: z.string().optional(),
    incoterm: z.enum(INCOTERMS).optional().or(z.literal('')),
    customerNote: z.string().optional(),

    actualRfdDate: z.string().optional(),

    firstRfdDate: z.string().optional(),
    jobs: z.array(logisticsJobSchema).default([]),

    importedFromExcel: z.boolean().optional().default(false),
  })
  .merge(packingSchema)
  .merge(shippingSchema)
  .merge(expendituresSchema)
  .merge(statusSchema)
  .merge(documentationSchema)

export type LogisticsDraft = z.infer<typeof consignmentDraftSchema>

export const DRAFT_DEFAULT_VALUES: LogisticsDraft = {
  orderType: 'Export',
  department: 'General',
  shipmentMode: 'Regular',
  jobKind: 'standard',
  originCountry: '',
  originCity: '',
  originProvince: '',
  customerName: '',
  moNo: '',
  batchNo: 1,
  batchLabel: '',
  incoterm: undefined,
  customerNote: '',
  actualRfdDate: '',
  firstRfdDate: '',
  jobs: [{ ...emptyJob('job-1'), items: [emptyJobItem('jobitem-1')] }],
  importedFromExcel: false,
  colourCode: '',
  packingWorks: [],
  targetPackingDate: '',
  packingDate: '',
  targetPackingMaterialMfgDate: '',
  actualPackingMaterialMfgDate: '',
  quotedPackingCost: undefined,
  packingStatus: '',
  packages: [],
  containers: [],
  pol: '',
  pod: '',
  shippingLine: '',
  clearingAgent: '',
  bookingNo: '',
  portInDate: '',
  etdSailingDate: '',
  croArrivalDate: '',
  actualArrivalDate: '',
  hubArrivalDate: '',
  hubStayedDays: undefined,
  ccDocsDate: '',
  shippingAgent: '',
  cutOffDate: '',
  stuffingLocation: '',
  pickupFrom: '',
  vesselVoyage: '',
  packingCost: 0,
  transportationCharges: 0,
  containerDetention: 0,
  insurance: 0,
  truckingLhrToKhi: 0,
  fumigationCost: 0,
  lashing: 0,
  hubCharges: 0,
  fobCharges: undefined,
  loloYardCharges: undefined,
  dumpAtYard: undefined,
  dumpingFreight: undefined,
  weighmentCharges: undefined,
  loadingUnloadingCharges: undefined,
  portReturnCharges: undefined,
  portStorageCharges: undefined,
  hubContainerMovement: 0,
  customClearanceCharges: 0,
  portCharges: 0,
  dhlCharges: 0,
  seaAirFreight: 0,
  quotedSeaFreight: undefined,
  status: '',
  remarksLog: [],
  systemRemarks: '',
  gateOutDate: '',
  sentToTrucking: false,
  bankName: '',
  paymentTerm: '',
  ...DOCUMENTATION_DEFAULTS,
}

export interface WizardStepDef {
  step: number
  key: string
  label: string
  fields: (keyof LogisticsDraft)[]
}

export const WIZARD_STEPS: WizardStepDef[] = [
  {
    step: 1,
    key: 'order',
    label: 'Order Details',
    fields: ['orderType', 'department', 'shipmentMode', 'jobKind', 'originCountry', 'originCity', 'originProvince',
      'customerName', 'moNo', 'batchNo', 'batchLabel', 'incoterm', 'customerNote', 'firstRfdDate', 'actualRfdDate', 'jobs'],
  },
  {
    step: 2,
    key: 'packing',
    label: 'Packing',
    fields: ['packingWorks', 'colourCode', 'targetPackingDate', 'packingDate',
      'targetPackingMaterialMfgDate', 'actualPackingMaterialMfgDate', 'quotedPackingCost',
      'packingCost', 'packingStatus', 'packages'],
  },
  {
    step: 3,
    key: 'shipping',
    label: 'Shipping',
    fields: ['containers', 'pol', 'pod', 'shippingLine', 'clearingAgent',
      'bookingNo', 'portInDate', 'etdSailingDate', 'croArrivalDate', 'actualArrivalDate',
      'hubArrivalDate', 'hubStayedDays', 'ccDocsDate', 'shippingAgent',
      'cutOffDate', 'stuffingLocation', 'pickupFrom', 'vesselVoyage'],
  },
  {
    step: 4,
    key: 'expenditures',
    label: 'Expenditures',
    fields: ['transportationCharges', 'containerDetention', 'insurance',
      'truckingLhrToKhi', 'fumigationCost', 'lashing', 'hubCharges', 'hubContainerMovement',
      'customClearanceCharges', 'portCharges', 'dhlCharges', 'seaAirFreight', 'quotedSeaFreight', 'fobCharges',
      'loloYardCharges', 'dumpAtYard', 'dumpingFreight', 'weighmentCharges', 'loadingUnloadingCharges', 'portReturnCharges', 'portStorageCharges'],
  },
  { step: 5, key: 'status', label: 'Status', fields: ['status', 'remarksLog', 'gateOutDate', 'sentToTrucking'] },
  {
    step: 6,
    key: 'documentation',
    label: 'Documentation',
    fields: ['bankName', 'paymentTerm', ...DOCUMENT_ITEMS.map((d) => d.key)],
  },
]


export const EXPORT_STATUSES = [
  'Under Production',
  'Under Packing',
  'Dispatched',
  'Transportation',
  'Under Shipping Arrangement',
  'At HUB',
  'At Port',
  'On Water',
  'Delivered',
] as const

export const LOCAL_STATUSES = [
  'Under Production',
  'Under Packing',
  'Dispatched',
  'Transportation',
  'Delivered',
] as const

export function statusesFor(orderType: OrderType): readonly string[] {
  return orderType === 'Export' ? EXPORT_STATUSES : LOCAL_STATUSES
}


export function daysBetween(fromISO?: string, toISO?: string): number | null {
  if (!fromISO || !toISO) return null
  const a = new Date(fromISO).getTime()
  const b = new Date(toISO).getTime()
  if (Number.isNaN(a) || Number.isNaN(b)) return null
  return Math.round((b - a) / 86_400_000)
}


export function arrivalDelayDays(o: { croArrivalDate?: string; actualArrivalDate?: string }): number | null {
  if (!o.croArrivalDate) return null
  const end = o.actualArrivalDate || new Date().toISOString().slice(0, 10)
  return daysBetween(o.croArrivalDate, end)
}


function n(v: unknown): number {
  const num = Number(v)
  return Number.isFinite(num) ? num : 0
}


export function itemUnitWeight(item: Pick<LogisticsJobItem, 'quantity' | 'netWeight'>): number | undefined {
  const netWeight = n(item.netWeight)
  const quantity = n(item.quantity)
  if (item.netWeight == null || !quantity) return undefined
  return netWeight / quantity
}


export function jobQuantity(job: Pick<LogisticsJob, 'items'>): number {
  return job.items.length
}


export function jobNetWeight(job: Pick<LogisticsJob, 'items'>): number {
  return job.items.reduce((s, it) => s + n(it.netWeight), 0)
}

export const totalQuantity = (jobs: LogisticsJob[]) =>
  jobs.reduce((s, j) => s + jobQuantity(j), 0)

export const totalNetWeight = (jobs: LogisticsJob[]) =>
  jobs.reduce((s, j) => s + jobNetWeight(j), 0)


export function orderTypeLabel(department: Department, orderType: OrderType): string {
  return `${department} ${orderType}`
}


export const jobNumbers = (jobs: LogisticsJob[]) =>
  jobs.map((j) => j.jobNo).filter((j) => !!j)

export function jobPendingFields(job: LogisticsJob): string[] {
  const out: string[] = []
  if (!job.componentDetail) out.push('Component detail')
  if (job.items.length === 0) out.push('Items')
  return out
}


export function batchDisplayLabel(batchNo: number, batchLabel?: string): string {
  return batchLabel?.trim() || `Batch ${batchNo}`
}


export function nextBatchNo(moNo: string, existingOrders: { moNo?: string; batchNo: number }[]): number {
  if (!moNo) return 1
  const siblings = existingOrders.filter((o) => o.moNo === moNo)
  if (siblings.length === 0) return 1
  return Math.max(...siblings.map((o) => o.batchNo)) + 1
}


export interface CrossBatchItem {
  sourceOrderId: string
  sourceBatchLabel: string

  sourceJobId: string

  sourceJobNo: string
  item: LogisticsJobItem
}


export function marketingDelay(firstRfdDate?: string, gateOutDate?: string): number | null {
  if (!firstRfdDate) return null
  const end = gateOutDate || new Date().toISOString().slice(0, 10)
  return daysBetween(firstRfdDate, end)
}


export function packingDelay(b: { firstRfdDate?: string; packingDate?: string }): number | null {
  return daysBetween(b.firstRfdDate, b.packingDate)
}


export function packingMaterialMfgDelay(
  b: { targetPackingMaterialMfgDate?: string; actualPackingMaterialMfgDate?: string },
): number | null {
  return daysBetween(b.targetPackingMaterialMfgDate, b.actualPackingMaterialMfgDate)
}


function cost(value: unknown): number | null {
  if (value === null || value === undefined || value === '') return null
  const num = Number(value)
  return Number.isFinite(num) ? num : null
}


export function packingSavings(b: { quotedPackingCost?: unknown; packingCost?: unknown }): number | null {
  const quoted = cost(b.quotedPackingCost)
  const actual = cost(b.packingCost)
  if (quoted === null || actual === null) return null
  return quoted - actual
}


export function seaFreightSavings(b: { quotedSeaFreight?: unknown; seaAirFreight?: unknown }): number | null {
  const quoted = cost(b.quotedSeaFreight)
  const actual = cost(b.seaAirFreight)
  if (quoted === null || actual === null) return null
  return quoted - actual
}


export interface ExternalAllocationSource {
  allocations: PackageAllocation[]
}


export function allocatedQuantity(
  itemId: string,
  packages: LogisticsPackage[],
  externalPackages: ExternalAllocationSource[] = [],
): number {
  return [...packages, ...externalPackages].reduce(
    (sum, pkg) => sum + pkg.allocations
      .filter((a) => a.itemId === itemId)
      .reduce((s, a) => s + (a.quantity ?? 0), 0),
    0,
  )
}

export function outstandingQuantity(
  item: LogisticsJobItem,
  packages: LogisticsPackage[],
  externalPackages: ExternalAllocationSource[] = [],
): number {
  return (item.quantity ?? 0) - allocatedQuantity(item.id, packages, externalPackages)
}

export function outstandingByItem(
  items: LogisticsJobItem[],
  packages: LogisticsPackage[],
  externalPackages: ExternalAllocationSource[] = [],
): Record<string, number> {
  const out: Record<string, number> = {}
  for (const item of items) out[item.id] = outstandingQuantity(item, packages, externalPackages)
  return out
}


export function packageNetWeight(pkg: LogisticsPackage, allItems: LogisticsJobItem[]): number | undefined {
  let total = 0
  let matched = false
  for (const alloc of pkg.allocations) {
    const item = allItems.find((it) => it.id === alloc.itemId)
    if (!item) continue
    const unitWeight = itemUnitWeight(item)
    if (unitWeight === undefined) continue
    total += (alloc.quantity ?? 0) * unitWeight
    matched = true
  }
  return matched ? total : undefined
}


export function packageGrossWeight(pkg: LogisticsPackage, allItems: LogisticsJobItem[]): number | undefined {
  const net = packageNetWeight(pkg, allItems)
  const rawBoxWeight = pkg.boxWeight as unknown
  if (net === undefined || rawBoxWeight == null || rawBoxWeight === '') return undefined
  return net + n(rawBoxWeight)
}


export function packageNo(index: number, total: number): string {
  return `${index + 1}/${total}`
}


export function totalPackageGrossWeight(packages: LogisticsPackage[], allItems: LogisticsJobItem[]): number {
  return packages.reduce((s, p) => s + (packageGrossWeight(p, allItems) ?? 0), 0)
}


export const HUB_RATE_PER_KG = 1

export function hubChargesFor(packages: LogisticsPackage[], allItems: LogisticsJobItem[]): number | undefined {
  const weights = packages
    .map((p) => packageGrossWeight(p, allItems))
    .filter((w): w is number => w !== undefined)
  if (weights.length === 0) return undefined
  return Math.round(weights.reduce((s, w) => s + w, 0) * HUB_RATE_PER_KG * 100) / 100
}


export function totalPackageNetWeight(packages: LogisticsPackage[], allItems: LogisticsJobItem[]): number {
  return packages.reduce((s, p) => s + (packageNetWeight(p, allItems) ?? 0), 0)
}


export function outstandingForOtherPackages(
  item: LogisticsJobItem,
  packages: LogisticsPackage[],
  excludePackageIndex: number,
  externalPackages: ExternalAllocationSource[] = [],
): number {
  const thisPackage = packages[excludePackageIndex]
  const ownAllocation = thisPackage?.allocations.find((a) => a.itemId === item.id)?.quantity ?? 0
  return outstandingQuantity(item, packages, externalPackages) + ownAllocation
}


export function isAllocationLocked(
  item: LogisticsJobItem,
  packages: LogisticsPackage[],
  packageIndex: number,
  externalPackages: ExternalAllocationSource[] = [],
): boolean {
  const thisPackage = packages[packageIndex]
  const ownAllocation = thisPackage?.allocations.find((a) => a.itemId === item.id)?.quantity ?? 0
  return outstandingQuantity(item, packages, externalPackages) <= 0 && !ownAllocation
}


export function overAllocationErrors(
  jobs: LogisticsJob[],
  packages: LogisticsPackage[],
  externalPackages: ExternalAllocationSource[] = [],
): string[] {
  const errors: string[] = []
  for (const job of jobs) {
    for (const item of job.items) {
      if (item.quantity == null) continue
      const total = allocatedQuantity(item.id, packages, externalPackages)
      if (total > item.quantity) {
        const label = item.itemName || `Item ${item.id}`
        errors.push(`"${label}" is allocated ${total} across packages, more than its ordered quantity of ${item.quantity}`)
      }
    }
  }
  return errors
}


export function buildRemarksFeed(remarksLog: RemarkEntry[]): RemarkEntry[] {
  return [...remarksLog].sort((a, b) => a.authoredAt.localeCompare(b.authoredAt))
}

export function canEditRemark(userRole: string): boolean {
  return userRole === 'admin'
}

/* ------------------------------------------------------------------ */
/* What still blocks Submit                                            */
/* ------------------------------------------------------------------ */

const absent = (v: unknown) => v === undefined || v === null || v === ''

export function submitRequirements(
  d: z.input<typeof consignmentDraftSchema>,
): SubmitRequirement[] {
  const out: SubmitRequirement[] = []

  const at = (step: number) => {
    const def = WIZARD_STEPS.find((s) => s.step === step)
    return { step, stepLabel: def?.label ?? `Step ${step}` }
  }

  const need = (step: number, message: string) => out.push({ message, ...at(step) })

  if (!d.customerName?.trim()) need(1, 'Customer name is required')

  if (d.orderType === 'Export') {
    if (!d.originCountry?.trim()) need(1, 'Country of origin is required for exports')
  } else if (d.orderType === 'Local') {
    if (!d.originCity?.trim()) need(1, 'City is required for local orders')
    if (!d.originProvince?.trim()) need(1, 'Province is required for local orders')
  }

  const jobs = d.jobs ?? []
  if (jobs.length === 0) need(1, 'Add at least one job')

  jobs.forEach((job, i) => {
    const jn = i + 1
    if (!job.componentDetail) need(1, `Job ${jn}: component detail is required`)

    const items = job.items ?? []
    if (items.length === 0) need(1, `Job ${jn}: add at least one item`)

    items.forEach((item, j) => {
      const inum = j + 1
      if (!item.itemName) need(1, `Job ${jn}, item ${inum}: item name is required`)
      const qty = Number(item.quantity)
      if (absent(item.quantity) || Number.isNaN(qty) || qty <= 0) {
        need(1, `Job ${jn}, item ${inum}: quantity must be greater than 0`)
      }
    })
  })

  return out
}
