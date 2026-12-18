import type {
  ApiTruckingJob, ApiTruckingVehicle, ApiTruckingItem, ApiSnapshotLine,
  TruckingPayload, TruckingVehiclePayload,
} from './trucking'
import type {
  VehicleTrackingStatus, VehiclePackageRef, VehicleImportRef, TruckingDraft, TruckingItem,
  TakenSourceSnapshot,
} from '@/features/truckingStatus/schema'
import { emptyTruckItem } from '@/features/truckingStatus/schema'

export interface TruckingListVehicle {
  id: string
  backendId: number
  vehicleNumber?: string
  vehicleType?: string
  noOfPackages?: number
  driverPhone?: string
  containers: { containerNo?: string; containerType?: string }[]
  grossWeight?: number
  containerNo?: string
  containerType?: string
  trackingStatus?: VehicleTrackingStatus

  routePickups: string[]
  routeDestinations: string[]
  otherJobsPackages?: number
  otherJobsNetWeight?: number
  otherJobsGrossWeight?: number

  quotedFreight?: number
  actualFreight?: number

  packageRefs: VehiclePackageRef[]
  importConsignmentRefs: VehicleImportRef[]
  itemAllocations: { itemId: string; quantity?: number; weight?: number }[]
}

export interface TruckingListRow {

  id: number

  systemId: string

  movementType: string

  source: string
  sourceRef?: string
  takenAt?: string

  executionDate?: string
  transporterName?: string
  shiftingType?: string

  items: { itemRef?: string; itemDetails?: string; quantity?: number; uom?: string; pickup?: string; destination?: string; referenceNo?: string }[]
  itemDetails?: string
  pickup?: string
  destination?: string
  pickups: string[]
  destinations: string[]
  sources: { source: string; sourceRef: string; packages?: number }[]

  takenSnapshot: TakenSourceSnapshot[]
  referenceNo?: string

  quotedFreight?: number
  actualFreight?: number
  paymentTerm?: string
  invoices?: ApiTruckingJob['invoices']
  invoiceTotals?: ApiTruckingJob['invoice_totals']
  billBuiltyStatus?: string
  ledgerEntryStatus?: string
  billClearanceStatus?: string
  billing?: { done: number; total: number; outstanding: string[]; other: Record<string, string>; recorded: boolean }
  detention?: number

  dispatchNoteDate?: string
  etaWorks?: string
  transitDays?: number
  remarks?: string

  systemRemarks?: string

  recordState: string

  isLocked: boolean
  missingFields: string[]
  createdBy?: string
  createdById?: number
  createdAt?: string

  vehicles: TruckingListVehicle[]

  isDeleted: boolean
}


function num(v: string | number | null | undefined): number | undefined {
  if (v === null || v === undefined || v === '') return undefined
  const n = typeof v === 'number' ? v : Number(v)
  return Number.isFinite(n) ? n : undefined
}


function str(v: string | null | undefined): string | undefined {
  const t = v?.trim()
  return t ? t : undefined
}


function jsonArray<T>(v: unknown): T[] {
  return Array.isArray(v) ? (v as T[]) : []
}


export function snapshotToDraft(v: unknown): TakenSourceSnapshot[] {
  return jsonArray<ApiSnapshotLine>(v).map((s) => ({
    sourcePackageId: str(s.source_package_id),
    sourceItemId: str(s.source_item_id),
    uom: str(s.uom),
    label: str(s.label) ?? '',
    itemDetails: str(s.item_details),
    quantity: num(s.quantity),
    weight: num(s.weight),
    contents: (s.contents ?? []).map((c) => ({
      itemName: c.item_name ?? undefined,
      quantity: c.quantity ?? undefined,
    })),
    netWeight: num(s.net_weight),
    grossWeight: num(s.gross_weight),
    length: num(s.length),
    width: num(s.width),
    height: num(s.height),
  }))
}

