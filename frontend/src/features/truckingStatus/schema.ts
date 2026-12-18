import { z } from 'zod'
import type { SubmitRequirement } from '@/lib/submitRequirements'
import { uuid } from '@/lib/uuid'

export const MOVEMENT_TYPES = ['Intrafactory', 'Outbound', 'Inbound'] as const
export type MovementType = (typeof MOVEMENT_TYPES)[number]

export const TRUCKING_SOURCES = ['manual', 'from-logistics', 'from-import-fob', 'from-export'] as const
export type TruckingSource = (typeof TRUCKING_SOURCES)[number]

export const SHIFTING_TYPES = ['Regular', 'Special', 'Emergency', 'Others'] as const

export const VEHICLE_TYPES = [
  'Mazda', 'Shehzore', 'Rickshaw',
  "20' Flat Bed", "40' Flat Bed",
  "20' Container Carrier", "40' Container Carrier",
] as const

export const IRS_FACTORIES = [
  'DemoCast',
  'Blueforge Engineering',
  'Northstar Engineering',
  'Northstar Brothers Unit 2',
  'Blueforge Engineering Unit 2',
] as const

export const CONTAINER_TYPES = ['20ft', '40ft', '40ft HC', 'Other'] as const


export const PAYMENT_TERMS = ['Customer to pay', 'IRS to pay'] as const


export const INVOICE_PAYMENT_STATUSES = ['Paid', 'Un-Paid', 'Direct'] as const

export const VEHICLE_TRACKING_STATUSES = ['Going to load', 'Loading', 'On road', 'Delivered'] as const
export type VehicleTrackingStatus = (typeof VEHICLE_TRACKING_STATUSES)[number]

export const vehiclePackageRefSchema = z.object({
  packageId: z.string(),
})
export type VehiclePackageRef = z.infer<typeof vehiclePackageRefSchema>


export const vehicleImportRefSchema = z.object({
  consignmentId: z.string(), // importsStatus ConsignmentRow.systemId

  grossWeight: z.number().optional(),
  label: z.string().optional(),
})
export type VehicleImportRef = z.infer<typeof vehicleImportRefSchema>


export const vehicleItemAllocationSchema = z.object({
  itemId: z.string(),
  quantity: z.number().min(0).optional(),

  weight: z.number().min(0).optional(),
})
export type VehicleItemAllocation = z.infer<typeof vehicleItemAllocationSchema>

export const vehicleContainerSchema = z.object({
  containerNo: z.string().optional(),
  containerType: z.string().optional(),
})
export type VehicleContainer = z.infer<typeof vehicleContainerSchema>

export const vehicleSchema = z.object({

  id: z.string().default(() => `vehicle-${uuid()}`),
  vehicleNumber: z.string().optional(),
  vehicleType: z.string().optional(),
  noOfPackages: z.number().int().min(0).optional(),
  driverPhone: z.string().optional(),
  grossWeight: z.number().min(0).optional(),

  containers: z.array(vehicleContainerSchema).default([]),
  containerNo: z.string().optional(),
  containerType: z.string().optional(),
  trackingStatus: z.enum(VEHICLE_TRACKING_STATUSES).optional(),

  quotedFreight: z.number().min(0).optional(),
  actualFreight: z.number().min(0).optional(),

  otherJobsPackages: z.number().optional(),
  otherJobsGrossWeight: z.number().optional(),

  packageRefs: z.array(vehiclePackageRefSchema).default([]),

  importConsignmentRefs: z.array(vehicleImportRefSchema).default([]),

  itemAllocations: z.array(vehicleItemAllocationSchema).default([]),
})
export type Vehicle = z.infer<typeof vehicleSchema>

export function emptyVehicle(): Vehicle {
  return {
    id: `vehicle-${uuid()}`,
    vehicleNumber: '',
    vehicleType: '',
    noOfPackages: 0,
    driverPhone: '',
    grossWeight: 0,
    containers: [],
    containerNo: '',
    containerType: '',
    trackingStatus: 'Going to load',
    packageRefs: [],
    importConsignmentRefs: [],
    itemAllocations: [],
  }
}


export const takenSourceSnapshotSchema = z.object({
  sourcePackageId: z.string().optional(), // LogisticsPackage.id, if package-wise

  sourceItemId: z.string().optional(),

  uom: z.string().optional(),
  label: z.string(), // the package no. ("1/2") on a package-wise line
  itemDetails: z.string().optional(), // a package's CONTENTS: "Headstock-1 x5, Pinion-2 x10"

  contents: z.array(z.object({
    itemName: z.string().optional(),
    quantity: z.number().optional(),
  })).default([]),
  quantity: z.number().optional(),
  weight: z.number().optional(),
  netWeight: z.number().optional(),
  grossWeight: z.number().optional(),
  length: z.number().optional(),
  width: z.number().optional(),
  height: z.number().optional(),
})
export type TakenSourceSnapshot = z.infer<typeof takenSourceSnapshotSchema>

