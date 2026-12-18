import type {
  ApiLogisticsHistoryEntry, ApiChildChange, ApiFieldChange, ApiJobChange,
} from './logistics'
import type {
  ChangeHistoryEntry, ChildCollectionDiff, ChildDiffRow, ChildSummaryRow,
  FieldDiff, HistorySection,
} from '@/lib/changeHistory'
import { DOCUMENT_ITEMS } from '@/features/logisticsStatus/schema'

type Kind = 'text' | 'date' | 'number' | 'money' | 'bool'

interface FieldMeta {
  section: string
  label: string
  kind: Kind
}

const SECTION_LABELS: Record<string, string> = {
  order: 'Order',
  packing: 'Packing',
  shipping: 'Shipping',
  expenditures: 'Expenditures',
  status: 'Status & Remarks',
  documentation: 'Documentation',
}


const SECTION_ORDER = Object.keys(SECTION_LABELS)

const FIELD_META: Record<string, FieldMeta> = {
  order_type: { section: 'order', label: 'Order type', kind: 'text' },
  department: { section: 'order', label: 'Department', kind: 'text' },
  shipment_mode: { section: 'order', label: 'Shipment mode', kind: 'text' },
  origin_country: { section: 'order', label: 'Country of origin', kind: 'text' },
  origin_city: { section: 'order', label: 'City', kind: 'text' },
  origin_province: { section: 'order', label: 'Province', kind: 'text' },
  customer_name: { section: 'order', label: 'Customer', kind: 'text' },
  mo_no: { section: 'order', label: 'MO no.', kind: 'text' },
  batch_no: { section: 'order', label: 'Batch no.', kind: 'number' },
  batch_label: { section: 'order', label: 'Batch label', kind: 'text' },
  incoterm: { section: 'order', label: 'Incoterm', kind: 'text' },
  first_rfd_date: { section: 'order', label: 'First RFD', kind: 'date' },
  actual_rfd_date: { section: 'order', label: 'Actual RFD', kind: 'date' },

  packing_works: { section: 'packing', label: 'Packing works', kind: 'text' },
  colour_code: { section: 'packing', label: 'Colour code', kind: 'text' },
  target_packing_date: { section: 'packing', label: 'Target packing date', kind: 'date' },
  packing_date: { section: 'packing', label: 'Packing date', kind: 'date' },
  target_packing_material_mfg_date: { section: 'packing', label: 'Target packing material mfg date', kind: 'date' },
  actual_packing_material_mfg_date: { section: 'packing', label: 'Actual packing material mfg date', kind: 'date' },
  quoted_packing_cost: { section: 'packing', label: 'Quoted packing cost', kind: 'money' },
  packing_status: { section: 'packing', label: 'Packing status', kind: 'text' },

  pol: { section: 'shipping', label: 'Port of loading', kind: 'text' },
  pod: { section: 'shipping', label: 'Port of discharge', kind: 'text' },
  shipping_line: { section: 'shipping', label: 'Shipping line', kind: 'text' },
  clearing_agent: { section: 'shipping', label: 'Clearing agent', kind: 'text' },
  booking_no: { section: 'shipping', label: 'Booking no.', kind: 'text' },
  port_in_date: { section: 'shipping', label: 'Port-in date', kind: 'date' },
  etd_sailing_date: { section: 'shipping', label: 'ETD / sailing date', kind: 'date' },
  cro_arrival_date: { section: 'shipping', label: 'CRO arrival date', kind: 'date' },
  actual_arrival_date: { section: 'shipping', label: 'Actual arrival date', kind: 'date' },
  hub_arrival_date: { section: 'shipping', label: 'HUB arrival date', kind: 'date' },
  hub_stayed_days: { section: 'shipping', label: 'HUB stayed (days)', kind: 'number' },
  cc_docs_date: { section: 'shipping', label: 'C.C. docs date', kind: 'date' },
  shipping_agent: { section: 'shipping', label: 'Shipping agent', kind: 'text' },
  cut_off_date: { section: 'shipping', label: 'Cut off date', kind: 'date' },
  stuffing_location: { section: 'shipping', label: 'Stuffing location', kind: 'text' },
  pickup_from: { section: 'shipping', label: 'Pick-up from', kind: 'text' },
  vessel_voyage: { section: 'shipping', label: 'Vessel / voyage', kind: 'text' },

  packing_cost: { section: 'packing', label: 'Actual packing cost', kind: 'money' },
  transportation_charges: { section: 'expenditures', label: 'Transportation charges', kind: 'money' },
  container_detention: { section: 'expenditures', label: 'Container detention', kind: 'money' },
  insurance: { section: 'expenditures', label: 'Insurance', kind: 'money' },
  trucking_lhr_to_khi: { section: 'expenditures', label: 'Trucking LHR→KHI', kind: 'money' },
  fumigation_cost: { section: 'expenditures', label: 'Fumigation cost', kind: 'money' },
  lashing: { section: 'expenditures', label: 'Lashing', kind: 'money' },
  hub_charges: { section: 'expenditures', label: 'HUB charges', kind: 'money' },
  hub_container_movement: { section: 'expenditures', label: 'HUB container movement', kind: 'money' },
  custom_clearance_charges: { section: 'expenditures', label: 'Custom clearance charges', kind: 'money' },
  port_charges: { section: 'expenditures', label: 'Port charges', kind: 'money' },
  dhl_charges: { section: 'expenditures', label: 'DHL charges', kind: 'money' },
  sea_air_freight: { section: 'expenditures', label: 'Sea/air freight (actual)', kind: 'money' },
  quoted_sea_freight: { section: 'expenditures', label: 'Quoted sea/air freight', kind: 'money' },
  fob_charges: { section: 'expenditures', label: 'FOB charges', kind: 'money' },
  lolo_yard_charges: { section: 'expenditures', label: 'LOLO + Yard Charges', kind: 'money' },
  dump_at_yard: { section: 'expenditures', label: 'Dump At Yard', kind: 'money' },
  dumping_freight: { section: 'expenditures', label: 'Dumping Freight', kind: 'money' },
  weighment_charges: { section: 'expenditures', label: 'Weighment Charges', kind: 'money' },
  loading_unloading_charges: { section: 'expenditures', label: 'Loading / Unloading / Stuffing / Lifters', kind: 'money' },
  port_return_charges: { section: 'expenditures', label: 'Port Return Charges', kind: 'money' },
  port_storage_charges: { section: 'expenditures', label: 'Port Storage Charges', kind: 'money' },

  current_status: { section: 'status', label: 'Status', kind: 'text' },
  gate_out_date: { section: 'status', label: 'Gate out', kind: 'date' },
  sent_to_trucking: { section: 'status', label: 'Sent to trucking', kind: 'bool' },

  bank_name: { section: 'documentation', label: 'Bank name', kind: 'text' },
  payment_term: { section: 'documentation', label: 'Payment term', kind: 'text' },
  ...Object.fromEntries(DOCUMENT_ITEMS.map((d) =>
    [d.api, { section: 'documentation', label: d.label, kind: 'text' } satisfies FieldMeta])),
}

