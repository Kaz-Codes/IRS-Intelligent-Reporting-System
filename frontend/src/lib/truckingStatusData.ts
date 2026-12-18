import {
  MOVEMENT_TYPES,
  SHIFTING_TYPES,
  VEHICLE_TRACKING_STATUSES,
  DRAFT_DEFAULT_VALUES,
  emptyVehicle,
  emptyTruckItem,
  trackingRollup,
  totalGrossWeight,
  type TruckingDraft,
  type TruckingSource,
  type Vehicle,
  type TakenSourceSnapshot,
} from '@/features/truckingStatus/schema'
import { CONSIGNMENT_STATUSES } from '@/features/importsStatus/schema'
import * as logisticsData from '@/lib/logisticsStatusData'
import * as importsData from '@/lib/importsStatusData'
import type { TruckingReadthrough } from '@/features/logisticsStatus/schema'
import { packageGrossWeight } from '@/features/logisticsStatus/schema'
import { uuid } from './uuid'

export interface TruckingRow {
  systemId: string
  source: TruckingSource
  movementType: TruckingDraft['movementType']
  executionDate?: string
  transporterName?: string
  shiftingType?: TruckingDraft['shiftingType']
  itemDetails?: string
  pickup?: string
  destination?: string
  referenceNo?: string
  vehicles: Vehicle[]
  quotedFreight?: number
  actualFreight?: number
  paymentTerm?: TruckingDraft['paymentTerm']
  detention?: number
  dispatchNoteDate?: string
  etaWorks?: string
  remarks?: string
  sourceRef?: string
  takenAt?: string
  takenSnapshot?: TakenSourceSnapshot[]
  open?: boolean
}

