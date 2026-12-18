import type {
  ApiLogisticsOrder, ApiLogisticsJob, ApiLogisticsJobItem, ApiLogisticsPackage, ApiLogisticsContainer,
  LogisticsPayload, LogisticsJobPayload, LogisticsPackagePayload, LogisticsContainerPayload,
  ApiPackingListGroup,
} from './logistics'
import type { LogisticsDraft } from '@/features/logisticsStatus/schema'
import type {
  Department, OrderType, PackingStatus, PackageAllocation, RemarkEntry,
  JobKind, DocumentStatuses,
} from '@/features/logisticsStatus/schema'
import { DOCUMENT_ITEMS, documentationStatusOf, hubChargesFor } from '@/features/logisticsStatus/schema'


export interface RfdChangeEvent {
  id: string
  field: string
  previousValue?: string | null
  newValue: string | null
  changedBy: string
  changedAt: string
  jobLabel?: string
}

export interface LogisticsListJobItem {
  id: string
  backendId: number
  itemName: string
  quantity?: number
  netWeight?: number
  unitWeight?: number
}


export interface LogisticsListJob {
  id: string
  backendId: number
  jobNo: string
  componentDetail: string
  quantity?: number
  netWeight?: number
  items: LogisticsListJobItem[]
}


export interface LogisticsListPackage {
  id: string
  backendId: number
  boxWeight?: number

  boxLength?: number
  boxWidth?: number
  boxHeight?: number
  boxNetWeight?: number
  boxGrossWeight?: number

  packageNo?: string

  allocations: PackageAllocation[]

  containerId?: number
}


export interface LogisticsListContainer {
  id: string
  backendId: number
  consignmentId: number
  containerNo?: string
  containerType: string
  packageIds: string[]
}

export type PackingProgress = 'Not started' | 'Partly packed' | 'Fully packed'


export interface PackingOutstandingItem {
  jobNo: string | null
  component: string | null
  itemName: string | null
  quantity: number
  remaining: number
}

export interface LogisticsListRow extends DocumentStatuses {

  id: number

  systemId: string

  packingProgress: PackingProgress
  unallocatedItems: number
  unallocatedJobs: number
  packingOutstanding: PackingOutstandingItem[]

  batchInfo: {
    orderGroupId: number
    isFounding: boolean
    batchSequence: number
    batchesEver: number | null
    moDisplay: string | null
  }
  orderType: OrderType

  orderTypeStated: boolean
  department: Department

  jobKind: JobKind

  shipmentMode: string | null
  customerName: string
  moNo: string
  batchNo: number
  batchLabel?: string
  incoterm: string

  customerNote?: string

  actualRfdDate?: string

  firstRfdDate?: string

  rfdHistory: RfdChangeEvent[]
  colourCode?: string
  packingWorks: string[]
  targetPackingDate?: string
  packingDate?: string
  targetPackingMaterialMfgDate?: string
  actualPackingMaterialMfgDate?: string
  quotedPackingCost?: number
  packingStatus?: PackingStatus
  bankName?: string
  paymentTerm?: string

  missingFields: string[]
  createdBy?: string
  createdById?: number
  createdAt?: string
  originCountry?: string
  originCity?: string
  originProvince?: string
  pol?: string
  pod?: string
  shippingLine?: string
  clearingAgent?: string
  bookingNo?: string
  portInDate?: string
  etdSailingDate?: string
  croArrivalDate?: string
  actualArrivalDate?: string
  transitTimeDays?: number | null
  arrivalDelayDays?: number | null
  hubArrivalDate?: string
  hubStayedDays?: number
  ccDocsDate?: string
  shippingAgent?: string
  cutOffDate?: string
  stuffingLocation?: string
  pickupFrom?: string
  vesselVoyage?: string

  packingCost?: number
  transportationCharges?: number
  containerDetention?: number
  insurance?: number
  truckingLhrToKhi?: number
  fumigationCost?: number
  lashing?: number
  hubCharges?: number
  hubContainerMovement?: number
  customClearanceCharges?: number
  portCharges?: number
  dhlCharges?: number
  seaAirFreight?: number
  quotedSeaFreight?: number
  fobCharges?: number
  loloYardCharges?: number
  dumpAtYard?: number
  dumpingFreight?: number
  weighmentCharges?: number
  loadingUnloadingCharges?: number
  portReturnCharges?: number
  portStorageCharges?: number

