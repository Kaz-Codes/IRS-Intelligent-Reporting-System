import { apiFetch, apiFetchBlob } from './client'

export interface ApiConsignmentItem {
  id: number

  order_item_id: number | null
  ordered_quantity: string | number | null
  item_id: number | null
  item_code: string | null
  item_name: string | null
  placeholder_name: string | null
  specification: string | null
  hs_code: string | null
  quantity: string | number | null

  price_basis: string | null
  unit_price: string | number | null

  effective_unit_price?: string | number | null

  weight_unit_price: string | number | null

  unit_weight: string | number | null
  unit_of_measurement: string | null
  batch_no: string | null

  requisition_date: string | null
  required_date: string | null
  requisition_type: string | null
  reference_number: string | null
  job_number: string | null
  mo_number: string | null
  description: string | null
  net_weight: string | number | null
  gross_weight: string | number | null
  length: string | number | null
  width: string | number | null
  height: string | number | null
  elc: string | number | null
  alc: string | number | null
  is_deleted: boolean
}

export interface ApiMaster {
  id: number
  name: string
  [key: string]: unknown
}

export interface ApiEtaRevision {
  id: number
  eta_type: string | null
  previous_eta: string | null
  new_eta: string | null
  cause_of_revision: string | null
}

export interface ApiStatusUpdate {
  id: number
  previous_status: string | null
  new_status: string | null
  effective_date: string | null
  remarks: string | null
}

export interface ApiPayment {
  id: number
  retirement_date: string | null
  value: string | number | null
  payment_exchange_rate: string | number | null
  bank_charges: string | number | null
  status: string | null
  bank_reference: string | null
  is_deleted: boolean
}


export interface ApiAddendum {
  id: number
  addendum_date: string | null
  reference: string | null
  value: string | number | null
  description: string | null
  bank_charges: string | number | null
  is_deleted: boolean
}

export interface ApiConsignment {

  id: number

  consignment_number: string | null

  has_pending_allocation: boolean | null

  batch_group_id: number | null
  batch_sequence: number | null
  branch: ApiMaster | null
  supplier: ApiMaster | null
  clearing_agent: ApiMaster | null
  loading_port: ApiMaster | null
  delivery_port: ApiMaster | null
  works: string | null
  origin: string | null
  po_date: string | null
  currency: string | null
  consignment_type: string | null
  incoterm: string | null
  mode_of_shipment: string | null

  required_date: string | null

  requisition_date?: undefined
  cargo_readiness_date: string | null
  etd: string | null
  eta: string | null
  eta_works: string | null
  payment_instrument: string | null
  instrument_number: string | null

  payment_reference: string | null
  opening_or_retirement_date: string | null
  exchange_rate: string | number | null
  rate_booked_on: string | null
  rate_source: string | null

  insurance_amount: string | number | null
  foreign_total: string | number | null
  pkr_total: string | number | null
  current_status: string | null
  effective_date: string | null
  remarks: string | null
  system_remarks: string | null
  gd_number: string | null
  gd_filing_date: string | null
  free_days_allowed: number | null
  gate_out_date: string | null
  demurrage_or_detention_paid: string | number | null
  container_detention: string | number | null
  items: ApiConsignmentItem[]
  payments: ApiPayment[]

  addenda?: ApiAddendum[]

  allocation?: ApiAllocationLine[]
  group_frozen?: ApiGroupFrozen
  eta_revisions: ApiEtaRevision[]
  status_updates: ApiStatusUpdate[]

  sent_to_logistics_at: string | null
  sent_to_trucking_at: string | null
  record_state: string
  is_locked: boolean
  is_deleted: boolean
  created_by: string | null
  created_by_id: number | null
  created_at: string | null
}


export interface ApiFieldChange {
  old_value: unknown
  new_value: unknown
}


export type ApiChildChange = Record<string, ApiFieldChange | number | undefined> & { id?: number }

export interface ApiChangeHistoryPayload {
  fields?: Record<string, ApiFieldChange>
  items?: ApiChildChange[]
  payments?: ApiChildChange[]
  new_items?: Record<string, unknown>[]
  new_payments?: Record<string, unknown>[]
  deleted_items?: Record<string, unknown>[]
  deleted_payments?: Record<string, unknown>[]

  addenda?: ApiChildChange[]
  new_addenda?: Record<string, unknown>[]
  deleted_addenda?: Record<string, unknown>[]
}

export interface ApiChangeHistoryEntry {
  id: number
  consignment_id: number
  change_type: string
  history: ApiChangeHistoryPayload
  changed_by_id: number | null
  changed_by: string | null
  changed_at: string | null
  is_reverted: boolean
  reverted_by_id: number | null
  reverted_by: string | null
  reverted_at: string | null
  is_revert: boolean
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
  data: ApiConsignment[]
  pagination: Pagination
}