export const TRUCK_UNITS = [
  'Pcs', 'Set', 'Pair', 'Roll', 'Box', 'Carton', 'Drum', 'Pallet',
  'Kg', 'Ton', 'Bag', 'Bundle', 'Coil', 'Sheet',
] as const


export const WEIGHT_UNITS_IN_KG: Record<string, number> = { kg: 1, ton: 1000 }

export function isWeightUnit(uom?: string | null): boolean {
  return (uom ?? '').trim().toLowerCase() in WEIGHT_UNITS_IN_KG
}


export function itemTotalInAllocationUnit(
  item: { quantity?: number; uom?: string; grossWeight?: number },
): number | undefined {
  if (isWeightUnit(item.uom) && item.grossWeight != null) return item.grossWeight
  if (item.quantity == null) return undefined
  return item.quantity * (WEIGHT_UNITS_IN_KG[(item.uom ?? '').trim().toLowerCase()] ?? 1)
}

export const truckingItemSchema = z.object({
  id: z.string(),
  itemDetails: z.string().optional(),
  quantity: z.number().min(0).optional(),
  uom: z.string().optional(),
  pickup: z.string().optional(),
  destination: z.string().optional(),
  referenceNo: z.string().optional(),
})
export type TruckingItem = z.infer<typeof truckingItemSchema>

let truckItemSeq = 0
export function emptyTruckItem(): TruckingItem {
  truckItemSeq += 1
  return {
    id: `item-${Date.now()}-${truckItemSeq}`,
    itemDetails: '',
    quantity: undefined,
    uom: '',
    pickup: '',
    destination: '',
    referenceNo: '',
  }
}

export const movementSchema = z.object({
  movementType: z.enum(MOVEMENT_TYPES),
  source: z.enum(TRUCKING_SOURCES),

  sourceRef: z.string().optional(),

  takenAt: z.string().optional(),

  takenSnapshot: z.array(takenSourceSnapshotSchema).default([]),
  executionDate: z.string().optional(), // ISO yyyy-mm-dd
  transporterName: z.string().optional(),
  shiftingType: z.enum(SHIFTING_TYPES).optional(),

  items: z.array(truckingItemSchema).default([]),
  itemDetails: z.string().optional(),


  sources: z.array(z.object({
    source: z.string(),
    sourceRef: z.string(),


    sourceLabel: z.string().optional(),
    packages: z.number().optional(),
  })).default([]),
  pickups: z.array(z.string()).default([]),
  destinations: z.array(z.string()).default([]),

  pickup: z.string().optional(),
  destination: z.string().optional(),
  referenceNo: z.string().optional(),
})

export const vehiclesSchema = z.object({
  vehicles: z.array(vehicleSchema),
})

export const freightSchema = z.object({

  quotedFreight: z.number().min(0).optional(),
  actualFreight: z.number().min(0).optional(),
  paymentTerm: z.enum(PAYMENT_TERMS).optional(),

  billBuiltyStatus: z.string().max(30).optional(),
  ledgerEntryStatus: z.string().max(30).optional(),
  billClearanceStatus: z.string().max(30).optional(),
  invoices: z.array(z.object({
    id: z.number().optional(),
    invoiceNo: z.string().max(100).optional(),
    billGenerationDate: z.string().optional(),
    billSubmission: z.string().optional(),
    paymentDate: z.string().optional(),
    paymentBy: z.string().max(50).optional(),
    amount: z.number().min(0).optional(),
    paymentStatus: z.enum(INVOICE_PAYMENT_STATUSES).optional(),
    vehicleIds: z.array(z.string()).default([]),
  })).default([]),

  detention: z.number().min(0).optional(),
})

export const trackingSchema = z.object({
  dispatchNoteDate: z.string().optional(),
  etaWorks: z.string().optional(),

  transitDays: z.number().int().min(0).optional(),
  remarks: z.string().optional(),

  systemRemarks: z.string().default(''),
})


export const truckingDraftSchema = movementSchema
  .extend(vehiclesSchema.shape)
  .extend(freightSchema.shape)
  .extend(trackingSchema.shape)

export type TruckingDraft = z.infer<typeof truckingDraftSchema>


