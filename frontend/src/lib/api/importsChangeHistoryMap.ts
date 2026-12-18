import type {
  ApiChangeHistoryEntry, ApiChildChange, ApiFieldChange,
} from './imports'
import type { MasterOption } from './masters'
import type {
  ChangeHistoryEntry, ChildCollectionDiff, ChildDiffRow, ChildSummaryRow,
  FieldDiff, HistorySection,
} from '@/lib/changeHistory'

type Kind = 'text' | 'date' | 'number' | 'money' | 'master'
type MasterKind = 'branch' | 'supplier' | 'port' | 'agent'

interface FieldMeta {
  section: string
  label: string
  kind: Kind

  master?: MasterKind
}

const SECTION_LABELS: Record<string, string> = {
  consignment: 'Consignment',
  finance: 'Finance',
  shipping: 'Shipping',
  payments: 'Payments',
  'status-remarks': 'Status & Remarks',
  clearance: 'Clearance',
}


const SECTION_ORDER = Object.keys(SECTION_LABELS)


export function fieldLabel(key: string): string {
  return FIELD_META[key]?.label ?? ITEM_META[key]?.label ?? PAYMENT_META[key]?.label ?? key
}

const FIELD_META: Record<string, FieldMeta> = {
  branch_id: { section: 'consignment', label: 'Branch', kind: 'master', master: 'branch' },
  supplier_id: { section: 'consignment', label: 'Supplier', kind: 'master', master: 'supplier' },
  origin: { section: 'consignment', label: 'Country of origin', kind: 'text' },
  currency: { section: 'consignment', label: 'Currency', kind: 'text' },
  consignment_type: { section: 'consignment', label: 'Consignment type', kind: 'text' },
  incoterm: { section: 'consignment', label: 'Incoterm', kind: 'text' },
  po_date: { section: 'consignment', label: 'PO date', kind: 'date' },
  requisition_date: { section: 'consignment', label: 'Requisition date', kind: 'date' },
  required_date: { section: 'consignment', label: 'Required date', kind: 'date' },

  payment_instrument: { section: 'finance', label: 'Payment instrument', kind: 'text' },
  instrument_number: { section: 'finance', label: 'Instrument number', kind: 'text' },
  opening_or_retirement_date: { section: 'finance', label: 'Opening / retirement date', kind: 'date' },
  works: { section: 'finance', label: 'Works', kind: 'text' },
  exchange_rate: { section: 'finance', label: 'Exchange rate', kind: 'number' },
  rate_booked_on: { section: 'finance', label: 'Rate booked on', kind: 'date' },
  rate_source: { section: 'finance', label: 'Rate source', kind: 'text' },

  mode_of_shipment: { section: 'shipping', label: 'Mode of shipment', kind: 'text' },
  loading_port_id: { section: 'shipping', label: 'Port of loading', kind: 'master', master: 'port' },
  delivery_port_id: { section: 'shipping', label: 'Port of delivery', kind: 'master', master: 'port' },
  cargo_readiness_date: { section: 'shipping', label: 'Cargo readiness date', kind: 'date' },
  etd: { section: 'shipping', label: 'ETD', kind: 'date' },
  eta: { section: 'shipping', label: 'ETA', kind: 'date' },
  eta_works: { section: 'shipping', label: 'ETA works', kind: 'date' },

  current_status: { section: 'status-remarks', label: 'Status', kind: 'text' },
  effective_date: { section: 'status-remarks', label: 'Status effective date', kind: 'date' },
  remarks: { section: 'status-remarks', label: 'Remarks', kind: 'text' },

  clearing_agent_id: { section: 'clearance', label: 'Clearing agent', kind: 'master', master: 'agent' },
  gd_number: { section: 'clearance', label: 'GD number', kind: 'text' },
  gd_filing_date: { section: 'clearance', label: 'GD filing date', kind: 'date' },
  free_days_allowed: { section: 'clearance', label: 'Free days allowed', kind: 'number' },
  gate_out_date: { section: 'clearance', label: 'Gate out', kind: 'date' },
  demurrage_or_detention_paid: { section: 'clearance', label: 'Demurrage / detention (PKR)', kind: 'money' },
  container_detention: { section: 'clearance', label: 'Container detention (PKR)', kind: 'money' },
}