function mulberry32(seed: number) {
  return function () {
    seed |= 0
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}
const rand = mulberry32(0x54_52_55_43) // "TRUC"

const TRANSPORTERS = ['Demo Transporter 1', 'Demo Transporter 2', 'Demo Transporter 3', 'Demo Transporter 4', 'Demo Transporter 5']
const VEHICLE_TYPES = ['Flatbed', 'Container 20ft', 'Container 40ft', 'Mazda', 'Shehzore']
const ITEMS = ['Cast iron fittings', 'Steel valves', 'Machined housings', 'Pump assemblies', 'Pipe spools', 'Gearbox castings']
const CITIES = ['Karachi', 'Lahore', 'Faisalabad', 'Multan', 'Islamabad', 'Sialkot']

function pick<T>(arr: readonly T[]): T {
  return arr[Math.floor(rand() * arr.length)]
}
function isoDate(offsetDays: number): string {
  const d = new Date()
  d.setDate(d.getDate() + offsetDays)
  return d.toISOString().slice(0, 10)
}

function mockVehicle(movementType: string, allDelivered: boolean): Vehicle {
  const v = emptyVehicle()
  v.vehicleNumber = `${pick(['LEA', 'JW', 'TKB', 'LES'])}-${Math.floor(1000 + rand() * 8999)}`
  v.vehicleType = pick(VEHICLE_TYPES)
  v.noOfPackages = Math.floor(5 + rand() * 40)
  v.driverPhone = `03${Math.floor(10 + rand() * 89)}-${Math.floor(1000000 + rand() * 8999999)}`
  v.grossWeight = Math.round((2200 + rand() * 19500) * 100) / 100
  if (movementType === 'Inbound') {
    v.containerNo = `${pick(['MSCU', 'TCLU', 'GESU'])}${Math.floor(1000000 + rand() * 8999999)}`
    v.containerType = pick(['20ft', '40ft', '40ft HC'])
    v.containers = [{ containerNo: v.containerNo, containerType: v.containerType }]
  }
  v.trackingStatus = allDelivered ? 'Delivered' : pick(VEHICLE_TRACKING_STATUSES)
  return v
}

function makeMockJob(i: number): TruckingRow {
  const movementType = pick(MOVEMENT_TYPES)
  const nVehicles = 1 + Math.floor(rand() * 4)
  const allDelivered = rand() > 0.6
  const vehicles = Array.from({ length: nVehicles }, () => mockVehicle(movementType, allDelivered))
  const quoted = Math.round((30000 + rand() * 170000) / 100) * 100
  const actual = Math.round((quoted * (0.85 + rand() * 0.25)) / 100) * 100
  const isIntra = movementType === 'Intrafactory'
  const incomplete = rand() > 0.75

  return {
    systemId: `TR-2026-${String(i + 1).padStart(4, '0')}`,
    source: 'manual',
    movementType,
    executionDate: isoDate(-Math.floor(rand() * 30)),
    transporterName: incomplete ? undefined : pick(TRANSPORTERS),
    shiftingType: pick(SHIFTING_TYPES),
    itemDetails: pick(ITEMS),
    pickup: isIntra ? pick(['DemoCast', 'Northstar Engineering', 'Blueforge Engineering']) : pick(CITIES),
    destination: isIntra ? pick(['Northstar Brothers Unit 2', 'Blueforge Engineering Unit 2']) : pick(CITIES),
    referenceNo: isIntra ? undefined : `${movementType === 'Inbound' ? 'IMP' : 'IDM'}-${Math.floor(10000 + rand() * 89999)}`,
    vehicles,
    quotedFreight: quoted,
    actualFreight: incomplete ? undefined : actual,
    paymentTerm: rand() > 0.5 ? 'Customer to pay' : 'IRS to pay',
    detention: rand() > 0.7 ? Math.round((5000 + rand() * 25000) / 100) * 100 : 0,
    dispatchNoteDate: isoDate(-Math.floor(rand() * 20)),
    etaWorks: isoDate(Math.floor(rand() * 10)),
    open: !allDelivered,
  }
}

const MANUAL_JOBS: TruckingRow[] = Array.from({ length: 26 }, (_, i) => makeMockJob(i))

const EDITS = new Map<string, TruckingRow>()


export function findTakenJobBySourceRef(sourceRef: string): TruckingRow | undefined {
  return [...EDITS.values()].find((r) => r.sourceRef === sourceRef)
}


function deriveFromLogistics(): TruckingRow[] {
  try {
    const rows = logisticsData.getLogisticsOrders() ?? []
    return rows
      .filter((r) => r.sentToTrucking && !findTakenJobBySourceRef(r.systemId))
      .map((r): TruckingRow => {
        const items = r.jobs.flatMap((j) => j.items)
        const first = items[0]
        const more = items.length - 1
        const itemSummary = first ? `${first.itemName}${more > 0 ? ` +${more} more` : ''}` : 'No items'
        const ref = r.jobs[0]?.jobNo || r.systemId
        const packingWorks = r.packingWorks?.[0]
        return {
          systemId: `TR-LOG-${r.systemId}`,
          source: 'from-logistics',
          sourceRef: r.systemId,
          movementType: 'Outbound',
          executionDate: r.gateOutDate,
          itemDetails: itemSummary,
          pickup: packingWorks || (r.orderType === 'Local' ? r.originCity : undefined),
          destination: r.orderType === 'Export' ? r.pol : undefined,
          referenceNo: ref,
          vehicles: [],
          open: true,
        }
      })
  } catch {
    return []
  }
}


function deriveFromImportsFob(): TruckingRow[] {
  try {
    const rows = importsData.getConsignments() ?? []
    const productionIdx = CONSIGNMENT_STATUSES.indexOf('Under Production')
    return rows
      .filter((r) =>
        CONSIGNMENT_STATUSES.indexOf(r.status) > productionIdx &&
        r.incoterm === 'FOB' &&
        !findTakenJobBySourceRef(r.systemId),
      )
      .map((r): TruckingRow => ({
        systemId: `TR-IMP-${r.systemId}`,
        source: 'from-import-fob',
        sourceRef: r.systemId,
        movementType: 'Inbound',
        itemDetails: r.items[0]?.itemName ?? r.requisitionSummary,
        pickup: r.origin,
        destination: r.branch,
        referenceNo: r.systemId,
        vehicles: [],
        open: true,
      }))
  } catch {
    return []
  }
}


function deriveFromExports(): TruckingRow[] {
  try {
    const rows = logisticsData.getLogisticsOrders() ?? []
    const READY_TO_PORT = new Set(['Under Packing', 'Transportation', 'Under Shipping Arrangement', 'At HUB'])
    return rows
      .filter((r) => r.orderType === 'Export' && READY_TO_PORT.has(r.status))
      .map((r): TruckingRow => {
        const items = r.jobs.flatMap((j) => j.items)
        const first = items[0]
        const more = items.length - 1
        const itemSummary = first ? `${first.itemName}${more > 0 ? ` +${more} more` : ''}` : 'No items'
        const packingWorks = r.packingWorks?.[0]
        return {
          systemId: `TR-EXP-${r.systemId}`,
          source: 'from-export',
          sourceRef: r.systemId,
          movementType: 'Outbound',
          itemDetails: itemSummary,
          pickup: packingWorks || 'Factory',
          destination: r.pol || 'Port of loading',
          referenceNo: r.jobs[0]?.jobNo || r.systemId,
          vehicles: [],
          open: true,
        }
      })
  } catch {
    return []
  }
}


export function deriveOpenRequests(): TruckingRow[] {
  return [...deriveFromLogistics(), ...deriveFromImportsFob(), ...deriveFromExports()]
}


export interface TruckingFilters {
  movementType?: string[]
  source?: string[]
  openOnly?: boolean
  search?: string
}

function applyEdits(row: TruckingRow): TruckingRow {
  return EDITS.get(row.systemId) ?? row
}

export function getTruckingJobs(filters: TruckingFilters = {}): TruckingRow[] {
  const manual = MANUAL_JOBS.map(applyEdits)
  const derived = deriveOpenRequests()
  const knownIds = new Set([...manual, ...derived].map((r) => r.systemId))
  const inProgressDrafts = [...EDITS.values()].filter((r) => !knownIds.has(r.systemId))
  let all = [...derived, ...manual, ...inProgressDrafts]

  if (filters.movementType?.length) {
    all = all.filter((r) => filters.movementType!.includes(r.movementType))
  }
  if (filters.source?.length) {
    all = all.filter((r) => filters.source!.includes(r.source))
  }
  if (filters.openOnly) {
    all = all.filter((r) => r.open)
  }
  if (filters.search?.trim()) {
    const q = filters.search.toLowerCase()
    all = all.filter((r) =>
      [r.systemId, r.transporterName, r.itemDetails, r.pickup, r.destination, r.referenceNo]
        .filter(Boolean)
        .some((s) => String(s).toLowerCase().includes(q)),
    )
  }
  return all
}

export function getTruckingJob(id: string): TruckingDraft | undefined {
  const row = getTruckingJobs().find((r) => r.systemId === id)
  if (!row) return undefined
  return rowToDraft(row)
}


export function isKnownRecord(systemId: string): boolean {
  return MANUAL_JOBS.some((r) => r.systemId === systemId) || deriveOpenRequests().some((r) => r.systemId === systemId)
}

export function updateTruckingJob(systemId: string, data: TruckingDraft): void {
  const base = getTruckingJobs().find((r) => r.systemId === systemId)
  const merged: TruckingRow = {
    ...(base ?? { systemId, source: 'manual', movementType: data.movementType, vehicles: [] }),
    ...data,
    systemId,
  }
  EDITS.set(systemId, merged)
}


export function takeAction(sourceType: 'from-logistics' | 'from-import-fob', sourceId: string): string {
  const newId = uuid()
  let snapshot: TakenSourceSnapshot[] = []
  let itemDetails = 'No items'
  let referenceNo = sourceId
  const movementType: TruckingDraft['movementType'] = sourceType === 'from-import-fob' ? 'Inbound' : 'Outbound'

  if (sourceType === 'from-logistics') {
    const order = logisticsData.getLogisticsOrder(sourceId)
    if (order) {
      const orderItems = order.jobs.flatMap((j) => j.items)
      snapshot = order.packages.length
        ? order.packages.map((pkg, i) => ({
            contents: [],
            sourcePackageId: pkg.id,
            label: `Package ${i + 1}${order.colourCode ? ` — ${order.colourCode}` : ''}`,
            itemDetails: pkg.allocations
              .map((a) => orderItems.find((it) => it.id === a.itemId)?.itemName)
              .filter(Boolean)
              .join(', '),
            quantity: pkg.allocations.reduce((s, a) => s + (a.quantity ?? 0), 0),
            weight: packageGrossWeight(pkg, orderItems),
          }))
        : orderItems.map((it) => ({
            contents: [],
            label: it.itemName || 'Item',
            itemDetails: it.itemName,
            quantity: it.quantity,
            weight: it.netWeight,
          }))
      const first = orderItems[0]
      const more = orderItems.length - 1
      itemDetails = first ? `${first.itemName}${more > 0 ? ` +${more} more` : ''}` : 'No items'
      referenceNo = order.jobs[0]?.jobNo || sourceId
    }
  } else {
    const consignment = importsData.getConsignment(sourceId)
    if (consignment) {
      snapshot = consignment.items.map((it) => ({
        contents: [],
        label: it.itemName || 'Item',
        itemDetails: it.itemName,
        quantity: it.quantity,
        weight: it.grossWeight ?? undefined,
      }))
      const first = consignment.items[0]
      const more = consignment.items.length - 1
      itemDetails = first ? `${first.itemName}${more > 0 ? ` +${more} more` : ''}` : 'No items'
      referenceNo = sourceId
    }
  }

  const draft: TruckingDraft = {
    ...DRAFT_DEFAULT_VALUES,
    movementType,
    source: sourceType,
    sourceRef: sourceId,
    takenAt: new Date().toISOString(),
    takenSnapshot: snapshot,
    items: [{ ...emptyTruckItem(), itemDetails, referenceNo }],
    itemDetails,
    referenceNo,
    pickups: [],
    destinations: [],
    vehicles: [emptyVehicle()],
  }
  updateTruckingJob(newId, draft)
  return newId
}


export function getTruckingReadthrough(logisticsOrderId: string): TruckingReadthrough | null {
  const taken = findTakenJobBySourceRef(logisticsOrderId)
  if (taken) {
    return {
      truckingJobId: taken.systemId,
      transporterName: taken.transporterName,
      vehicleCount: taken.vehicles.length,
      trackingRollupLabel: rollupLabel(taken),
      taken: true,
    }
  }
  const stillOpen = deriveFromLogistics().some((r) => r.sourceRef === logisticsOrderId)
  if (!stillOpen) return null
  return { truckingJobId: '', vehicleCount: 0, trackingRollupLabel: 'No vehicles', taken: false }
}

export function rowToDraft(row: TruckingRow): TruckingDraft {
  return {
    movementType: row.movementType,
    source: row.source,
    sourceRef: row.sourceRef,
    takenAt: row.takenAt,
    takenSnapshot: row.takenSnapshot ?? [],
    executionDate: row.executionDate ?? '',
    transporterName: row.transporterName ?? '',
    shiftingType: row.shiftingType ?? 'Regular',
    items: [{
      ...emptyTruckItem(),
      itemDetails: row.itemDetails ?? '',
      pickup: row.pickup ?? '',
      destination: row.destination ?? '',
      referenceNo: row.referenceNo ?? '',
    }],
    itemDetails: row.itemDetails ?? '',
    pickup: row.pickup ?? '',
    destination: row.destination ?? '',
    sources: row.source && row.sourceRef
      ? [{ source: row.source, sourceRef: row.sourceRef }]
      : [],
    pickups: row.pickup ? [row.pickup] : [],
    destinations: row.destination ? [row.destination] : [],
    referenceNo: row.referenceNo ?? '',
    vehicles: row.vehicles?.length ? row.vehicles : [emptyVehicle()],
    quotedFreight: row.quotedFreight ?? 0,
    actualFreight: row.actualFreight ?? 0,
    paymentTerm: row.paymentTerm ?? 'Customer to pay',
    invoices: [],
    detention: row.detention ?? 0,
    dispatchNoteDate: row.dispatchNoteDate ?? '',
    etaWorks: row.etaWorks ?? '',
    remarks: row.remarks ?? '',
    systemRemarks: '',
  }
}

export function rollupLabel(row: TruckingRow): string {
  return trackingRollup(row.vehicles).label
}

export function rowGrossWeight(row: TruckingRow): number {
  return totalGrossWeight(row.vehicles)
}


export function sourceLabel(source: TruckingSource): string {
  return source === 'from-logistics' ? 'Logistics' : source === 'from-import-fob' ? 'Import FOB' : source === 'from-export' ? 'Export' : 'Manual'
}


export function getImportConsignmentOptions(): { systemId: string; label: string; grossWeight: number | null; netWeight: number | null }[] {
  try {
    const rows = importsData.getConsignments() ?? []
    return rows.map((r) => {
      const gross = importsData.consignmentGrossWeight(r)
      const net = importsData.consignmentNetWeight(r)
      const wt = gross != null ? ` · ${gross.toLocaleString()} kg` : ' · weight pending'
      return {
        systemId: r.systemId,
        label: `${r.systemId} — ${r.items[0]?.itemName ?? r.requisitionSummary}${wt}`,
        grossWeight: gross,
        netWeight: net,
      }
    })
  } catch {
    return []
  }
}
