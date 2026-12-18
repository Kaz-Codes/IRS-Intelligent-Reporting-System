import { apiFetch, apiFetchBlob } from './client'
import type { DocumentApiKey } from '@/features/logisticsStatus/schema'
import { invalidateLogisticsDashboards } from './dashboardInvalidation'

export interface ApiLogisticsJobItem {
  id: number
  job_id: number
  item_name: string | null
  quantity: string | number | null
  net_weight: string | number | null
  unit_weight: string | number | null
  is_deleted: boolean
}


export interface ApiLogisticsJob {
  id: number

  order_group_id: number
  job_no: string | null
  component_detail: string | null
  quantity: number | null
  net_weight: string | number | null
  is_deleted: boolean
  items: ApiLogisticsJobItem[]
}


export interface ApiLogisticsPackage {
  id: number
  consignment_id: number
  box_weight: string | number | null

  box_length: string | number | null
  box_width: string | number | null
  box_height: string | number | null
  box_net_weight: string | number | null
  box_gross_weight: string | number | null

  package_no: string | null

  allocations: unknown
  is_deleted: boolean

  container_id: number | null
}


export interface ApiLogisticsContainer {
  id: number
  consignment_id: number
  container_no: string | null
  container_type: string | null
  is_deleted: boolean
}


export interface LogisticsBatchInfo {
  order_group_id: number
  is_founding: boolean

  batch_sequence: number

  batches_ever: number | null

  mo_display: string | null
}

export interface ApiLogisticsOrder extends Record<DocumentApiKey, string | null> {
  id: number
  order_type: string | null
  department: string | null

  job_kind: string

  shipment_mode: string | null
  origin_country: string | null
  origin_city: string | null
  origin_province: string | null

  mill: string | null

  total_packages: number | null

  packing_progress: 'Not started' | 'Partly packed' | 'Fully packed'
  unallocated_items: number
  unallocated_jobs: number
  packing_outstanding: {
    job_no: string | null
    component: string | null
    item_name: string | null
    quantity: number
    remaining: number
  }[] | null
  customer_name: string | null
  mo_no: string | null

  batch_no: number | null
  batch_label: string | null
  incoterm: string | null
  customer_note: string | null

  actual_rfd_date: string | null

  first_rfd_date: string | null

  rfd_history: unknown

  colour_code: string | null
  packing_works: string[] | null
  target_packing_date: string | null
  packing_date: string | null
  target_packing_material_mfg_date: string | null
  actual_packing_material_mfg_date: string | null
  quoted_packing_cost: string | number | null
  packing_status: string | null

  bank_name: string | null
  payment_term: string | null

  pol: string | null
  pod: string | null
  shipping_line: string | null
  clearing_agent: string | null
  booking_no: string | null
  port_in_date: string | null
  etd_sailing_date: string | null
  cro_arrival_date: string | null
  actual_arrival_date: string | null

  transit_time_days: number | null

  arrival_delay_days: number | null

  hub_arrival_date: string | null
  hub_stayed_days: number | null
  cc_docs_date: string | null
  shipping_agent: string | null
  cut_off_date: string | null
  stuffing_location: string | null
  pickup_from: string | null
  vessel_voyage: string | null

  packing_cost: string | number | null
  transportation_charges: string | number | null
  container_detention: string | number | null
  insurance: string | number | null
  trucking_lhr_to_khi: string | number | null
  fumigation_cost: string | number | null
  lashing: string | number | null
  hub_charges: string | number | null
  hub_container_movement: string | number | null
  custom_clearance_charges: string | number | null
  port_charges: string | number | null
  dhl_charges: string | number | null
  sea_air_freight: string | number | null

  quoted_sea_freight: string | number | null
  fob_charges: string | number | null
  lolo_yard_charges: string | number | null
  dump_at_yard: string | number | null
  dumping_freight: string | number | null
  weighment_charges: string | number | null
  loading_unloading_charges: string | number | null
  port_return_charges: string | number | null
  port_storage_charges: string | number | null

  current_status: string | null
  effective_date: string | null
  gate_out_date: string | null
  sent_to_trucking: boolean