  gateOutDate?: string
  effectiveDate?: string
  status: string
  sentToTrucking: boolean

  remarksLog: RemarkEntry[]

  systemRemarks: string

  recordState: string

  isLocked: boolean
  jobs: LogisticsListJob[]
  packages: LogisticsListPackage[]
  containers: LogisticsListContainer[]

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

function jobItemToRow(it: ApiLogisticsJobItem): LogisticsListJobItem {
  return {
    id: `jobitem-${it.id}`,
    backendId: it.id,
    itemName: it.item_name ?? '',
    quantity: num(it.quantity),
    netWeight: num(it.net_weight),
    unitWeight: num(it.unit_weight),
  }
}

function jobToRow(j: ApiLogisticsJob): LogisticsListJob {
  return {
    id: `job-${j.id}`,
    backendId: j.id,
    jobNo: j.job_no ?? '',
    componentDetail: j.component_detail ?? '',
    quantity: j.quantity ?? undefined,
    netWeight: num(j.net_weight),
    items: (j.items ?? []).filter((it) => !it.is_deleted).map(jobItemToRow),
  }
}

function packageToRow(p: ApiLogisticsPackage): LogisticsListPackage {
  return {
    id: `pkg-${p.id}`,
    backendId: p.id,
    boxWeight: num(p.box_weight),
    boxLength: num(p.box_length),
    boxWidth: num(p.box_width),
    boxHeight: num(p.box_height),
    boxNetWeight: num(p.box_net_weight),
    boxGrossWeight: num(p.box_gross_weight),
    packageNo: str(p.package_no),
    allocations: jsonArray<PackageAllocation>(p.allocations),
    containerId: p.container_id ?? undefined,
  }
}

function containerToRow(c: ApiLogisticsContainer): LogisticsListContainer {
  return {
    id: `container-${c.id}`,
    backendId: c.id,
    consignmentId: c.consignment_id,
    containerNo: str(c.container_no),
    containerType: c.container_type ?? '',
    packageIds: [],
  }
}


export function totalListPackageGrossWeight(packages: LogisticsListPackage[]): number {
  return packages.reduce((s, p) => s + (p.boxGrossWeight ?? 0), 0)
}

export function totalListPackageNetWeight(packages: LogisticsListPackage[]): number {
  return packages.reduce((s, p) => s + (p.boxNetWeight ?? 0), 0)
}

export function apiToRow(o: ApiLogisticsOrder): LogisticsListRow {
  const jobs = (o.jobs ?? []).filter((j) => !j.is_deleted).map(jobToRow)
  const packages = (o.packages ?? []).filter((p) => !p.is_deleted).map(packageToRow)
  const containers = (o.containers ?? []).filter((c) => !c.is_deleted).map((c) => {
    const row = containerToRow(c)
    row.packageIds = packages.filter((p) => p.containerId === row.backendId).map((p) => p.id)
    return row
  })

  return {
    id: o.id,
    systemId: o.batch_info.mo_display ?? '—',
    packingProgress: o.packing_progress ?? 'Not started',
    unallocatedItems: o.unallocated_items ?? 0,
    unallocatedJobs: o.unallocated_jobs ?? 0,
    packingOutstanding: (o.packing_outstanding ?? []).map((it) => ({
      jobNo: it.job_no, component: it.component, itemName: it.item_name,
      quantity: it.quantity, remaining: it.remaining,
    })),
    batchInfo: {
      orderGroupId: o.batch_info.order_group_id,
      isFounding: o.batch_info.is_founding,
      batchSequence: o.batch_info.batch_sequence,
      batchesEver: o.batch_info.batches_ever,
      moDisplay: o.batch_info.mo_display,
    },
    orderType: (o.order_type ?? 'Export') as OrderType,
    orderTypeStated: !!o.order_type,
    department: (o.department ?? 'General') as Department,
    jobKind: (o.job_kind ?? 'standard') as JobKind,
    shipmentMode: str(o.shipment_mode) ?? null,
    customerName: o.customer_name ?? '',
    missingFields: o.missing_fields ?? [],
    createdBy: str(o.created_by),
    createdById: o.created_by_id ?? undefined,
    createdAt: str(o.created_at),
    moNo: o.mo_no ?? '',
    batchNo: o.batch_no ?? 1,
    batchLabel: str(o.batch_label),
    incoterm: o.incoterm ?? '',
    customerNote: str(o.customer_note),
    actualRfdDate: str(o.actual_rfd_date),
    firstRfdDate: str(o.first_rfd_date),
    rfdHistory: jsonArray<RfdChangeEvent>(o.rfd_history),
    colourCode: str(o.colour_code),
    packingWorks: jsonArray<string>(o.packing_works),
    targetPackingDate: str(o.target_packing_date),
    packingDate: str(o.packing_date),
    targetPackingMaterialMfgDate: str(o.target_packing_material_mfg_date),
    actualPackingMaterialMfgDate: str(o.actual_packing_material_mfg_date),
    quotedPackingCost: num(o.quoted_packing_cost),
    packingStatus: (str(o.packing_status) ?? undefined) as PackingStatus | undefined,
    bankName: str(o.bank_name),
    paymentTerm: str(o.payment_term),
    ...(Object.fromEntries(
      DOCUMENT_ITEMS.map((d) => [d.key, documentationStatusOf(o[d.api])]),
    ) as DocumentStatuses),
    originCountry: str(o.origin_country),
    originCity: str(o.origin_city),
    originProvince: str(o.origin_province),

    pol: str(o.pol),
    pod: str(o.pod),
    shippingLine: str(o.shipping_line),
    clearingAgent: str(o.clearing_agent),
    bookingNo: str(o.booking_no),
    portInDate: str(o.port_in_date),
    etdSailingDate: str(o.etd_sailing_date),
    croArrivalDate: str(o.cro_arrival_date),
    actualArrivalDate: str(o.actual_arrival_date),
    transitTimeDays: o.transit_time_days,
    arrivalDelayDays: o.arrival_delay_days,
    hubArrivalDate: str(o.hub_arrival_date),
    hubStayedDays: num(o.hub_stayed_days),
    ccDocsDate: str(o.cc_docs_date),
    shippingAgent: str(o.shipping_agent),
    cutOffDate: str(o.cut_off_date),
    stuffingLocation: str(o.stuffing_location),
    pickupFrom: str(o.pickup_from),
    vesselVoyage: str(o.vessel_voyage),

    packingCost: num(o.packing_cost),
    transportationCharges: num(o.transportation_charges),
    containerDetention: num(o.container_detention),
    insurance: num(o.insurance),
    truckingLhrToKhi: num(o.trucking_lhr_to_khi),
    fumigationCost: num(o.fumigation_cost),
    lashing: num(o.lashing),
    hubCharges: num(o.hub_charges),
    hubContainerMovement: num(o.hub_container_movement),
    customClearanceCharges: num(o.custom_clearance_charges),
    portCharges: num(o.port_charges),
    dhlCharges: num(o.dhl_charges),
    seaAirFreight: num(o.sea_air_freight),
    quotedSeaFreight: num(o.quoted_sea_freight),
    fobCharges: num(o.fob_charges),
    loloYardCharges: num(o.lolo_yard_charges),
    dumpAtYard: num(o.dump_at_yard),
    dumpingFreight: num(o.dumping_freight),
    weighmentCharges: num(o.weighment_charges),
    loadingUnloadingCharges: num(o.loading_unloading_charges),
    portReturnCharges: num(o.port_return_charges),
    portStorageCharges: num(o.port_storage_charges),

    gateOutDate: str(o.gate_out_date),
    effectiveDate: str(o.effective_date),
    status: o.current_status ?? '',
    sentToTrucking: !!o.sent_to_trucking,
    remarksLog: jsonArray<RemarkEntry>(o.remarks_log),
    systemRemarks: o.system_remarks ?? '',
    recordState: o.record_state,
    isLocked: !!o.is_locked,
    isDeleted: !!o.is_deleted,
    jobs,
    packages,
    containers,
  }
}

/* ======================================================================
 * WIZARD MAPPING — draft <-> payload
 *
 * CHILD-ROW IDENTITY. The wizard identifies jobs/items/packages/containers by
 * a STRING id, and a package's `allocations` reference items by that string.
 * The backend has no column for it — it stores allocations verbatim as JSON
 * and assigns its own integer ids. So the string id is DERIVED from the
 * backend id (`job-42`, `jobitem-42`) and is therefore stable across reloads:
 * an allocation written today still resolves tomorrow.
 *
 * A row the user just added has no backend id yet, so it carries a uuid
 * (`job-<uuid>`) until the first save. `remapNewChildIds` rewrites those —
 * and any allocation pointing at them — to the derived form once the backend
 * has assigned real ids. Without that step, an allocation made against a
 * brand-new item would dangle the moment the page reloaded.
 * ====================================================================== */


function backendIdOf(clientId: string | undefined): number | undefined {
  const m = /^(?:job|jobitem|pkg|container)-(\d+)$/.exec(clientId ?? '')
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

export function draftToPayload(draft: LogisticsDraft): LogisticsPayload {
  const jobs: LogisticsJobPayload[] = (draft.jobs ?? []).map((j) => ({
    id: backendIdOf(j.id) ?? null,
    job_no: outStr(j.jobNo),
    component_detail: outStr(j.componentDetail),
    items: (j.items ?? []).map((it) => ({
      id: backendIdOf(it.id) ?? null,
      item_name: outStr(it.itemName),
      quantity: outNum(it.quantity),
      net_weight: outNum(it.netWeight),
    })),
  }))

  const packages: LogisticsPackagePayload[] = (draft.packages ?? []).map((p) => ({
    id: backendIdOf(p.id) ?? null,
    box_weight: outNum(p.boxWeight),
    box_length: outNum(p.boxLength),
    box_width: outNum(p.boxWidth),
    box_height: outNum(p.boxHeight),
    allocations: p.allocations ?? [],
  }))

  const containers: LogisticsContainerPayload[] = (draft.containers ?? []).map((c) => ({
    id: backendIdOf(c.id) ?? null,
    container_no: outStr(c.containerNo),
    container_type: outStr(c.containerType),
    package_ids: (c.packageIds ?? [])
      .map((pid) => backendIdOf(pid))
      .filter((n): n is number => n != null),
  }))

  return {
    order_type: outStr(draft.orderType),
    department: outStr(draft.department),
    job_kind: outStr(draft.jobKind),
    shipment_mode: outStr(draft.shipmentMode),
    origin_country: outStr(draft.originCountry),
    origin_city: outStr(draft.originCity),
    origin_province: outStr(draft.originProvince),
    customer_name: outStr(draft.customerName),
    mo_no: outStr(draft.moNo),
    batch_label: outStr(draft.batchLabel),
    incoterm: outStr(draft.incoterm),
    customer_note: outStr(draft.customerNote),
    actual_rfd_date: outStr(draft.actualRfdDate),
    first_rfd_date: outStr(draft.firstRfdDate),

    colour_code: outStr(draft.colourCode),
    packing_works: (draft.packingWorks ?? []).filter((w) => !!w),
    target_packing_date: outStr(draft.targetPackingDate),
    packing_date: outStr(draft.packingDate),
    target_packing_material_mfg_date: outStr(draft.targetPackingMaterialMfgDate),
    actual_packing_material_mfg_date: outStr(draft.actualPackingMaterialMfgDate),
    quoted_packing_cost: outNum(draft.quotedPackingCost),
    packing_status: outStr(draft.packingStatus),

    bank_name: outStr(draft.bankName),
    payment_term: outStr(draft.paymentTerm),
    ...Object.fromEntries(DOCUMENT_ITEMS.map((d) => [d.api, draft[d.key] ?? 'Pending'])),

    pol: outStr(draft.pol),
    pod: outStr(draft.pod),
    shipping_line: outStr(draft.shippingLine),
    clearing_agent: outStr(draft.clearingAgent),
    booking_no: outStr(draft.bookingNo),
    port_in_date: outStr(draft.portInDate),
    etd_sailing_date: outStr(draft.etdSailingDate),
    cro_arrival_date: outStr(draft.croArrivalDate),
    actual_arrival_date: outStr(draft.actualArrivalDate),
    hub_arrival_date: outStr(draft.hubArrivalDate),
    hub_stayed_days: outNum(draft.hubStayedDays),
    cc_docs_date: outStr(draft.ccDocsDate),
    shipping_agent: outStr(draft.shippingAgent),
    cut_off_date: outStr(draft.cutOffDate),
    stuffing_location: outStr(draft.stuffingLocation),
    pickup_from: outStr(draft.pickupFrom),
    vessel_voyage: outStr(draft.vesselVoyage),

    packing_cost: outNum(draft.packingCost),
    transportation_charges: outNum(draft.transportationCharges),
    container_detention: outNum(draft.containerDetention),
    insurance: outNum(draft.insurance),
    trucking_lhr_to_khi: outNum(draft.truckingLhrToKhi),
    fumigation_cost: outNum(draft.fumigationCost),
    lashing: outNum(draft.lashing),
    hub_charges: draft.orderType === 'Local'
      ? outNum(draft.hubCharges)
      : hubChargesFor(draft.packages ?? [], (draft.jobs ?? []).flatMap((j) => j.items)),
    hub_container_movement: outNum(draft.hubContainerMovement),
    custom_clearance_charges: outNum(draft.customClearanceCharges),
    port_charges: outNum(draft.portCharges),
    dhl_charges: outNum(draft.dhlCharges),
    sea_air_freight: outNum(draft.seaAirFreight),
    quoted_sea_freight: outNum(draft.quotedSeaFreight),
    fob_charges: outNum(draft.fobCharges),
    lolo_yard_charges: outNum(draft.loloYardCharges),
    dump_at_yard: outNum(draft.dumpAtYard),
    dumping_freight: outNum(draft.dumpingFreight),
    weighment_charges: outNum(draft.weighmentCharges),
    loading_unloading_charges: outNum(draft.loadingUnloadingCharges),
    port_return_charges: outNum(draft.portReturnCharges),
    port_storage_charges: outNum(draft.portStorageCharges),

    current_status: outStr(draft.status),
    gate_out_date: outStr(draft.gateOutDate),
    sent_to_trucking: !!draft.sentToTrucking,
    remarks_log: draft.remarksLog ?? [],

    jobs,
    packages,
    containers,
  }
}


export function apiToDraft(o: ApiLogisticsOrder): LogisticsDraft {
  const row = apiToRow(o)
  return {
    orderType: row.orderType,
    department: row.department,
    shipmentMode: (row.shipmentMode ?? 'Regular') as LogisticsDraft['shipmentMode'],
    jobKind: row.jobKind,
    originCountry: row.originCountry ?? '',
    originCity: row.originCity ?? '',
    originProvince: row.originProvince ?? '',
    customerName: row.customerName,
    moNo: row.moNo,
    batchNo: row.batchNo,
    batchLabel: row.batchLabel ?? '',
    incoterm: row.incoterm as LogisticsDraft['incoterm'],
    customerNote: row.customerNote ?? '',
    actualRfdDate: row.actualRfdDate ?? '',
    firstRfdDate: row.firstRfdDate ?? '',
    importedFromExcel: false,

    jobs: row.jobs.map((j) => ({
      id: j.id,
      jobNo: j.jobNo,
      componentDetail: j.componentDetail,
      items: j.items.map((it) => ({
        id: it.id,
        itemName: it.itemName,
        quantity: it.quantity,
        netWeight: it.netWeight,
      })),
    })),
    colourCode: row.colourCode ?? '',
    packingWorks: row.packingWorks,
    targetPackingDate: row.targetPackingDate ?? '',
    packingDate: row.packingDate ?? '',
    targetPackingMaterialMfgDate: row.targetPackingMaterialMfgDate ?? '',
    actualPackingMaterialMfgDate: row.actualPackingMaterialMfgDate ?? '',
    quotedPackingCost: row.quotedPackingCost,
    packingStatus: row.packingStatus ?? '',
    bankName: row.bankName ?? '',
    paymentTerm: row.paymentTerm ?? '',
    ...(Object.fromEntries(DOCUMENT_ITEMS.map((d) => [d.key, row[d.key]])) as DocumentStatuses),
    packages: row.packages.map((p) => ({
      id: p.id,
      boxWeight: p.boxWeight,
      boxLength: p.boxLength,
      boxWidth: p.boxWidth,
      boxHeight: p.boxHeight,
      allocations: p.allocations,
    })),
    containers: row.containers.map((c) => ({
      id: c.id,
      containerNo: c.containerNo ?? '',
      containerType: c.containerType,
      packageIds: c.packageIds,
    })),

    pol: row.pol ?? '',
    pod: row.pod ?? '',
    shippingLine: row.shippingLine ?? '',
    clearingAgent: row.clearingAgent ?? '',
    bookingNo: row.bookingNo ?? '',
    portInDate: row.portInDate ?? '',
    etdSailingDate: row.etdSailingDate ?? '',
    croArrivalDate: row.croArrivalDate ?? '',
    actualArrivalDate: row.actualArrivalDate ?? '',
    hubArrivalDate: row.hubArrivalDate ?? '',
    hubStayedDays: row.hubStayedDays,
    ccDocsDate: row.ccDocsDate ?? '',
    shippingAgent: row.shippingAgent ?? '',
    cutOffDate: row.cutOffDate ?? '',
    stuffingLocation: row.stuffingLocation ?? '',
    pickupFrom: row.pickupFrom ?? '',
    vesselVoyage: row.vesselVoyage ?? '',

    packingCost: row.packingCost,
    transportationCharges: row.transportationCharges,
    containerDetention: row.containerDetention,
    insurance: row.insurance,
    truckingLhrToKhi: row.truckingLhrToKhi,
    fumigationCost: row.fumigationCost,
    lashing: row.lashing,
    hubCharges: row.hubCharges,
    hubContainerMovement: row.hubContainerMovement,
    customClearanceCharges: row.customClearanceCharges,
    portCharges: row.portCharges,
    dhlCharges: row.dhlCharges,
    seaAirFreight: row.seaAirFreight,
    quotedSeaFreight: row.quotedSeaFreight,
    fobCharges: row.fobCharges,
    loloYardCharges: row.loloYardCharges,
    dumpAtYard: row.dumpAtYard,
    dumpingFreight: row.dumpingFreight,
    weighmentCharges: row.weighmentCharges,
    loadingUnloadingCharges: row.loadingUnloadingCharges,
    portReturnCharges: row.portReturnCharges,
    portStorageCharges: row.portStorageCharges,

    status: row.status,
    remarksLog: row.remarksLog,
    systemRemarks: row.systemRemarks,
    gateOutDate: row.gateOutDate ?? '',
    sentToTrucking: row.sentToTrucking,
  } as LogisticsDraft
}


export function remapNewChildIds(draft: LogisticsDraft, saved: ApiLogisticsOrder): LogisticsDraft {
  const remap = new Map<string, string>()

  function pair(
    drafted: { id: string }[] | undefined,
    responded: { id: number }[] | undefined,
    prefix: 'job' | 'jobitem' | 'pkg' | 'container',
  ) {
    const rows = drafted ?? []
    const known = new Set(rows.map((r) => backendIdOf(r.id)).filter((n): n is number => n != null))
    const spare = (responded ?? []).filter((r) => !known.has(r.id))
    let i = 0
    for (const r of rows) {
      if (backendIdOf(r.id) != null) continue
      const match = spare[i++]
      if (match) remap.set(r.id, `${prefix}-${match.id}`)
    }
  }

  const savedJobs = (saved.jobs ?? []).filter((j) => !j.is_deleted)
  pair(draft.jobs, savedJobs, 'job')

  const draftJobs = draft.jobs ?? []
  const claimedSavedJobIds = new Set(
    draftJobs.map((j) => backendIdOf(j.id)).filter((n): n is number => n != null),
  )
  const spareSavedJobs = savedJobs.filter((j) => !claimedSavedJobIds.has(j.id))
  let spareJobIndex = 0

  for (const draftJob of draftJobs) {
    const existingId = backendIdOf(draftJob.id)
    const savedJob = existingId != null
      ? savedJobs.find((j) => j.id === existingId)
      : spareSavedJobs[spareJobIndex++]
    if (!savedJob) continue
    pair(draftJob.items, savedJob.items?.filter((r) => !r.is_deleted), 'jobitem')
  }

  pair(draft.packages, saved.packages?.filter((r) => !r.is_deleted), 'pkg')
  pair(draft.containers, saved.containers?.filter((r) => !r.is_deleted), 'container')

  if (remap.size === 0) return draft

  return {
    ...draft,
    jobs: draftJobs.map((j) => ({
      ...j,
      id: remap.get(j.id) ?? j.id,
      items: (j.items ?? []).map((it) => ({ ...it, id: remap.get(it.id) ?? it.id })),
    })),
    containers: (draft.containers ?? []).map((c) => ({ ...c, id: remap.get(c.id) ?? c.id })),
    packages: (draft.packages ?? []).map((p) => ({
      ...p,
      id: remap.get(p.id) ?? p.id,
      allocations: (p.allocations ?? []).map((a) => ({
        ...a,
        itemId: remap.get(a.itemId) ?? a.itemId,
      })),
    })),
  }
}

/* ------------------------------------------------------ Packing List tab */

export interface PackingListItem {
  jobNo: string | null
  componentDetail: string | null
  itemName: string | null
  quantity: number
}

export interface PackingListPackage {
  packageId: number
  packageNo: string | null
  orderId: number
  orderLabel: string
  boxWeight: number | null
  boxLength: number | null
  boxWidth: number | null
  boxHeight: number | null
  netWeight: number | null
  grossWeight: number | null
  items: PackingListItem[]
}


export interface PackingListGroup {
  key: string
  moNo: string | null
  noMoLabel: string | null
  totalPackages: number
  totalWeightKg: number
  packagesWithWeight: number

  colourCode: string | null
  packingWorks: string[]
  firstRfdDate: string | null
  actualRfdDate: string | null
  targetPackingDate: string | null
  packingDate: string | null
  packingDelayDays: number | null
  packingMaterialMfgDelayDays: number | null
  targetPackingMaterialMfgDate: string | null
  actualPackingMaterialMfgDate: string | null
  packingStatus: string | null
  quotedPackingCost: number | null
  actualPackingCost: number | null
  savings: number | null
  packages: PackingListPackage[]
}

export function apiToPackingListGroup(g: ApiPackingListGroup): PackingListGroup {
  return {
    key: g.key,
    moNo: g.mo_no,
    noMoLabel: g.no_mo_label,
    totalPackages: g.total_packages,
    totalWeightKg: g.total_weight_kg,
    packagesWithWeight: g.packages_with_weight,
    colourCode: g.colour_code,
    packingWorks: g.packing_works ?? [],
    firstRfdDate: g.first_rfd_date,
    actualRfdDate: g.actual_rfd_date,
    targetPackingDate: g.target_packing_date,
    packingDate: g.packing_date,
    packingDelayDays: g.packing_delay_days,
    packingMaterialMfgDelayDays: g.packing_material_mfg_delay_days,
    targetPackingMaterialMfgDate: g.target_packing_material_mfg_date,
    actualPackingMaterialMfgDate: g.actual_packing_material_mfg_date,
    packingStatus: g.packing_status,
    quotedPackingCost: g.quoted_packing_cost,
    actualPackingCost: g.actual_packing_cost,
    savings: g.savings,
    packages: g.packages.map((p) => ({
      packageId: p.package_id,
      packageNo: p.package_no,
      orderId: p.order_id,
      orderLabel: p.order_label,
      boxWeight: p.box_weight,
      boxLength: p.box_length,
      boxWidth: p.box_width,
      boxHeight: p.box_height,
      netWeight: p.net_weight,
      grossWeight: p.gross_weight,
      items: p.items.map((it) => ({
        jobNo: it.job_no,
        componentDetail: it.component_detail,
        itemName: it.item_name,
        quantity: it.quantity,
      })),
    })),
  }
}