export const truckingSubmitSchema = truckingDraftSchema.superRefine((val, ctx) => {
  if (!val.vehicles?.length) {
    ctx.addIssue({ code: z.ZodIssueCode.custom, path: ['vehicles'], message: 'At least one vehicle is required' })
  }
  if (val.movementType === 'Inbound') {
    val.vehicles?.forEach((v, i) => {
      if (!v.containerNo?.trim()) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ['vehicles', i, 'containerNo'],
          message: 'Container no. is required for import FOB',
        })
      }
    })
  }
})

export const DRAFT_DEFAULT_VALUES: TruckingDraft = {
  movementType: 'Outbound',
  source: 'manual',
  sourceRef: undefined,
  takenAt: undefined,
  takenSnapshot: [],
  executionDate: '',
  transporterName: '',
  shiftingType: 'Regular',
  items: [emptyTruckItem()],
  itemDetails: '',
  sources: [],
  pickups: [],
  destinations: [],
  pickup: '',
  destination: '',
  referenceNo: '',
  vehicles: [],
  quotedFreight: 0,
  actualFreight: 0,
  paymentTerm: 'Customer to pay',
  billBuiltyStatus: undefined,
  ledgerEntryStatus: undefined,
  billClearanceStatus: undefined,
  invoices: [],
  detention: 0,
  dispatchNoteDate: '',
  etaWorks: '',
  transitDays: undefined,
  remarks: '',
  systemRemarks: '',
}

export interface WizardStepDef {
  step: number
  key: string
  label: string
  fields: (keyof TruckingDraft)[]
}

export const WIZARD_STEPS: WizardStepDef[] = [
  {
    step: 1,
    key: 'orders',
    label: 'Orders',
    fields: ['sources'],
  },
  {
    step: 2,
    key: 'movement',
    label: 'Movement & Item',
    fields: [
      'movementType', 'executionDate', 'transporterName', 'shiftingType',
      'items', 'itemDetails', 'pickups', 'destinations', 'referenceNo',
    ],
  },
  { step: 3, key: 'vehicles', label: 'Vehicles', fields: ['vehicles'] },
  {
    step: 4,
    key: 'freight',
    label: 'Freight & Payment',
    fields: ['paymentTerm', 'invoices', 'detention',
             'billBuiltyStatus', 'ledgerEntryStatus', 'billClearanceStatus'],
  },
  { step: 5, key: 'tracking', label: 'Tracking', fields: ['dispatchNoteDate', 'etaWorks', 'transitDays', 'remarks'] },
]

export function freightSavings(quoted?: number, actual?: number): number | null {
  if (quoted == null || actual == null) return null
  return quoted - actual
}


export function ratePerKg(actualFreight?: number, totalGrossWeight?: number): number | null {
  if (!actualFreight || !totalGrossWeight) return null
  return actualFreight / totalGrossWeight
}


export function fleetFreight(
  vehicles: Vehicle[] | undefined, field: 'quotedFreight' | 'actualFreight',
): number | null {
  const values = (vehicles ?? []).map((v) => v[field]).filter((n): n is number => n != null)
  return values.length ? values.reduce((a, b) => a + b, 0) : null
}


export function fleetSavings(vehicles?: Vehicle[]): number | null {
  const both = (vehicles ?? []).filter(
    (v) => v.quotedFreight != null && v.actualFreight != null)
  if (!both.length) return null
  return both.reduce((sum, v) => sum + (v.quotedFreight! - v.actualFreight!), 0)
}


export function fleetRatePerKg(vehicles?: Vehicle[]): { rate: number | null; basis: number; of: number } {
  const costed = (vehicles ?? []).filter(
    (v) => v.actualFreight != null && v.grossWeight != null && v.grossWeight > 0)
  const freight = costed.reduce((s, v) => s + v.actualFreight!, 0)
  const weight = costed.reduce((s, v) => s + v.grossWeight!, 0)
  return {
    rate: costed.length && weight > 0 ? freight / weight : null,
    basis: costed.length,
    of: (vehicles ?? []).length,
  }
}


export function vehicleJobLoad(
  vehicle: Vehicle | undefined,
  snapshot: TakenSourceSnapshot[] | undefined,
): { packages: number | undefined; grossWeight: number | undefined } {
  if (!vehicleDerivesLoad(vehicle, snapshot)) {
    return { packages: vehicle?.noOfPackages, grossWeight: vehicle?.grossWeight }
  }

  const mine = derivedVehicleLoad(snapshot, vehicle?.packageRefs, vehicle?.itemAllocations)
  return { packages: mine.count, grossWeight: mine.grossWeight }
}