  remarks_log: unknown

  system_remarks: string | null

  record_state: string
  is_locked: boolean
  is_deleted: boolean
  created_by: string | null
  created_by_id: number | null
  created_at: string | null

  missing_fields: string[]

  jobs: ApiLogisticsJob[]
  packages: ApiLogisticsPackage[]
  containers: ApiLogisticsContainer[]

  batch_info: LogisticsBatchInfo
}

/* ------------------------------------------------------------ write shapes
 * Mirrors app/logistics/schemas.py field-for-field. Almost everything is
 * optional so a half-filled order still saves as a draft — the strict rules
 * only run on /submit.
 *
 * `id` on a line means "this row already exists, update it"; omitting it
 * means "new row". A line the payload leaves out entirely is treated as
 * DELETED by the update route's diff, which is why every save must send the
 * whole collection.
 */


export interface LogisticsJobItemPayload {
  id?: number | null
  item_name?: string
  quantity?: number
  net_weight?: number
}


export interface LogisticsJobPayload {
  id?: number | null
  job_no?: string
  component_detail?: string
  items?: LogisticsJobItemPayload[]
}


export interface LogisticsPackagePayload {
  id?: number | null
  box_weight?: number
  box_length?: number
  box_width?: number
  box_height?: number
  allocations?: unknown[]
}


export interface LogisticsContainerPayload {
  id?: number | null
  container_no?: string
  container_type?: string
  package_ids?: number[]
}

export interface LogisticsPayload extends Partial<Record<DocumentApiKey, string>> {
  order_type?: string
  department?: string

  job_kind?: string
  shipment_mode?: string
  origin_country?: string
  origin_city?: string
  origin_province?: string
  customer_name?: string
  mo_no?: string
  batch_label?: string
  incoterm?: string
  customer_note?: string
  actual_rfd_date?: string
  first_rfd_date?: string

  colour_code?: string
  packing_works?: string[]
  target_packing_date?: string
  packing_date?: string
  target_packing_material_mfg_date?: string
  actual_packing_material_mfg_date?: string
  quoted_packing_cost?: number
  packing_status?: string

  bank_name?: string
  payment_term?: string

  pol?: string
  pod?: string
  shipping_line?: string
  clearing_agent?: string
  booking_no?: string
  port_in_date?: string
  etd_sailing_date?: string
  cro_arrival_date?: string
  actual_arrival_date?: string

  hub_arrival_date?: string
  hub_stayed_days?: number
  cc_docs_date?: string
  shipping_agent?: string
  cut_off_date?: string
  stuffing_location?: string
  pickup_from?: string
  vessel_voyage?: string

  packing_cost?: number
  transportation_charges?: number
  container_detention?: number
  insurance?: number
  trucking_lhr_to_khi?: number
  fumigation_cost?: number
  lashing?: number
  hub_charges?: number
  hub_container_movement?: number
  custom_clearance_charges?: number
  port_charges?: number
  dhl_charges?: number
  sea_air_freight?: number
  quoted_sea_freight?: number
  fob_charges?: number
  lolo_yard_charges?: number
  dump_at_yard?: number
  dumping_freight?: number
  weighment_charges?: number
  loading_unloading_charges?: number
  port_return_charges?: number
  port_storage_charges?: number

  current_status?: string
  effective_date?: string
  gate_out_date?: string
  sent_to_trucking?: boolean
  remarks_log?: unknown[]

  jobs: LogisticsJobPayload[]
  packages: LogisticsPackagePayload[]
  containers: LogisticsContainerPayload[]
}

export interface Pagination {
  page: number
  page_size: number
  total: number
  total_pages: number
}

interface ListEnvelope {
  status_code: number
  detail: string
  data: ApiLogisticsOrder[]
  pagination: Pagination
}

interface DetailEnvelope {
  status_code: number
  detail: string
  data: ApiLogisticsOrder
}

interface OptionsEnvelope {
  status_code: number
  detail: string
  data: {
    statuses: { value: string; canonical: boolean }[]
    order_types: { value: string; canonical: boolean }[]
    customers: string[]
    departments: string[]

    job_numbers: string[]

    component_details: string[]

    shipment_modes: string[]
    mo_nos: string[]
    incoterms: string[]
    batch_nos: number[]
    works: string[]
  }
}


