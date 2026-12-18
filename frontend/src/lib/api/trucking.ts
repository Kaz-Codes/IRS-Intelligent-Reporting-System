import { apiFetch, apiFetchBlob } from './client'
import { invalidateLogisticsDashboards } from './dashboardInvalidation'

export interface ApiTruckingVehicle {
  id: number
  consignment_id: number
  vehicle_number: string | null
  vehicle_type: string | null
  no_of_packages: number | null
  driver_phone: string | null
  gross_weight: string | number | null
  containers: unknown
  container_no: string | null
  container_type: string | null

  tracking_status: string | null

  quoted_freight: string | number | null
  actual_freight: string | number | null

  route_pickups?: string[]
  route_destinations?: string[]

  other_jobs_packages?: number | null
  other_jobs_gross_weight?: string | number | null

  package_refs: unknown

  import_consignment_refs: unknown

  item_allocations: unknown
  is_deleted: boolean
}


export interface ApiTruckingItem {
  item_ref?: string | null
  item_details: string | null
  quantity: string | number | null
  uom: string | null
  pickup: string | null
  destination: string | null
  reference_no: string | null
}

export interface ApiTruckingJob {
  id: number
  movement_type: string | null

  source: string | null
  source_ref: string | null
  taken_at: string | null

  taken_snapshot: unknown

  execution_date: string | null
  transporter_name: string | null

  transporter_id: number | null
  shifting_type: string | null

  items?: ApiTruckingItem[] | null
  item_details: string | null
  pickup: string | null
  destination: string | null

  pickups: unknown
  destinations: unknown

  sources?: {
    source: string | null
    source_ref: string | null

    source_label: string | null
    taken_at: string | null
    packages: number
  }[]
  reference_no: string | null

  quoted_freight: string | number | null
  actual_freight: string | number | null

  payment_term: string | null

  invoices: {
    id: number
    invoice_no: string | null
    bill_generation_date: string | null
    bill_submission: string | null
    payment_date: string | null
    payment_by: string | null
    amount: string | number | null
    payment_status: string | null

    vehicle_ids: string[]
  }[]

  invoice_totals: {
    count: number
    invoiced: number
    not_invoiced: number | null
    unpaid: number
  }
  bill_builty_status: string | null
  ledger_entry_status: string | null
  bill_clearance_status: string | null

  billing: {
    done: number
    total: number
    outstanding: string[]

    other: Record<string, string>

    recorded: boolean
  }
  detention: string | number | null

  dispatch_note_date: string | null
  eta_works: string | null
  transit_days: number | null
  remarks: string | null

  system_remarks: string | null

  record_state: string
  is_locked: boolean
  is_deleted: boolean
  created_by: string | null
  created_by_id: number | null
  created_at: string | null

  missing_fields: string[]

  vehicles: ApiTruckingVehicle[]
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
  data: ApiTruckingJob[]
  pagination: Pagination
}

interface DetailEnvelope {
  status_code: number
  detail: string
  data: ApiTruckingJob
}

interface OptionsEnvelope {
  status_code: number
  detail: string
  data: {
    movement_types: { value: string; canonical: boolean }[]
    sources: string[]
    transporters: string[]

    references: string[]
    payment_statuses: string[]

    route_places: string[]
  }
}


export interface TruckingQuery {
  page?: number
  pageSize?: number
  movementType?: string[]
  source?: string[]

  openOnly?: boolean

  pendingOnly?: boolean
  includeDeleted?: boolean
  search?: string

  reference?: string[]
  transporter?: string[]

  route?: string[]
  payment?: string[]

  tracking?: string[]

  submitted?: string[]

  closed?: string[]
  vehiclesMin?: string
  vehiclesMax?: string
  executionFrom?: string
  executionTo?: string
  delayMin?: string
  delayMax?: string
}