export function jobGrossWeight(
  vehicles?: Vehicle[], snapshot?: TakenSourceSnapshot[],
): number {
  return (vehicles ?? []).reduce(
    (s, v) => s + (Number(vehicleJobLoad(v, snapshot).grossWeight) || 0), 0)
}


export function totalGrossWeight(vehicles?: Vehicle[]): number {
  return (vehicles ?? []).reduce((s, v) => s + (Number(v.grossWeight) || 0), 0)
}


export function vehicleCount(vehicles?: Vehicle[]): number {
  return (vehicles ?? []).length
}

export function vehicleIndexForPackage(vehicles: Vehicle[], packageId: string): number | null {
  const idx = vehicles.findIndex((v) => v.packageRefs?.some((r) => r.packageId === packageId))
  return idx === -1 ? null : idx
}

export function hasPackageLines(snapshot?: TakenSourceSnapshot[]): boolean {
  return (snapshot ?? []).some((s) => !!s.sourcePackageId)
}

const round3 = (n: number) => Math.round(n * 1000) / 1000


export const IMPORT_ITEM_PREFIX = 'import:'


export type AllocatableItem = TruckingItem & { grossWeight?: number }

export function importItemKey(sourceItemId: string): string {
  return `${IMPORT_ITEM_PREFIX}${sourceItemId}`
}


export function importItems(snapshot?: TakenSourceSnapshot[]): AllocatableItem[] {
  return (snapshot ?? [])
    .filter((s) => !s.sourcePackageId && s.sourceItemId)
    .map((s) => ({
      id: importItemKey(s.sourceItemId!),
      itemDetails: s.label,
      quantity: s.quantity,
      uom: s.uom,
      grossWeight: s.grossWeight,
    }))
}


export function itemAllocationTotals(
  items: AllocatableItem[] | undefined,
  vehicles: Vehicle[] | undefined,
): Map<string, { allocated?: number; total?: number; over: boolean; byWeight: boolean }> {
  const out = new Map<string, { allocated?: number; total?: number; over: boolean; byWeight: boolean }>()

  for (const item of items ?? []) {
    const byWeight = isWeightUnit(item.uom)
    let allocated: number | undefined

    for (const v of vehicles ?? []) {
      for (const a of v.itemAllocations ?? []) {
        if (a.itemId !== item.id) continue
        const value = byWeight ? a.weight : a.quantity
        if (value == null) continue
        allocated = round3((allocated ?? 0) + value)
      }
    }

    const total = itemTotalInAllocationUnit(item)
    out.set(item.id, {
      allocated,
      total,
      over: allocated != null && total != null && allocated > total,
      byWeight,
    })
  }

  return out
}

export function derivedVehicleLoad(
  snapshot: TakenSourceSnapshot[] | undefined,
  refs: VehiclePackageRef[] | undefined,
  itemAllocations?: VehicleItemAllocation[],
) {
  const byId = new Map(
    (snapshot ?? []).filter((s) => s.sourcePackageId).map((s) => [s.sourcePackageId!, s]),
  )
  const picked = (refs ?? [])
    .map((r) => byId.get(r.packageId))
    .filter((s): s is TakenSourceSnapshot => !!s)

  const values = picked.map((s) => s.grossWeight).filter((n): n is number => n != null)
  const gross = values.length === 0
    ? { value: undefined, basis: 0 }
    : { value: round3(values.reduce((a, b) => a + b, 0)), basis: values.length }

  const itemWeights = (itemAllocations ?? [])
    .map((a) => a.weight)
    .filter((n): n is number => n != null)

  const grossWeight = gross.value == null && itemWeights.length === 0
    ? undefined
    : round3((gross.value ?? 0) + itemWeights.reduce((a, b) => a + b, 0))

  return {
    count: (refs ?? []).length,
    grossWeight,
    grossBasis: gross.basis,

    itemWeight: itemWeights.length ? round3(itemWeights.reduce((a, b) => a + b, 0)) : undefined,
  }
}


export function carriedItems(
  snapshot: TakenSourceSnapshot[] | undefined, vehicles: Vehicle[] | undefined,
): { itemName: string; quantity: number | null }[] {
  const loaded = assignedPackageIds(vehicles ?? [])
  const totals = new Map<string, number | null>()

  for (const p of snapshot ?? []) {
    if (!p.sourcePackageId || !loaded.has(p.sourcePackageId)) continue
    for (const line of p.contents ?? []) {
      const name = (line.itemName ?? '').trim()
      if (!name) continue
      const running = totals.get(name)
      if (line.quantity == null) {
        if (!totals.has(name)) totals.set(name, null)
      } else {
        totals.set(name, (running ?? 0) + line.quantity)
      }
    }
  }

  return [...totals].map(([itemName, quantity]) => ({ itemName, quantity }))
}