export interface LogisticsQuery {
  page?: number
  pageSize?: number
  status?: string[]
  orderType?: string[]
  customer?: string[]

  jobNumber?: string[]

  componentDetail?: string[]
  gateOutFrom?: string
  gateOutTo?: string

  moNo?: string[]
  shipmentMode?: string[]
  batchNo?: string[]
  works?: string[]
  incoterm?: string[]

  submitted?: string[]

  closed?: string[]

  sentToTrucking?: string[]
  netWeightMin?: string
  netWeightMax?: string
  grossWeightMin?: string
  grossWeightMax?: string
  delayMin?: string
  delayMax?: string
  rfdFrom?: string
  rfdTo?: string
  includeDeleted?: boolean
  search?: string

  jobKind?: 'standard' | 'rework' | 'all'
}

function buildQuery(q: LogisticsQuery): URLSearchParams {
  const params = new URLSearchParams()

  if (q.page != null) params.set('page', String(q.page))
  if (q.pageSize != null) params.set('page_size', String(q.pageSize))
  if (q.includeDeleted) params.set('include_deleted', 'true')
  if (q.gateOutFrom) params.set('gate_out_from', q.gateOutFrom)
  if (q.gateOutTo) params.set('gate_out_to', q.gateOutTo)
  if (q.search?.trim()) params.set('q', q.search.trim())
  if (q.jobKind) params.set('job_kind', q.jobKind)

  q.status?.forEach((v) => params.append('status', v))
  q.orderType?.forEach((v) => params.append('order_type', v))
  q.customer?.forEach((v) => params.append('customer', v))
  q.jobNumber?.forEach((v) => params.append('job_number', v))
  q.componentDetail?.forEach((v) => params.append('component_detail', v))
  q.moNo?.forEach((v) => params.append('mo_no', v))
  q.shipmentMode?.forEach((v) => params.append('shipment_mode', v))
  q.batchNo?.forEach((v) => params.append('batch_no', v))
  q.works?.forEach((v) => params.append('works', v))
  q.incoterm?.forEach((v) => params.append('incoterm', v))
  q.submitted?.forEach((v) => params.append('submitted', v))
  q.closed?.forEach((v) => params.append('closed', v))
  q.sentToTrucking?.forEach((v) => params.append('sent_to_trucking', v))
  const single: [string, string | undefined][] = [
    ['net_weight_min', q.netWeightMin], ['net_weight_max', q.netWeightMax],
    ['gross_weight_min', q.grossWeightMin], ['gross_weight_max', q.grossWeightMax],
    ['delay_min', q.delayMin], ['delay_max', q.delayMax],
    ['rfd_from', q.rfdFrom], ['rfd_to', q.rfdTo],
  ]
  for (const [key, v] of single) if (v) params.set(key, v)

  return params
}

export async function listLogisticsOrders(query: LogisticsQuery = {}) {
  const params = buildQuery(query)
  const res = await apiFetch<ListEnvelope>(`/logistics/?${params}`)
  return { rows: res.data, pagination: res.pagination }
}

export async function getLogisticsOrder(id: number | string): Promise<ApiLogisticsOrder> {
  const res = await apiFetch<DetailEnvelope>(`/logistics/${id}`)
  return res.data
}


export async function fetchLogisticsFilterOptions() {
  const res = await apiFetch<OptionsEnvelope>('/logistics/filter-options')
  return res.data
}


export async function checkMoExists(
  moNo: string,
): Promise<{ exists: boolean; orderGroupId: number | null }> {
  const res = await apiFetch<{
    status_code: number
    detail: string
    data: { exists: boolean; order_group_id: number | null }
  }>(`/logistics/check-mo?mo_no=${encodeURIComponent(moNo)}`)
  return { exists: res.data.exists, orderGroupId: res.data.order_group_id }
}