const ITEM_META: Record<string, { label: string; kind: Kind }> = {
  item_name: { label: 'Item name', kind: 'text' },
  item_code: { label: 'Item code', kind: 'text' },
  specification: { label: 'Specification', kind: 'text' },
  hs_code: { label: 'H.S. code', kind: 'text' },
  quantity: { label: 'Quantity', kind: 'number' },
  unit_of_measurement: { label: 'Unit of measure', kind: 'text' },
  unit_price: { label: 'Unit price', kind: 'money' },
  batch_no: { label: 'Batch no', kind: 'text' },
  requisition_type: { label: 'Requisition type', kind: 'text' },
  reference_number: { label: 'Reference no', kind: 'text' },
  job_number: { label: 'Job no', kind: 'text' },
  mo_number: { label: 'MO no', kind: 'text' },
  description: { label: 'Description', kind: 'text' },
  net_weight: { label: 'Net weight', kind: 'number' },
  gross_weight: { label: 'Gross weight', kind: 'number' },
  length: { label: 'Length', kind: 'number' },
  width: { label: 'Width', kind: 'number' },
  height: { label: 'Height', kind: 'number' },
  elc: { label: 'ELC', kind: 'money' },
  alc: { label: 'ALC', kind: 'money' },
}

const PAYMENT_META: Record<string, { label: string; kind: Kind }> = {
  retirement_date: { label: 'Date', kind: 'date' },
  value: { label: 'Value', kind: 'money' },
  payment_exchange_rate: { label: 'Exchange rate', kind: 'number' },
  bank_charges: { label: 'Bank charges', kind: 'money' },
  status: { label: 'Status', kind: 'text' },
  bank_reference: { label: 'Reference', kind: 'text' },
}

const ADDENDUM_META: Record<string, { label: string; kind: Kind }> = {
  addendum_date: { label: 'Date', kind: 'date' },
  reference: { label: 'Reference', kind: 'text' },
  value: { label: 'Change to LC value', kind: 'money' },
  description: { label: 'Description', kind: 'text' },
  bank_charges: { label: 'Bank charges', kind: 'money' },
}


export interface HistoryLookups {
  branches: MasterOption[]
  suppliers: MasterOption[]
  ports: MasterOption[]
  agents: MasterOption[]

  itemLabels: Map<number, string>
  paymentLabels: Map<number, string>
  addendumLabels: Map<number, string>
}