export function vehicleDerivesLoad(
  vehicle: Vehicle | undefined,
  snapshot: TakenSourceSnapshot[] | undefined,
): boolean {
  return hasPackageLines(snapshot)
    || (vehicle?.itemAllocations ?? []).some((a) => a.weight != null)
}

export function vehicleTotalLoad(
  vehicle: Vehicle | undefined,
  snapshot: TakenSourceSnapshot[] | undefined,
  packageWise: boolean,
): { packages: number | undefined; grossWeight: number | undefined } {
  if (!packageWise && !vehicleDerivesLoad(vehicle, snapshot)) {
    return { packages: vehicle?.noOfPackages, grossWeight: vehicle?.grossWeight }
  }

  const mine = derivedVehicleLoad(snapshot, vehicle?.packageRefs, vehicle?.itemAllocations)
  const add = (others: number | undefined, own: number | undefined) => {
    if (others == null && own == null) return undefined
    return round3((others ?? 0) + (own ?? 0))
  }

  return {
    packages: (vehicle?.otherJobsPackages ?? 0) + mine.count,
    grossWeight: add(vehicle?.otherJobsGrossWeight, mine.grossWeight),
  }
}


export function composeReference(
  sources: { sourceLabel?: string; sourceRef: string }[],
): string {
  return sources.map((s) => s.sourceLabel || s.sourceRef).filter(Boolean).join(' & ')
}

export function assignedPackageIds(vehicles: Vehicle[]): Set<string> {
  const out = new Set<string>()
  for (const v of vehicles) for (const r of v.packageRefs ?? []) out.add(r.packageId)
  return out
}


export interface TrackingRollup {
  total: number
  delivered: number
  slowestStage: VehicleTrackingStatus | null
  label: string
}

export function trackingRollup(vehicles?: Vehicle[]): TrackingRollup {
  const list = vehicles ?? []
  const total = list.length
  const delivered = list.filter((v) => v.trackingStatus === 'Delivered').length
  let slowest: VehicleTrackingStatus | null = null
  if (total > 0) {
    const idx = Math.min(
      ...list.map((v) =>
        v.trackingStatus ? VEHICLE_TRACKING_STATUSES.indexOf(v.trackingStatus) : 0,
      ),
    )
    slowest = VEHICLE_TRACKING_STATUSES[idx] ?? null
  }
  const label =
    total === 0
      ? 'No vehicles'
      : `${delivered}/${total} delivered${slowest && delivered < total ? ` · ${slowest}` : ''}`
  return { total, delivered, slowestStage: slowest, label }
}


export function usesFactoryDropdowns(movementType: MovementType): boolean {
  return movementType === 'Intrafactory'
}

export function referenceLabel(movementType?: string): string {
  return movementType === 'Intrafactory' ? 'Bilty No.' : 'Shipment Reference No. / IDM'
}


export function jobDisplayName(
  job: { referenceNo?: string; movementType?: string },
  id?: string | number,
): { name: string; isFallback: boolean; note?: string } {
  const reference = (job.referenceNo ?? '').trim()
  if (reference) return { name: reference, isFallback: false }

  return {
    name: id != null ? `TRK-${id}` : 'Untitled trip',
    isFallback: true,
    note: `No ${referenceLabel(job.movementType)} entered — showing the system id instead.`,
  }
}


export function usesContainers(movementType: MovementType): boolean {
  return movementType === 'Inbound'
}

/* ------------------------------------------------------------------ */
/* What still blocks Submit                                            */
/* ------------------------------------------------------------------ */


export function submitRequirements(
  d: z.input<typeof truckingDraftSchema>,
): SubmitRequirement[] {
  const out: SubmitRequirement[] = []

  const at = (step: number) => {
    const def = WIZARD_STEPS.find((s) => s.step === step)
    return { step, stepLabel: def?.label ?? `Step ${step}` }
  }

  const need = (step: number, message: string) => out.push({ message, ...at(step) })

  if (d.movementType && d.movementType !== 'Intrafactory' && !d.referenceNo?.trim()) {
    need(1, 'Shipment reference / IDM is required for outbound and inbound movements')
  }

  const vehicles = (d.vehicles ?? []).filter(Boolean)
  if (vehicles.length === 0) need(2, 'At least one vehicle is required')

  if (d.movementType === 'Inbound') {
    vehicles.forEach((v, i) => {
      if (!v.containerNo?.trim()) {
        need(2, `Vehicle ${i + 1}: container no. is required for import FOB`)
      }
    })
  }

  return out
}