interface DetailEnvelope {
  status_code: number
  detail: string
  data: ApiConsignment
}

interface OptionsEnvelope {
  status_code: number
  detail: string
  data: {
    statuses: { value: string; canonical: boolean }[]
    branches: { id: number; name: string }[]
    suppliers: { id: number; name: string }[]
    requisition_types: string[]
  }
}


export interface ConsignmentQuery {
  page?: number
  pageSize?: number

  stage?: string
  status?: string[]
  branchId?: number[]
  supplierId?: number[]
  requisitionType?: string[]

  includeClosed?: boolean

  draftsOnly?: boolean

  sentOnly?: boolean
  includeDeleted?: boolean
  etdFrom?: string
  etdTo?: string
  search?: string

  includeBatchContext?: boolean
}

function buildQuery(q: ConsignmentQuery): URLSearchParams {
  const params = new URLSearchParams()

  if (q.page != null) params.set('page', String(q.page))
  if (q.pageSize != null) params.set('page_size', String(q.pageSize))
  if (q.stage && q.stage !== 'all') params.set('stage', q.stage)
  if (q.includeClosed) params.set('include_closed', 'true')
  if (q.draftsOnly) params.set('drafts_only', 'true')
  if (q.sentOnly) params.set('sent_only', 'true')
  if (q.includeDeleted) params.set('include_deleted', 'true')
  if (q.includeBatchContext) params.set('include_batch_context', 'true')
  if (q.etdFrom) params.set('etd_from', q.etdFrom)
  if (q.etdTo) params.set('etd_to', q.etdTo)
  if (q.search?.trim()) params.set('q', q.search.trim())

  q.status?.forEach((v) => params.append('status', v))
  q.branchId?.forEach((v) => params.append('branch_id', String(v)))
  q.supplierId?.forEach((v) => params.append('supplier_id', String(v)))
  q.requisitionType?.forEach((v) => params.append('requisition_type', v))

  return params
}

export async function listConsignments(query: ConsignmentQuery = {}) {
  const params = buildQuery(query)
  const res = await apiFetch<ListEnvelope>(`/consignments/?${params.toString()}`)
  return { rows: res.data ?? [], pagination: res.pagination }
}


export async function getConsignment(id: number | string): Promise<ApiConsignment> {
  const res = await apiFetch<DetailEnvelope>(`/consignments/${id}`)
  return res.data
}

export interface ApiAllocationLine {
  order_item_id: number
  item: string | null
  item_code: string | null
  unit_of_measurement: string | null
  ordered_quantity: string | number | null
  allocated_quantity: string | number | null

  outstanding_quantity: string | number | null
}

export interface ApiGroupFrozen {
  is_frozen: boolean
  frozen_by: { consignment_id: number; consignment_number: string | null } | null

  hard: string[]
  admin: string[]
}

export interface ConsignmentItemPayload {
  id?: number | null

  order_item_id?: number | null

  ordered_quantity?: number | null
  item_id?: number | null
  item_name?: string | null
  placeholder_name?: string | null
  item_code?: string | null
  hs_code?: string | null
  specification?: string | null
  quantity?: number | null
  unit_of_measurement?: string | null
  batch_no?: string | null
  requisition_type?: string | null
  unit_price?: number | null
  price_basis?: string | null
  weight_unit_price?: number | null
  unit_weight?: number | null
  net_weight?: number | null
  gross_weight?: number | null
  length?: number | null
  width?: number | null
  height?: number | null
  elc?: number | null
  alc?: number | null
  reference_number?: string | null
  job_number?: string | null
  mo_number?: string | null
  description?: string | null
}

export interface ConsignmentPaymentPayload {
  id?: number | null
  retirement_date?: string | null
  value?: number | null
  payment_exchange_rate?: number | null
  bank_charges?: number | null
  status?: string | null
  bank_reference?: string | null
}

export interface ConsignmentAddendumPayload {
  id?: number | null
  addendum_date?: string | null
  reference?: string | null

  value?: number | null
  description?: string | null
  bank_charges?: number | null
}

export interface ConsignmentPayload {
  branch_id?: number | null
  supplier_id?: number | null
  origin?: string | null
  currency?: string | null
  consignment_type?: string | null
  incoterm?: string | null
  po_date?: string | null
  requisition_date?: string | null
  required_date?: string | null

  payment_instrument?: string | null
  instrument_number?: string | null
  opening_or_retirement_date?: string | null
  works?: string | null
  exchange_rate?: number | null
  rate_booked_on?: string | null
  rate_source?: string | null
  insurance_amount?: number | null

  mode_of_shipment?: string | null
  loading_port_id?: number | null
  delivery_port_id?: number | null
  cargo_readiness_date?: string | null
  etd?: string | null
  eta?: string | null
  eta_works?: string | null
  cause_of_revision?: string | null