export const EMPTY_LOOKUPS: HistoryLookups = {
  branches: [], suppliers: [], ports: [], agents: [],
  itemLabels: new Map(), paymentLabels: new Map(), addendumLabels: new Map(),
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

function masterName(options: MasterOption[], id: unknown): string {
  if (id == null || id === '') return ''
  const found = options.find((o) => o.id === Number(id))
  return found ? found.name : `#${id}`
}

function formatValue(value: unknown, kind: Kind, master: MasterKind | undefined, lookups: HistoryLookups): string {
  if (value == null || value === '') return ''
  switch (kind) {
    case 'date': return formatDate(value)
    case 'number': return formatNumber(value)
    case 'money': return formatMoney(value)
    case 'master':
      switch (master) {
        case 'branch': return masterName(lookups.branches, value)
        case 'supplier': return masterName(lookups.suppliers, value)
        case 'port': return masterName(lookups.ports, value)
        case 'agent': return masterName(lookups.agents, value)
        default: return String(value)
      }
    default:
      return typeof value === 'boolean' ? (value ? 'Yes' : 'No') : String(value)
  }
}


function isFieldChange(value: unknown): value is ApiFieldChange {
  return !!value && typeof value === 'object' && 'new_value' in (value as object)
}


function buildSections(
  fields: Record<string, ApiFieldChange> | undefined,
  lookups: HistoryLookups,
): HistorySection[] {
  const bySection = new Map<string, FieldDiff[]>()

  for (const [column, change] of Object.entries(fields ?? {})) {
    const meta = FIELD_META[column]
    if (!meta || !isFieldChange(change)) continue

    const diffs = bySection.get(meta.section) ?? []
    diffs.push({
      field: column,
      label: meta.label,
      oldValue: formatValue(change.old_value, meta.kind, meta.master, lookups),
      newValue: formatValue(change.new_value, meta.kind, meta.master, lookups),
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
  lookups: HistoryLookups,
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
        oldValue: formatValue(change.old_value, fieldMeta.kind, undefined, lookups),
        newValue: formatValue(change.new_value, fieldMeta.kind, undefined, lookups),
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

function itemSummary(row: Record<string, unknown>): string {
  const name = row.item_name ? String(row.item_name) : ''
  const code = row.item_code ? String(row.item_code) : ''
  const qty = row.quantity != null ? formatNumber(row.quantity) : ''
  const uom = row.unit_of_measurement ? String(row.unit_of_measurement) : ''
  const head = [name, code && `(${code})`].filter(Boolean).join(' ')
  const tail = qty ? `${qty}${uom ? ` ${uom}` : ''}` : ''
  return [head, tail].filter(Boolean).join(' · ')
}

function paymentSummary(row: Record<string, unknown>): string {
  const value = row.value != null ? formatMoney(row.value) : ''
  const status = row.status ? String(row.status) : ''
  const ref = row.bank_reference ? String(row.bank_reference) : ''
  return [value, status, ref].filter(Boolean).join(' · ')
}

function addendumSummary(row: Record<string, unknown>): string {
  const value = row.value != null ? formatMoney(row.value) : ''
  const ref = row.reference ? String(row.reference) : ''
  const desc = row.description ? String(row.description) : ''
  return [value, ref, desc].filter(Boolean).join(' · ')
}

function buildCollections(
  history: ApiChangeHistoryEntry['history'],
  lookups: HistoryLookups,
): ChildCollectionDiff[] {
  const collections: ChildCollectionDiff[] = [
    {
      key: 'items',
      label: 'Items',
      updated: buildChildDiffs(history.items, ITEM_META, 'Item', lookups.itemLabels, lookups),
      added: buildChildSummaries(history.new_items, 'Item', itemSummary, 'item-add'),
      removed: buildChildSummaries(history.deleted_items, 'Item', itemSummary, 'item-rm'),
    },
    {
      key: 'payments',
      label: 'Payments',
      updated: buildChildDiffs(history.payments, PAYMENT_META, 'Payment', lookups.paymentLabels, lookups),
      added: buildChildSummaries(history.new_payments, 'Payment', paymentSummary, 'payment-add'),
      removed: buildChildSummaries(history.deleted_payments, 'Payment', paymentSummary, 'payment-rm'),
    },
    {
      key: 'addenda',
      label: 'Addenda',
      updated: buildChildDiffs(history.addenda, ADDENDUM_META, 'Addendum', lookups.addendumLabels, lookups),
      added: buildChildSummaries(history.new_addenda, 'Addendum', addendumSummary, 'addendum-add'),
      removed: buildChildSummaries(history.deleted_addenda, 'Addendum', addendumSummary, 'addendum-rm'),
    },
  ]

  return collections.filter((c) => c.updated.length || c.added.length || c.removed.length)
}

export function apiToChangeHistoryEntry(
  entry: ApiChangeHistoryEntry,
  lookups: HistoryLookups = EMPTY_LOOKUPS,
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
    sections: buildSections(entry.history?.fields, lookups),
    collections: buildCollections(entry.history ?? {}, lookups),
  }
}