function vehicleToRow(v: ApiTruckingVehicle): TruckingListVehicle {
  return {
    id: `vehicle-${v.id}`,
    backendId: v.id,
    vehicleNumber: str(v.vehicle_number),
    vehicleType: str(v.vehicle_type),
    noOfPackages: v.no_of_packages ?? undefined,
    driverPhone: str(v.driver_phone),
    grossWeight: num(v.gross_weight),
    containers: jsonArray<{ container_no?: string | null; container_type?: string | null }>(
      v.containers,
    ).map((c) => ({
      containerNo: c.container_no ?? undefined,
      containerType: c.container_type ?? undefined,
    })),
    containerNo: str(v.container_no),
    containerType: str(v.container_type),
    trackingStatus: (str(v.tracking_status) as VehicleTrackingStatus) ?? undefined,
    routePickups: v.route_pickups ?? [],
    routeDestinations: v.route_destinations ?? [],
    otherJobsPackages: v.other_jobs_packages ?? undefined,
    otherJobsGrossWeight: num(v.other_jobs_gross_weight),
    quotedFreight: num(v.quoted_freight),
    actualFreight: num(v.actual_freight),
    packageRefs: jsonArray<{ package_id?: string | null }>(v.package_refs)
      .map((r) => ({ packageId: r.package_id ?? '' }))
      .filter((r) => r.packageId),
    importConsignmentRefs: jsonArray<{ consignment_id?: string | null; gross_weight?: number | null; label?: string | null }>(
      v.import_consignment_refs,
    ).map((r) => ({
      consignmentId: r.consignment_id ?? '',
      grossWeight: r.gross_weight ?? undefined,
      label: r.label ?? undefined,
    })).filter((r) => r.consignmentId),
    itemAllocations: jsonArray<{ item_id?: string; quantity?: number | null; weight?: number | null }>(
      v.item_allocations,
    ).map((a) => ({
      itemId: a.item_id ?? '',
      quantity: a.quantity ?? undefined,
      weight: a.weight ?? undefined,
    })),
  }
}

export function apiToRow(j: ApiTruckingJob): TruckingListRow {
  const vehicles = (j.vehicles ?? []).filter((v) => !v.is_deleted).map(vehicleToRow)

  return {
    id: j.id,
    systemId: str(j.reference_no) ?? '—',

    movementType: j.movement_type ?? '',
    source: j.source ?? 'manual',
    sourceRef: str(j.source_ref),
    takenAt: str(j.taken_at),

    executionDate: str(j.execution_date),
    transporterName: str(j.transporter_name),
    shiftingType: str(j.shifting_type),
    items: jsonArray<ApiTruckingItem>(j.items).map((it) => ({
      itemRef: str(it.item_ref),
      itemDetails: str(it.item_details),
      quantity: num(it.quantity),
      uom: str(it.uom),
      pickup: str(it.pickup),
      destination: str(it.destination),
      referenceNo: str(it.reference_no),
    })),
    itemDetails: str(j.item_details),
    pickup: str(j.pickup),
    destination: str(j.destination),
    pickups: jsonArray<string>(j.pickups),
    destinations: jsonArray<string>(j.destinations),
    sources: (j.sources ?? [])
      .filter((x) => x.source && x.source_ref)
      .map((x) => ({
        source: x.source!, sourceRef: x.source_ref!,
        sourceLabel: x.source_label ?? undefined, packages: x.packages,
      })),
    takenSnapshot: snapshotToDraft(j.taken_snapshot),
    referenceNo: str(j.reference_no),

    quotedFreight: num(j.quoted_freight),
    actualFreight: num(j.actual_freight),
    paymentTerm: str(j.payment_term),
    invoices: j.invoices,
    invoiceTotals: j.invoice_totals,
    billBuiltyStatus: str(j.bill_builty_status),
    ledgerEntryStatus: str(j.ledger_entry_status),
    billClearanceStatus: str(j.bill_clearance_status),
    billing: j.billing,
    detention: num(j.detention),

    dispatchNoteDate: str(j.dispatch_note_date),
    etaWorks: str(j.eta_works),
    transitDays: num(j.transit_days),
    remarks: str(j.remarks),
    systemRemarks: str(j.system_remarks),

    recordState: j.record_state,
    isLocked: !!j.is_locked,
    isDeleted: !!j.is_deleted,
    missingFields: j.missing_fields ?? [],
    createdBy: str(j.created_by),
    createdById: j.created_by_id ?? undefined,
    createdAt: str(j.created_at),

    vehicles,
  }
}


export function sourceLabel(source: string): string {
  if (source === 'from-logistics') return 'Logistics'
  if (source === 'from-import-fob') return 'Import FOB'
  return 'Manual'
}