const JOB_META: Record<string, { label: string; kind: Kind }> = {
  job_no: { label: 'Job no.', kind: 'text' },
  component_detail: { label: 'Component detail', kind: 'text' },
}

const JOB_ITEM_META: Record<string, { label: string; kind: Kind }> = {
  item_name: { label: 'Item name', kind: 'text' },
  quantity: { label: 'Quantity', kind: 'number' },
  net_weight: { label: 'Net weight', kind: 'number' },
}

const PACKAGE_META: Record<string, { label: string; kind: Kind }> = {
  box_weight: { label: 'Box weight', kind: 'number' },
  box_length: { label: 'Box length (in)', kind: 'number' },
  box_width: { label: 'Box width (in)', kind: 'number' },
  box_height: { label: 'Box height (in)', kind: 'number' },
}

const CONTAINER_META: Record<string, { label: string; kind: Kind }> = {
  container_no: { label: 'Container no.', kind: 'text' },
  container_type: { label: 'Container type', kind: 'text' },
}

const DATE_FMT = new Intl.DateTimeFormat('en-US', { day: 'numeric', month: 'short', year: 'numeric' })

function formatDate(value: unknown): string {
  if (value == null || value === '') return ''
  const iso = String(value).slice(0, 10)
  const d = new Date(`${iso}T00:00:00Z`)
  return Number.isNaN(+d) ? String(value) : DATE_FMT.format(d)
}


function formatNumber(value: unknown): string {
  if (value == null || value === '') return ''
  const n = Number(value)
  return Number.isFinite(n) ? String(n) : String(value)
}

const MONEY_FMT = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 })