function buildQuery(q: TruckingQuery): URLSearchParams {
  const params = new URLSearchParams()

  if (q.page != null) params.set('page', String(q.page))
  if (q.pageSize != null) params.set('page_size', String(q.pageSize))
  if (q.openOnly) params.set('open_only', 'true')
  if (q.pendingOnly) params.set('pending_only', 'true')
  if (q.includeDeleted) params.set('include_deleted', 'true')
  if (q.search?.trim()) params.set('q', q.search.trim())

  q.movementType?.forEach((v) => params.append('movement_type', v))
  q.source?.forEach((v) => params.append('source', v))
  q.reference?.forEach((v) => params.append('reference', v))
  q.transporter?.forEach((v) => params.append('transporter', v))
  q.route?.forEach((v) => params.append('route', v))
  q.payment?.forEach((v) => params.append('payment', v))
  q.tracking?.forEach((v) => params.append('tracking', v))
  q.submitted?.forEach((v) => params.append('submitted', v))
  q.closed?.forEach((v) => params.append('closed', v))
  const single: [string, string | undefined][] = [
    ['vehicles_min', q.vehiclesMin], ['vehicles_max', q.vehiclesMax],
    ['execution_from', q.executionFrom], ['execution_to', q.executionTo],
    ['delay_min', q.delayMin], ['delay_max', q.delayMax],
  ]
  for (const [key, v] of single) if (v) params.set(key, v)

  return params
}

export async function listTruckingJobs(query: TruckingQuery = {}) {
  const params = buildQuery(query)
  const res = await apiFetch<ListEnvelope>(`/trucking/?${params}`)
  return { rows: res.data, pagination: res.pagination }
}

export async function getTruckingJob(id: number | string): Promise<ApiTruckingJob> {
  const res = await apiFetch<DetailEnvelope>(`/trucking/${id}`)
  return res.data
}


export async function fetchTruckingFilterOptions() {
  const res = await apiFetch<OptionsEnvelope>('/trucking/filter-options')
  return res.data
}

export async function exportTruckingJobExcel(id: number): Promise<Blob> {
  return apiFetchBlob(`/trucking/${id}/export`)
}

export async function exportTruckingExcel(query: TruckingQuery = {}): Promise<Blob> {
  const params = buildQuery(query)
  params.delete('page')
  params.delete('page_size')
  return apiFetchBlob(`/trucking/export?${params}`)
}

/* ---------------------------------------------------------------- writes */

export interface TruckingVehiclePayload {
  id?: number | null
  vehicle_number?: string
  vehicle_type?: string
  no_of_packages?: number
  driver_phone?: string
  gross_weight?: number
  containers?: { container_no: string | null; container_type: string | null }[]
  container_no?: string
  container_type?: string
  tracking_status?: string
  quoted_freight?: number
  actual_freight?: number
  package_refs?: unknown[]
  import_consignment_refs?: unknown[]
  item_allocations?: { item_id: string; quantity: number | null; weight: number | null }[]
}


export interface TruckingPayload {
  movement_type?: string

  source?: string
  source_ref?: string

  execution_date?: string
  transporter_name?: string
  shifting_type?: string

  items?: {
    item_ref?: string
    item_details?: string
    quantity?: number
    uom?: string
    pickup?: string
    destination?: string
    reference_no?: string
  }[]
  item_details?: string
  pickups?: string[]
  destinations?: string[]

  sources?: { source: string; source_ref: string }[]
  reference_no?: string

  quoted_freight?: number
  actual_freight?: number
  payment_term?: string
  invoices?: {
    id?: number
    invoice_no?: string
    bill_generation_date?: string
    bill_submission?: string
    payment_date?: string
    payment_by?: string
    amount?: number
    payment_status?: string
    vehicle_ids?: string[]
  }[]
  bill_builty_status?: string
  ledger_entry_status?: string
  bill_clearance_status?: string
  detention?: number

  dispatch_note_date?: string
  eta_works?: string
  transit_days?: number | null
  remarks?: string

  vehicles: TruckingVehiclePayload[]
}