/* ======================================================================
 * WIZARD MAPPING — draft <-> payload
 *
 * Vehicle ids follow the same rule as logistics' child rows: DERIVED from the
 * backend id (`vehicle-42`), so they are stable across reloads. A vehicle the
 * user just added carries a uuid until the first save; `remapNewVehicleIds`
 * adopts the real id afterwards, so the NEXT save updates that row instead of
 * inserting a duplicate.
 * ====================================================================== */


function backendIdOf(clientId: string | undefined): number | undefined {
  const m = /^vehicle-(\d+)$/.exec(clientId ?? '')
  return m ? Number(m[1]) : undefined
}


function outNum(v: unknown): number | undefined {
  if (v === '' || v === null || v === undefined) return undefined
  const n = typeof v === 'number' ? v : Number(v)
  return Number.isFinite(n) ? n : undefined
}

function outStr(v: unknown): string | undefined {
  if (typeof v !== 'string') return undefined
  const t = v.trim()
  return t ? t : undefined
}

export function draftToPayload(draft: TruckingDraft): TruckingPayload {
  const vehicles: TruckingVehiclePayload[] = (draft.vehicles ?? []).map((v) => ({
    id: backendIdOf(v.id) ?? null,
    vehicle_number: outStr(v.vehicleNumber),
    vehicle_type: outStr(v.vehicleType),
    no_of_packages: outNum(v.noOfPackages),
    driver_phone: outStr(v.driverPhone),
    gross_weight: outNum(v.grossWeight),
    containers: (v.containers ?? []).map((c) => ({
      container_no: c.containerNo || null,
      container_type: c.containerType || null,
    })),
    container_no: outStr(v.containerNo),
    container_type: outStr(v.containerType),
    tracking_status: outStr(v.trackingStatus),
    quoted_freight: outNum(v.quotedFreight),
    actual_freight: outNum(v.actualFreight),
    package_refs: (v.packageRefs ?? []).map((r) => ({ package_id: r.packageId })),
    import_consignment_refs: (v.importConsignmentRefs ?? []).map((r) => ({
      consignment_id: r.consignmentId,
    })),
    item_allocations: (v.itemAllocations ?? []).map((a) => ({
      item_id: a.itemId, quantity: a.quantity ?? null, weight: a.weight ?? null,
    })),
  }))

  const items = (draft.items ?? []).map((it) => ({
    item_ref: it.id,
    item_details: outStr(it.itemDetails),
    quantity: outNum(it.quantity),
    uom: outStr(it.uom),
    pickup: outStr(it.pickup),
    destination: outStr(it.destination),
    reference_no: outStr(it.referenceNo),
  }))
  const firstItem = draft.items?.[0]

  return {
    movement_type: outStr(draft.movementType),
    source: outStr(draft.source),
    source_ref: outStr(draft.sourceRef),

    execution_date: outStr(draft.executionDate),
    transporter_name: outStr(draft.transporterName),
    shifting_type: outStr(draft.shiftingType),
    items,
    item_details: outStr(firstItem?.itemDetails ?? draft.itemDetails),
    pickups: draft.pickups ?? [],
    destinations: draft.destinations ?? [],
    sources: (draft.sources ?? []).map((x) => ({
      source: x.source, source_ref: x.sourceRef,
    })),
    reference_no: outStr(draft.referenceNo),

    quoted_freight: outNum(draft.quotedFreight),
    actual_freight: outNum(draft.actualFreight),
    payment_term: outStr(draft.paymentTerm),
    invoices: (draft.invoices ?? []).map((i) => ({
      id: i.id,
      invoice_no: outStr(i.invoiceNo),
      bill_generation_date: outStr(i.billGenerationDate),
      bill_submission: outStr(i.billSubmission),
      payment_date: outStr(i.paymentDate),
      payment_by: outStr(i.paymentBy),
      amount: outNum(i.amount),
      payment_status: outStr(i.paymentStatus),
      vehicle_ids: i.vehicleIds ?? [],
    })),
    bill_builty_status: outStr(draft.billBuiltyStatus),
    ledger_entry_status: outStr(draft.ledgerEntryStatus),
    bill_clearance_status: outStr(draft.billClearanceStatus),
    detention: outNum(draft.detention),

    dispatch_note_date: outStr(draft.dispatchNoteDate),
    eta_works: outStr(draft.etaWorks),
    transit_days: outNum(draft.transitDays),
    remarks: outStr(draft.remarks),

    vehicles,
  }
}