  current_status?: string | null
  effective_date?: string | null
  remarks?: string | null

  clearing_agent_id?: number | null
  gd_number?: string | null
  gd_filing_date?: string | null
  free_days_allowed?: number | null
  gate_out_date?: string | null
  demurrage_or_detention_paid?: number | null
  container_detention?: number | null

  items: ConsignmentItemPayload[]
  payments: ConsignmentPaymentPayload[]
  addenda: ConsignmentAddendumPayload[]
}

interface SubmitErrorBody {
  message: string
  errors: string[]
}


export function parseSubmitErrors(detail: unknown): SubmitErrorBody | null {
  if (detail && typeof detail === 'object' && Array.isArray((detail as SubmitErrorBody).errors)) {
    return detail as SubmitErrorBody
  }
  return null
}


export async function createConsignment(payload: ConsignmentPayload): Promise<ApiConsignment> {
  const res = await apiFetch<DetailEnvelope>('/consignments/', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
  return res.data
}


export async function updateConsignmentApi(id: number | string, payload: ConsignmentPayload): Promise<ApiConsignment> {
  const res = await apiFetch<DetailEnvelope>(`/consignments/${id}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
  return res.data
}


export async function submitConsignmentApi(id: number | string): Promise<ApiConsignment> {
  const res = await apiFetch<DetailEnvelope>(`/consignments/${id}/submit`, { method: 'POST' })
  return res.data
}


export async function getConsignmentChangeHistory(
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
    data: ApiChangeHistoryEntry[]
    pagination: Pagination
  }>(`/consignments/change-history/${id}?${params}`)
  return { entries: res.data, pagination: res.pagination }
}

export interface RevertOutcome {
  consignment: ApiConsignment

  detail: string
  skippedFields: string[]
  skippedDetail: Record<string, string>
}


export async function revertConsignmentUpdate(
  id: number | string, historyId: number | string,
): Promise<RevertOutcome> {
  const res = await apiFetch<DetailEnvelope & {
    skipped_fields?: string[]
    skipped_detail?: Record<string, string>
  }>(
    `/consignments/revert-update/${id}/${historyId}`,
    { method: 'PUT' },
  )
  return {
    consignment: res.data,
    detail: res.detail,
    skippedFields: res.skipped_fields ?? [],
    skippedDetail: res.skipped_detail ?? {},
  }
}


export async function sendToLogisticsApi(id: number | string): Promise<ApiConsignment> {
  const res = await apiFetch<DetailEnvelope>(`/consignments/${id}/send-to-logistics`, { method: 'POST' })
  return res.data
}

export async function sendToTruckingApi(id: number | string): Promise<ApiConsignment> {
  const res = await apiFetch<DetailEnvelope>(`/consignments/${id}/send-to-trucking`, { method: 'POST' })
  return res.data
}


export async function reopenConsignmentApi(id: number | string): Promise<ApiConsignment> {
  const res = await apiFetch<DetailEnvelope>(`/consignments/${id}/reopen`, { method: 'POST' })
  return res.data
}

export async function deleteConsignmentApi(id: number | string): Promise<ApiConsignment> {
  const res = await apiFetch<DetailEnvelope>(`/consignments/${id}`, { method: 'DELETE' })
  return res.data
}

export async function undoDeleteConsignmentApi(id: number | string): Promise<ApiConsignment> {
  const res = await apiFetch<DetailEnvelope>(`/consignments/undo-delete/${id}`, { method: 'POST' })
  return res.data
}

export async function getBatches(id: number | string): Promise<ApiConsignment[]> {
  const res = await apiFetch<{ status_code: number; detail: string; data: ApiConsignment[]; total: number }>(
    `/consignments/${id}/batches`,
  )
  return res.data
}

export interface BatchNumbering {
  order_number: string
  batches_ever: number

  siblings_renumbered: boolean
  batches: {
    consignment_id: number
    batch_sequence: number
    consignment_number: string

    previous_consignment_number: string | null
  }[]
}


export async function createBatchApi(
  id: number | string,
  allocations: { order_item_id: number; quantity: number }[],
): Promise<{ batch: ApiConsignment; numbering: BatchNumbering }> {
  const res = await apiFetch<{
    status_code: number; detail: string
    data: { batch: ApiConsignment; numbering: BatchNumbering }
  }>(`/consignments/${id}/batches`, {
    method: 'POST',
    body: JSON.stringify({ allocations }),
  })
  return res.data
}

export async function fetchFilterOptions() {
  const res = await apiFetch<OptionsEnvelope>('/consignments/filter-options')
  return res.data
}


export async function exportConsignmentsExcel(query: ConsignmentQuery = {}): Promise<Blob> {
  const params = buildQuery(query)
  params.delete('page')
  params.delete('page_size')
  return apiFetchBlob(`/consignments/export?${params.toString()}`)
}


export function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