export async function createTruckingJob(payload: TruckingPayload): Promise<ApiTruckingJob> {
  const res = await apiFetch<DetailEnvelope>('/trucking/', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
  invalidateLogisticsDashboards()
  return res.data
}


export async function updateTruckingJob(
  id: number | string, payload: TruckingPayload,
): Promise<ApiTruckingJob> {
  const res = await apiFetch<DetailEnvelope>(`/trucking/${id}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
  invalidateLogisticsDashboards()
  return res.data
}


export async function submitTruckingJob(id: number | string): Promise<ApiTruckingJob> {
  const res = await apiFetch<DetailEnvelope>(`/trucking/${id}/submit`, { method: 'POST' })
  invalidateLogisticsDashboards()
  return res.data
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

export interface ApiTruckingHistoryPayload {
  fields?: Record<string, ApiFieldChange>
  vehicles?: ApiChildChange[]
  new_vehicles?: Record<string, unknown>[]
  deleted_vehicles?: Record<string, unknown>[]
}

export interface ApiTruckingHistoryEntry {
  id: number
  consignment_id: number
  change_type: string
  history: ApiTruckingHistoryPayload
  changed_by_id: number | null
  changed_by: string | null
  changed_at: string | null
  is_reverted: boolean
  reverted_by_id: number | null
  reverted_by: string | null
  reverted_at: string | null
  is_revert: boolean
}


export async function getTruckingChangeHistory(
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
    data: ApiTruckingHistoryEntry[]
    pagination: Pagination
  }>(`/trucking/change-history/${id}?${params}`)
  return { entries: res.data, pagination: res.pagination }
}


export async function revertTruckingUpdate(id: number | string, historyId: number | string) {
  const res = await apiFetch<DetailEnvelope>(
    `/trucking/revert-update/${id}/${historyId}`,
    { method: 'PUT' },
  )
  invalidateLogisticsDashboards()
  return res.data
}


export async function deleteTruckingJob(id: number | string): Promise<ApiTruckingJob> {
  const res = await apiFetch<DetailEnvelope>(`/trucking/${id}`, { method: 'DELETE' })
  invalidateLogisticsDashboards()
  return res.data
}

export async function undoDeleteTruckingJob(id: number | string): Promise<ApiTruckingJob> {
  const res = await apiFetch<DetailEnvelope>(`/trucking/undo-delete/${id}`, { method: 'POST' })
  invalidateLogisticsDashboards()
  return res.data
}


export async function reopenTruckingJob(id: number | string): Promise<ApiTruckingJob> {
  const res = await apiFetch<DetailEnvelope>(`/trucking/${id}/reopen`, { method: 'POST' })
  invalidateLogisticsDashboards()
  return res.data
}


export interface ApiSnapshotLine {
  source_package_id: string | null
  label: string
  item_details: string | null
  quantity: number | null
  weight: number | null

  contents?: { item_name: string | null; quantity: number | null }[]

  source_item_id?: string | null
  uom?: string | null
  net_weight?: number | null
  gross_weight?: number | null
  length?: number | null
  width?: number | null
  height?: number | null
}


export interface ApiOpenRequest {
  source: string
  source_ref: string
  movement_type: string | null
  label: string
  supplier?: string | null
  customer?: string | null

  mo_no?: string | null

  source_label?: string | null
  instrument_number?: string | null

  payment_reference?: string | null
  snapshot: ApiSnapshotLine[]

  allocation?: {
    packages: number
    loaded: number
    outstanding: number
    blocked: number
    unweighed: number
    taken_by: string[]
  }

  days_open: number | null
}


export const AGED_REQUEST_WARNING_DAYS = 3
export const AGED_REQUEST_CRITICAL_DAYS = 7

export async function getOpenRequests(): Promise<ApiOpenRequest[]> {
  const res = await apiFetch<{ status_code: number; detail: string; data: ApiOpenRequest[] }>(
    '/trucking/open-requests',
  )
  return res.data
}


export interface ApiAvailableVehicle {
  id: number
  vehicle_number: string | null
  vehicle_type: string | null
  driver_phone: string | null
  tracking_status: string | null
  containers?: { container_no: string | null; container_type: string | null }[]
  container_no: string | null
  container_type: string | null
  no_of_packages: number | null
  gross_weight: number | null
  quoted_freight: number | null
  actual_freight: number | null
  jobs: {
    consignment_id: number
    reference_no: string | null
    movement_type: string | null
    packages: number

    lines: {
      label: string | null
      details: string | null
      gross_weight?: number | null
      quantity?: number | null
    }[]
  }[]
}


export const LOADABLE_STATUSES = ['Going to load', 'Loading']
export const IN_LINE_STATUSES = [...LOADABLE_STATUSES, 'On road']


export async function getAvailableVehicles(
  excludeJob?: number | null, statuses?: string[],
): Promise<ApiAvailableVehicle[]> {
  const params = new URLSearchParams()
  if (excludeJob) params.set('exclude_job', String(excludeJob))
  for (const s of statuses ?? []) params.append('statuses', s)
  const query = params.toString() ? `?${params}` : ''
  const res = await apiFetch<{ status_code: number; detail: string; data: ApiAvailableVehicle[] }>(
    `/trucking/available-vehicles${query}`,
  )
  return res.data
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