function formatMoney(value: unknown): string {
  if (value == null || value === '') return ''
  const n = Number(value)
  return Number.isFinite(n) ? MONEY_FMT.format(n) : String(value)
}

function formatValue(value: unknown, kind: Kind): string {
  if (value == null || value === '') return ''
  switch (kind) {
    case 'date': return formatDate(value)
    case 'number': return formatNumber(value)
    case 'money': return formatMoney(value)
    case 'bool': return value ? 'Yes' : 'No'
    default:
      if (Array.isArray(value)) return value.map(String).join(', ')
      return typeof value === 'boolean' ? (value ? 'Yes' : 'No') : String(value)
  }
}


function isFieldChange(value: unknown): value is ApiFieldChange {
  return !!value && typeof value === 'object' && 'new_value' in (value as object)
}

function buildSections(fields: Record<string, ApiFieldChange> | undefined): HistorySection[] {
  const bySection = new Map<string, FieldDiff[]>()

  for (const [column, change] of Object.entries(fields ?? {})) {
    const meta = FIELD_META[column]
    if (!meta || !isFieldChange(change)) continue

    const diffs = bySection.get(meta.section) ?? []
    diffs.push({
      field: column,
      label: meta.label,
      oldValue: formatValue(change.old_value, meta.kind),
      newValue: formatValue(change.new_value, meta.kind),
    })
    bySection.set(meta.section, diffs)
  }

  return SECTION_ORDER
    .filter((key) => bySection.has(key))
    .map((key) => ({ key, label: SECTION_LABELS[key], fields: bySection.get(key)! }))
}

function buildChildDiffs(
  rows: ApiChildChange[] | undefined,
  meta: Record<string, { label: string; kind: Kind }>,
  noun: string,
  labels: Map<number, string>,
): ChildDiffRow[] {
  const out: ChildDiffRow[] = []

  for (const row of rows ?? []) {
    const changes: FieldDiff[] = []

    for (const [column, change] of Object.entries(row)) {
      const fieldMeta = meta[column]
      if (!fieldMeta || !isFieldChange(change)) continue
      changes.push({
        field: column,
        label: fieldMeta.label,
        oldValue: formatValue(change.old_value, fieldMeta.kind),
        newValue: formatValue(change.new_value, fieldMeta.kind),
      })
    }

    if (!changes.length) continue

    const id = typeof row.id === 'number' ? row.id : undefined
    out.push({
      id: `${noun}-${id ?? out.length}`,
      label: (id != null && labels.get(id)) || `${noun} #${id ?? '?'}`,
      changes,
    })
  }

  return out
}

function buildChildSummaries(
  rows: Record<string, unknown>[] | undefined,
  noun: string,
  summarise: (row: Record<string, unknown>) => string,
  prefix: string,
): ChildSummaryRow[] {
  return (rows ?? []).map((row, i) => ({
    id: `${prefix}-${row.id ?? i}`,
    label: `${noun} ${row.id != null ? `#${row.id}` : i + 1}`,
    summary: summarise(row) || '(no details recorded)',
  }))
}

function jobSummary(row: Record<string, unknown>): string {
  const detail = row.component_detail ? String(row.component_detail) : ''
  const job = row.job_no ? `job ${row.job_no}` : ''
  const itemCount = Array.isArray(row.items) ? row.items.length : undefined
  const items = itemCount != null ? `${itemCount} item${itemCount === 1 ? '' : 's'}` : ''
  return [detail, job, items].filter(Boolean).join(' · ')
}

function jobItemSummary(row: Record<string, unknown>): string {
  const name = row.item_name ? String(row.item_name) : ''
  const qty = row.quantity != null ? `×${formatNumber(row.quantity)}` : ''
  return [name, qty].filter(Boolean).join(' · ')
}

function packageSummary(row: Record<string, unknown>): string {
  const no = row.package_no ? String(row.package_no) : ''
  const box = row.box_weight != null && row.box_weight !== '' ? `box ${formatNumber(row.box_weight)} kg` : ''
  return [no, box].filter(Boolean).join(' · ')
}

function containerSummary(row: Record<string, unknown>): string {
  const no = row.container_no ? String(row.container_no) : ''
  const type = row.container_type ? String(row.container_type) : ''
  return [no, type].filter(Boolean).join(' · ')
}


export interface LogisticsHistoryLookups {
  jobLabels: Map<number, string>
  packageLabels: Map<number, string>
  containerLabels: Map<number, string>
}