export function apiToDraft(j: ApiTruckingJob): TruckingDraft {
  const row = apiToRow(j)
  return {
    movementType: row.movementType as TruckingDraft['movementType'],
    source: row.source as TruckingDraft['source'],
    sourceRef: row.sourceRef,
    takenAt: row.takenAt,
    takenSnapshot: snapshotToDraft(j.taken_snapshot),

    executionDate: row.executionDate ?? '',
    transporterName: row.transporterName ?? '',
    shiftingType: (row.shiftingType ?? 'Regular') as TruckingDraft['shiftingType'],
    items: row.items.length
      ? row.items.map((it): TruckingItem => ({
          ...emptyTruckItem(),
          ...(it.itemRef ? { id: it.itemRef } : {}),
          itemDetails: it.itemDetails ?? '',
          quantity: it.quantity,
          uom: it.uom ?? '',
          pickup: it.pickup ?? '',
          destination: it.destination ?? '',
          referenceNo: it.referenceNo ?? '',
        }))
      : [{
          ...emptyTruckItem(),
          itemDetails: row.itemDetails ?? '',
          pickup: row.pickup ?? '',
          destination: row.destination ?? '',
          referenceNo: row.referenceNo ?? '',
        }],
    itemDetails: row.itemDetails ?? '',
    pickup: row.pickup ?? '',
    destination: row.destination ?? '',
    pickups: row.pickups ?? [],
    destinations: row.destinations ?? [],
    sources: row.sources ?? [],
    referenceNo: row.referenceNo ?? '',

    vehicles: row.vehicles.map((v) => ({
      id: v.id,
      vehicleNumber: v.vehicleNumber ?? '',
      vehicleType: v.vehicleType ?? '',
      noOfPackages: v.noOfPackages,
      driverPhone: v.driverPhone ?? '',
      grossWeight: v.grossWeight,
      containers: v.containers ?? [],
      containerNo: v.containerNo ?? '',
      containerType: v.containerType ?? '',
      trackingStatus: v.trackingStatus,
      quotedFreight: v.quotedFreight,
      actualFreight: v.actualFreight,
      otherJobsPackages: v.otherJobsPackages,
      otherJobsNetWeight: v.otherJobsNetWeight,
      otherJobsGrossWeight: v.otherJobsGrossWeight,
      packageRefs: v.packageRefs,
      importConsignmentRefs: v.importConsignmentRefs,
      itemAllocations: v.itemAllocations ?? [],
    })),

    quotedFreight: row.quotedFreight,
    actualFreight: row.actualFreight,
    paymentTerm: (row.paymentTerm ?? 'Customer to pay') as TruckingDraft['paymentTerm'],
    invoices: (row.invoices ?? []).map((i) => ({
      id: i.id,
      invoiceNo: i.invoice_no ?? undefined,
      billGenerationDate: i.bill_generation_date ?? undefined,
      billSubmission: i.bill_submission ?? undefined,
      paymentDate: i.payment_date ?? undefined,
      paymentBy: i.payment_by ?? undefined,
      amount: i.amount == null ? undefined : Number(i.amount),
      paymentStatus: (i.payment_status ?? undefined) as 'Paid' | 'Un-Paid' | 'Direct' | undefined,
      vehicleIds: i.vehicle_ids ?? [],
    })),
    billBuiltyStatus: row.billBuiltyStatus,
    ledgerEntryStatus: row.ledgerEntryStatus,
    billClearanceStatus: row.billClearanceStatus,
    detention: row.detention,

    dispatchNoteDate: row.dispatchNoteDate ?? '',
    etaWorks: row.etaWorks ?? '',
    transitDays: row.transitDays,
    remarks: row.remarks ?? '',
    systemRemarks: row.systemRemarks ?? '',
  } as TruckingDraft
}


export function remapNewVehicleIds(draft: TruckingDraft, saved: ApiTruckingJob): TruckingDraft {
  const rows = draft.vehicles ?? []
  const known = new Set(rows.map((v) => backendIdOf(v.id)).filter((n): n is number => n != null))
  const spare = (saved.vehicles ?? []).filter((v) => !v.is_deleted && !known.has(v.id))

  let i = 0
  let changed = false
  const next = rows.map((v) => {
    if (backendIdOf(v.id) != null) return v
    const match = spare[i++]
    if (!match) return v
    changed = true
    return { ...v, id: `vehicle-${match.id}` }
  })

  return changed ? { ...draft, vehicles: next } : draft
}