export async function getLogisticsBatches(id: number | string): Promise<ApiLogisticsOrder[]> {
  const res = await apiFetch<{ status_code: number; detail: string; data: ApiLogisticsOrder[]; total: number }>(
    `/logistics/${id}/batches`,
  )
  return res.data
}


export async function createLogisticsBatch(id: number | string): Promise<ApiLogisticsOrder> {
  const res = await apiFetch<DetailEnvelope>(`/logistics/${id}/batches`, { method: 'POST' })
  invalidateLogisticsDashboards()
  return res.data
}

/* ---------------------------------------------------------------- writes */


export async function createLogisticsOrder(payload: LogisticsPayload): Promise<ApiLogisticsOrder> {
  const res = await apiFetch<DetailEnvelope>('/logistics/', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
  invalidateLogisticsDashboards()
  return res.data
}


export async function updateLogisticsOrder(
  id: number | string, payload: LogisticsPayload,
): Promise<ApiLogisticsOrder> {
  const res = await apiFetch<DetailEnvelope>(`/logistics/${id}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
  invalidateLogisticsDashboards()
  return res.data
}


export async function submitLogisticsOrder(id: number | string): Promise<ApiLogisticsOrder> {
  const res = await apiFetch<DetailEnvelope>(`/logistics/${id}/submit`, { method: 'POST' })
  invalidateLogisticsDashboards()
  return res.data
}


export async function deleteLogisticsOrder(id: number | string): Promise<ApiLogisticsOrder> {
  const res = await apiFetch<DetailEnvelope>(`/logistics/${id}`, { method: 'DELETE' })
  invalidateLogisticsDashboards()
  return res.data
}

export async function undoDeleteLogisticsOrder(id: number | string): Promise<ApiLogisticsOrder> {
  const res = await apiFetch<DetailEnvelope>(`/logistics/undo-delete/${id}`, { method: 'POST' })
  invalidateLogisticsDashboards()
  return res.data
}


export async function reopenLogisticsOrder(id: number | string): Promise<ApiLogisticsOrder> {
  const res = await apiFetch<DetailEnvelope>(`/logistics/${id}/reopen`, { method: 'POST' })
  invalidateLogisticsDashboards()
  return res.data
}


export interface ApiImportFobJob {
  source: string
  source_ref: string
  consignment_id: number
  instrument_number: string | null

  consignment_number: string | null
  payment_reference: string | null
  supplier: string | null
  origin: string | null
  item_summary: string | null
  status: string | null
  clearing_agent: string | null
  sent_at: string | null
}


export async function getImportFobJobs(): Promise<ApiImportFobJob[]> {
  const res = await apiFetch<{ status_code: number; detail: string; data: ApiImportFobJob[]; total: number }>(
    '/logistics/import-fob-jobs',
  )
  return res.data
}


export interface ApiLinkedTruckingJob {
  id: number
  transporter_name: string | null
  vehicles: { id: number; tracking_status: string | null; is_deleted: boolean }[]
}


export async function getLinkedTruckingJobs(id: number | string): Promise<ApiLinkedTruckingJob[]> {
  const res = await apiFetch<{ status_code: number; detail: string; data: ApiLinkedTruckingJob[]; total: number }>(
    `/logistics/${id}/trucking-jobs`,
  )
  return res.data
}


export interface ApiPackingListItem {
  job_no: string | null
  component_detail: string | null
  item_name: string | null
  quantity: number
}

export interface ApiPackingListPackage {
  package_id: number
  package_no: string | null
  order_id: number

  order_label: string

  box_weight: number | null
  box_length: number | null
  box_width: number | null
  box_height: number | null
  net_weight: number | null
  gross_weight: number | null
  items: ApiPackingListItem[]
}


export interface ApiPackingListGroup {

  key: string
  mo_no: string | null
  no_mo_label: string | null
  total_packages: number
  total_weight_kg: number
  packages_with_weight: number
  colour_code: string | null
  packing_works: string[]
  first_rfd_date: string | null
  actual_rfd_date: string | null
  target_packing_date: string | null
  packing_date: string | null

  packing_delay_days: number | null
  target_packing_material_mfg_date: string | null
  actual_packing_material_mfg_date: string | null

  packing_material_mfg_delay_days: number | null
  packing_status: string | null
  quoted_packing_cost: number | null

  actual_packing_cost: number | null
  savings: number | null
  packages: ApiPackingListPackage[]
}

export interface PackingListQuery {
  page?: number
  pageSize?: number

  search?: string
}

interface PackingListEnvelope {
  status_code: number
  detail: string
  data: ApiPackingListGroup[]
  pagination: Pagination
}


export async function getPackingList(query: PackingListQuery = {}) {
  const params = new URLSearchParams()
  if (query.page != null) params.set('page', String(query.page))
  if (query.pageSize != null) params.set('page_size', String(query.pageSize))
  if (query.search?.trim()) params.set('q', query.search.trim())
  const res = await apiFetch<PackingListEnvelope>(`/logistics/packing-list?${params}`)
  return { rows: res.data, pagination: res.pagination }
}

export interface SubmitErrorBody {
  message: string
  errors: string[]
}


export function parseSubmitErrors(detail: unknown): SubmitErrorBody | null {
  if (detail && typeof detail === 'object' && Array.isArray((detail as SubmitErrorBody).errors)) {
    return detail as SubmitErrorBody
  }
  return null
}

/* -------------------------------------------------------- change history */

export interface ApiFieldChange {
  old_value: unknown
  new_value: unknown
}


export type ApiChildChange = Record<string, ApiFieldChange | number | undefined> & { id?: number }

export type ApiJobChange = ApiChildChange & {
  new_items?: Record<string, unknown>[]
  deleted_items?: Record<string, unknown>[]
  items?: ApiChildChange[]
}

export interface ApiLogisticsHistoryPayload {
  fields?: Record<string, ApiFieldChange>
  jobs?: ApiJobChange[]
  packages?: ApiChildChange[]
  containers?: ApiChildChange[]
  new_jobs?: Record<string, unknown>[]
  new_packages?: Record<string, unknown>[]
  new_containers?: Record<string, unknown>[]
  deleted_jobs?: Record<string, unknown>[]
  deleted_packages?: Record<string, unknown>[]
  deleted_containers?: Record<string, unknown>[]
}

export interface ApiLogisticsHistoryEntry {
  id: number
  consignment_id: number
  change_type: string
  history: ApiLogisticsHistoryPayload
  changed_by_id: number | null
  changed_by: string | null
  changed_at: string | null
  is_reverted: boolean
  reverted_by_id: number | null
  reverted_by: string | null
  reverted_at: string | null
  is_revert: boolean
}


export async function getLogisticsChangeHistory(
  id: number | string,
  { page = 1, pageSize = 5, includeReverted = true }: {
    page?: number; pageSize?: number; includeReverted?: boolean
  } = {},
) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
    include_reverted: String(includeReverted),
  })
  const res = await apiFetch<{
    status_code: number
    detail: string
    data: ApiLogisticsHistoryEntry[]
    pagination: Pagination
  }>(`/logistics/change-history/${id}?${params}`)
  return { entries: res.data, pagination: res.pagination }
}


export async function revertLogisticsUpdate(id: number | string, historyId: number | string) {
  const res = await apiFetch<DetailEnvelope>(
    `/logistics/revert-update/${id}/${historyId}`,
    { method: 'PUT' },
  )
  invalidateLogisticsDashboards()
  return res.data
}


export async function exportLogisticsExcel(query: LogisticsQuery = {}): Promise<Blob> {
  const params = buildQuery(query)
  params.delete('page')
  params.delete('page_size')
  return apiFetchBlob(`/logistics/export?${params}`)
}


export async function exportLogisticsBatchExcel(id: number): Promise<Blob> {
  return apiFetchBlob(`/logistics/${id}/export`)
}


export async function exportPackingListExcel(opts: { search?: string; groupKey?: string } = {}): Promise<Blob> {
  const params = new URLSearchParams()
  if (opts.groupKey) params.set('group_key', opts.groupKey)
  else if (opts.search?.trim()) params.set('q', opts.search.trim())
  return apiFetchBlob(`/logistics/packing-list/export?${params}`)
}

export function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