export const EMPTY_LOOKUPS: LogisticsHistoryLookups = {
  jobLabels: new Map(), packageLabels: new Map(), containerLabels: new Map(),
}


function buildNestedItemDiffs(
  jobs: ApiJobChange[] | undefined,
  jobLabels: Map<number, string>,
): ChildDiffRow[] {
  const out: ChildDiffRow[] = []
  for (const jobRow of jobs ?? []) {
    const jobId = typeof jobRow.id === 'number' ? jobRow.id : undefined
    const jobLabel = (jobId != null && jobLabels.get(jobId)) || `Job #${jobId ?? '?'}`
    for (const row of buildChildDiffs(jobRow.items, JOB_ITEM_META, 'Item', new Map())) {
      out.push({ ...row, label: `${row.label} (${jobLabel})` })
    }
  }
  return out
}

function buildNestedItemSummaries(
  jobs: ApiJobChange[] | undefined,
  key: 'new_items' | 'deleted_items',
  jobLabels: Map<number, string>,
  prefix: string,
): ChildSummaryRow[] {
  const out: ChildSummaryRow[] = []
  for (const jobRow of jobs ?? []) {
    const jobId = typeof jobRow.id === 'number' ? jobRow.id : undefined
    const jobLabel = (jobId != null && jobLabels.get(jobId)) || `Job #${jobId ?? '?'}`
    const rows = jobRow[key] as Record<string, unknown>[] | undefined
    for (const s of buildChildSummaries(rows, 'Item', jobItemSummary, `${prefix}-${jobId ?? 'x'}`)) {
      out.push({ ...s, label: `${s.label} (${jobLabel})` })
    }
  }
  return out
}

function buildCollections(
  history: ApiLogisticsHistoryEntry['history'],
  lookups: LogisticsHistoryLookups,
): ChildCollectionDiff[] {
  const collections: ChildCollectionDiff[] = [
    {
      key: 'jobs',
      label: 'Jobs',
      updated: buildChildDiffs(history.jobs, JOB_META, 'Job', lookups.jobLabels),
      added: buildChildSummaries(history.new_jobs, 'Job', jobSummary, 'job-add'),
      removed: buildChildSummaries(history.deleted_jobs, 'Job', jobSummary, 'job-rm'),
    },
    {
      key: 'job_items',
      label: 'Items',
      updated: buildNestedItemDiffs(history.jobs, lookups.jobLabels),
      added: buildNestedItemSummaries(history.jobs, 'new_items', lookups.jobLabels, 'item-add'),
      removed: buildNestedItemSummaries(history.jobs, 'deleted_items', lookups.jobLabels, 'item-rm'),
    },
    {
      key: 'packages',
      label: 'Packages',
      updated: buildChildDiffs(history.packages, PACKAGE_META, 'Package', lookups.packageLabels),
      added: buildChildSummaries(history.new_packages, 'Package', packageSummary, 'pkg-add'),
      removed: buildChildSummaries(history.deleted_packages, 'Package', packageSummary, 'pkg-rm'),
    },
    {
      key: 'containers',
      label: 'Containers',
      updated: buildChildDiffs(history.containers, CONTAINER_META, 'Container', lookups.containerLabels),
      added: buildChildSummaries(history.new_containers, 'Container', containerSummary, 'cnt-add'),
      removed: buildChildSummaries(history.deleted_containers, 'Container', containerSummary, 'cnt-rm'),
    },
  ]

  return collections.filter((c) => c.updated.length || c.added.length || c.removed.length)
}

export function apiToChangeHistoryEntry(
  entry: ApiLogisticsHistoryEntry,
  lookups: LogisticsHistoryLookups = EMPTY_LOOKUPS,
): ChangeHistoryEntry {
  return {
    id: String(entry.id),
    recordId: String(entry.consignment_id),
    changeType: entry.change_type === 'update' ? 'Update' : 'Delete',
    changedBy: entry.changed_by ?? 'Unknown user',
    changedById: entry.changed_by_id != null ? String(entry.changed_by_id) : '',
    changedAt: entry.changed_at ?? '',
    isReverted: entry.is_reverted,
    revertedBy: entry.reverted_by ?? undefined,
    revertedAt: entry.reverted_at ?? undefined,
    isRevert: entry.is_revert,
    sections: buildSections(entry.history?.fields),
    collections: buildCollections(entry.history ?? {}, lookups),
  }
}
