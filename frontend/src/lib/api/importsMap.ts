import type {
  ApiConsignment, ApiConsignmentItem, ConsignmentPayload,
  ConsignmentItemPayload, ConsignmentPaymentPayload, ConsignmentAddendumPayload,
} from './imports'
import type { MasterOption } from './masters'
import { nameToId } from './masters'
import {
  CONSIGNMENT_STATUSES, CLOSED_STATUS, DRAFT_DEFAULT_VALUES, SUBMITTED,
  emptyItem, emptyPayment, emptyAddendum,
  type ConsignmentDraft, type ConsignmentItem as DraftItem, type Payment as DraftPayment,
  type Addendum as DraftAddendum,
} from '@/features/importsStatus/schema'

function toNumber(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined || value === '') return null
  const n = typeof value === 'number' ? value : Number(value)
  return Number.isFinite(n) ? n : null
}

const CANONICAL_STATUSES = new Set<string>(CONSIGNMENT_STATUSES)

export interface ImportsListItem {
  itemName: string
  placeholderName: string
  itemCode: string
  specification: string
  quantity: number | null
  uom: string
  requisitionType: string | null
  referenceNo: string
  jobNumber: string
  moNumber: string

  effectiveUnitPrice: number | null

  priceBasis: string | null
  hsCode: string | null
  unitPrice: number | null
  netWeight: number | null
  grossWeight: number | null
  length: number | null
  width: number | null
  height: number | null
}

export type PaymentState = 'paid' | 'partial' | 'unpaid' | 'unknown'

export interface ImportsListRow {

  id: number

  systemId: string

  hasPendingAllocation: boolean | null

  batchGroupId: number | null
  batchSequence: number | null

  consignmentNumber: string
  branch: string
  supplier: string
  origin: string
  currency: string
  incoterm: string | null

  works: string | null

  items: ImportsListItem[]
  requisitionSummary: string

  status: string

  statusCanonical: boolean

  requisitionDate: string | null
  requiredDate: string | null
  etd: string | null
  eta: string | null

  etaHistory: string[]

  foreignValue: number | null
  exchangeRate: number | null
  rateDate: string | null
  pkrValue: number | null

  paymentInstrument: string | null
  paymentReference: string | null
  instrumentNo: string | null
  paymentLabel: string
  paymentState: PaymentState

  clearingAgent: string | null
  arrivedAtPort: string | null
  gateOut: string | null
  freeDays: number | null


  recordState: string
  isLocked: boolean
  isClosed: boolean


  sentToLogisticsAt: string | null
  sentToTruckingAt: string | null

  gdNumber: string | null
  gdFilingDate: string | null
  containerDetention: number | null

  outstanding: number | null

  bankCharges: number
  demurrage: number | null

  systemRemarks: string

  userRemarks: string | null
  createdBy: string | null

  isDeleted: boolean
}

function mapItem(item: ApiConsignmentItem): ImportsListItem {
  return {
    itemName: item.item_name ?? '',
    placeholderName: item.placeholder_name ?? '',
    itemCode: item.item_code ?? '',
    specification: item.specification ?? '',
    quantity: toNumber(item.quantity),
    uom: item.unit_of_measurement ?? '',
    requisitionType: item.requisition_type,
    referenceNo: item.reference_number ?? '',
    jobNumber: item.job_number ?? '',
    moNumber: item.mo_number ?? '',
    effectiveUnitPrice: toNumber(item.effective_unit_price),
    priceBasis: item.price_basis ?? null,
    hsCode: item.hs_code,
    unitPrice: toNumber(item.unit_price),
    netWeight: toNumber(item.net_weight),
    grossWeight: toNumber(item.gross_weight),
    length: toNumber(item.length),
    width: toNumber(item.width),
    height: toNumber(item.height),
  }
}


function computeForeignTotal(items: ImportsListItem[]): number | null {
  const priced = items.filter((i) => i.quantity !== null && i.unitPrice !== null)
  if (priced.length === 0) return null
  return priced.reduce((sum, i) => sum + (i.quantity ?? 0) * (i.unitPrice ?? 0), 0)
}


function derivePayment(c: ApiConsignment, foreignValue: number | null) {
  const instrument = c.payment_reference || c.payment_instrument
  const payments = (c.payments ?? []).filter((p) => !p.is_deleted)

  if (payments.length === 0) {
    return {
      state: 'unknown' as PaymentState,
      label: instrument ? `${instrument} · not recorded` : 'Not recorded',
    }
  }

  const paid = payments
    .filter((p) => p.status === 'Paid')
    .reduce((sum, p) => sum + (toNumber(p.value) ?? 0), 0)

  let state: PaymentState = 'unpaid'
  if (paid > 0) state = foreignValue !== null && paid >= foreignValue ? 'paid' : 'partial'

  const noun = instrument ?? 'Payment'
  const label =
    state === 'paid' ? `${noun} settled`
    : state === 'partial' ? `${noun} · partial`
    : `${noun} pending`

  return { state, label }
}

function earliestLineDate(
  c: ApiConsignment,
  key: 'requisition_date' | 'required_date',
): string | null {
  const dates = (c.items ?? [])
    .filter((i) => !i.is_deleted)
    .map((i) => i[key])
    .filter((d): d is string => !!d)
    .sort()
  return dates[0] ?? null
}

export function apiToRow(c: ApiConsignment): ImportsListRow {
  const items = (c.items ?? []).filter((i) => !i.is_deleted).map(mapItem)

  const reqTypes = [...new Set(items.map((i) => i.requisitionType).filter((t): t is string => !!t))]
  const requisitionSummary = reqTypes.length ? reqTypes.join(' + ') : '—'

  const foreignValue = toNumber(c.foreign_total) ?? computeForeignTotal(items)
  const exchangeRate = toNumber(c.exchange_rate)
  const storedPkr = toNumber(c.pkr_total)
  const pkrValue =
    storedPkr ?? (foreignValue !== null && exchangeRate !== null ? foreignValue * exchangeRate : null)

  const revisions = (c.eta_revisions ?? []).filter((r) => r.eta_type === 'eta')
  const etaHistory: string[] = []
  revisions.forEach((r, index) => {
    if (index === 0 && r.previous_eta) etaHistory.push(r.previous_eta)
    if (r.new_eta) etaHistory.push(r.new_eta)
  })

  const arrivedAtPort =
    (c.status_updates ?? []).find((s) => s.new_status === 'Arrived at Port')?.effective_date ?? null

  const status = c.current_status ?? ''
  const payment = derivePayment(c, foreignValue)

  const payments = (c.payments ?? []).filter((p) => !p.is_deleted)
  const paidTotal = payments
    .filter((p) => p.status === 'Paid')
    .reduce((sum, p) => sum + (toNumber(p.value) ?? 0), 0)
  const outstanding = foreignValue !== null ? Math.max(foreignValue - paidTotal, 0) : null
  const bankCharges = payments.reduce((sum, p) => sum + (toNumber(p.bank_charges) ?? 0), 0)

  return {
    id: c.id,
    systemId: String(c.id),
    consignmentNumber: c.consignment_number ?? '',
    hasPendingAllocation: c.has_pending_allocation ?? null,
    batchGroupId: c.batch_group_id ?? null,
    batchSequence: c.batch_sequence ?? null,
    branch: c.branch?.name ?? '—',
    supplier: c.supplier?.name ?? '—',
    origin: c.origin ?? '—',
    currency: c.currency ?? '',
    incoterm: c.incoterm,
    works: c.works,

    items,
    requisitionSummary,

    status,
    statusCanonical: CANONICAL_STATUSES.has(status),

    requisitionDate: earliestLineDate(c, 'requisition_date'),
    requiredDate: c.required_date,
    etd: c.etd,
    eta: c.eta,
    etaHistory,

    foreignValue,
    exchangeRate,
    rateDate: c.rate_booked_on,
    pkrValue,

    paymentInstrument: c.payment_instrument,
    paymentReference: c.payment_reference ?? null,
    instrumentNo: c.instrument_number,
    paymentLabel: payment.label,
    paymentState: payment.state,

    clearingAgent: c.clearing_agent?.name ?? null,
    arrivedAtPort,
    gateOut: c.gate_out_date,
    freeDays: c.free_days_allowed,

    recordState: c.record_state,
    isLocked: c.is_locked,
    isDeleted: !!c.is_deleted,
    isClosed: status === CLOSED_STATUS,

    sentToLogisticsAt: c.sent_to_logistics_at ?? null,
    sentToTruckingAt: c.sent_to_trucking_at ?? null,

    gdNumber: c.gd_number,
    gdFilingDate: c.gd_filing_date,
    containerDetention: toNumber(c.container_detention),
    outstanding,
    bankCharges,
    demurrage: toNumber(c.demurrage_or_detention_paid),
    systemRemarks: c.system_remarks ?? '',
    userRemarks: c.remarks,
    createdBy: c.created_by,
  }
}


const dayDiff = (from: string, to: string) =>
  Math.round((+new Date(to) - +new Date(from)) / 86_400_000)


export const slippageDays = (r: ImportsListRow) =>
  r.etaHistory.length && r.eta ? dayDiff(r.etaHistory[0], r.eta) : null


export const requiredDelayDays = (r: ImportsListRow) =>
  r.requiredDate && r.eta ? dayDiff(r.requiredDate, r.eta) : null


export const daysAtPort = (r: ImportsListRow) =>
  r.arrivedAtPort ? dayDiff(r.arrivedAtPort, r.gateOut ?? new Date().toISOString().slice(0, 10)) : null

export const freeDaysLeft = (r: ImportsListRow) => {
  const at = daysAtPort(r)
  return at === null || r.freeDays === null ? null : r.freeDays - at
}


const CONSIGNMENT_TYPE_TO_API: Record<string, string> = { efs: 'EFS', regular: 'Regular import' }
const CONSIGNMENT_TYPE_FROM_API: Record<string, string> = { EFS: 'efs', 'Regular import': 'regular' }

const REQ_TYPE_TO_API: Record<string, string> = { store: 'Store', engineering: 'Engineering', others: 'Others' }
const REQ_TYPE_FROM_API: Record<string, string> = { Store: 'store', Engineering: 'engineering', Others: 'others' }


function strOrUndef(v: string | undefined | null): string | undefined {
  const t = v?.trim()
  return t ? t : undefined
}


function toFiniteNumber(v: unknown): number | undefined {
  if (v === '' || v === null || v === undefined) return undefined
  const n = typeof v === 'number' ? v : Number(v)
  return Number.isFinite(n) ? n : undefined
}


function numGe0(v: unknown): number | undefined {
  return toFiniteNumber(v)
}


function numGt0(v: unknown): number | undefined {
  const n = toFiniteNumber(v)
  return n === undefined || n <= 0 ? undefined : n
}

function itemToPayload(item: DraftItem): ConsignmentItemPayload {
  return {
    id: item.backendId ?? null,
    order_item_id: item.orderItemId ?? null,
    ordered_quantity: numGt0(item.orderedQuantity),
    item_name: strOrUndef(item.itemName),
    placeholder_name: strOrUndef(item.placeholderName),
    item_code: strOrUndef(item.itemCode),
    hs_code: strOrUndef(item.hsCode),
    specification: strOrUndef(item.specification),
    quantity: numGt0(item.quantity),
    unit_of_measurement: strOrUndef(item.uom),
    batch_no: strOrUndef(item.batchNo),
    requisition_type: item.requisitionType ? REQ_TYPE_TO_API[item.requisitionType] : undefined,
    price_basis: item.priceBasis ?? 'quantity',
    unit_price: numGt0(item.foreignUnitPrice),
    weight_unit_price: numGt0(item.weightUnitPrice),
    unit_weight: numGt0(item.unitWeight),
    net_weight: numGe0(item.netWeight),
    gross_weight: numGe0(item.grossWeight),
    length: numGe0(item.length),
    width: numGe0(item.width),
    height: numGe0(item.height),
    reference_number: strOrUndef(item.referenceNo),
    job_number: strOrUndef(item.jobNo),
    mo_number: strOrUndef(item.moNo),
    description: strOrUndef(item.othersDescription),
  }
}

function paymentToPayload(payment: DraftPayment): ConsignmentPaymentPayload {
  return {
    id: payment.backendId ?? null,
    retirement_date: strOrUndef(payment.date),
    value: numGt0(payment.value),
    payment_exchange_rate: numGt0(payment.exchangeRate),
    bank_charges: numGe0(payment.bankCharges),
    status: payment.status,
    bank_reference: strOrUndef(payment.reference),
  }
}

function addendumToPayload(addendum: DraftAddendum): ConsignmentAddendumPayload {
  return {
    id: addendum.backendId ?? null,
    addendum_date: strOrUndef(addendum.date),
    value: toFiniteNumber(addendum.value),
    description: strOrUndef(addendum.description),
    bank_charges: numGe0(addendum.bankCharges),
    reference: strOrUndef(addendum.reference),
  }
}

export interface WizardMasters {
  branches: MasterOption[]
  suppliers: MasterOption[]
  agents: MasterOption[]
}


export function draftToPayload(draft: ConsignmentDraft, masters: WizardMasters): ConsignmentPayload {
  const today = new Date().toISOString().slice(0, 10)

  return {
    branch_id: nameToId(masters.branches, draft.branch),
    supplier_id: nameToId(masters.suppliers, draft.supplier),
    origin: strOrUndef(draft.origin),
    currency: strOrUndef(draft.currency),
    consignment_type: draft.consignmentType ? CONSIGNMENT_TYPE_TO_API[draft.consignmentType] : undefined,
    incoterm: strOrUndef(draft.incoterm),
    po_date: strOrUndef(draft.poDate),
    requisition_date: strOrUndef(draft.requisitionDate),
    required_date: strOrUndef(draft.requiredDate),

    payment_instrument: strOrUndef(draft.paymentInstrument),
    instrument_number: strOrUndef(draft.instrumentNo),
    opening_or_retirement_date: strOrUndef(draft.instrumentDate),
    exchange_rate: numGe0(draft.exchangeRate),
    rate_booked_on: strOrUndef(draft.rateDate),
    rate_source: strOrUndef(draft.rateSource),
    insurance_amount: numGe0(draft.insuranceAmount),

    mode_of_shipment: strOrUndef(draft.modeOfShipment),
    loading_port_id: draft.portOfLoadingId,
    delivery_port_id: draft.portOfDeliveryId,
    cargo_readiness_date: strOrUndef(draft.readinessDate),
    etd: strOrUndef(draft.etd),
    eta: strOrUndef(draft.eta),
    eta_works: strOrUndef(draft.etaWorks),

    current_status: strOrUndef(draft.status),
    effective_date: draft.status ? today : undefined,
    remarks: strOrUndef(draft.userRemarks),

    clearing_agent_id: nameToId(masters.agents, draft.clearingAgent),
    gd_number: strOrUndef(draft.gdNumber),
    gd_filing_date: strOrUndef(draft.gdDate),
    free_days_allowed: numGe0(draft.freeDays),
    gate_out_date: strOrUndef(draft.gateOutDate),
    demurrage_or_detention_paid: numGe0(draft.demurrageCost),
    container_detention: numGe0(draft.containerDetention),

    items: draft.items.map(itemToPayload),
    payments: draft.payments.map(paymentToPayload),
    addenda: draft.addenda.map(addendumToPayload),
  }
}


function syncBackendIds<T extends { backendId?: number }>(
  formRows: T[],
  responseRows: { id: number }[],
): T[] {
  const claimed = new Set(formRows.map((r) => r.backendId).filter((id): id is number => id !== undefined))
  const unclaimed = responseRows.filter((r) => !claimed.has(r.id))

  let next = 0
  return formRows.map((row) => {
    if (row.backendId !== undefined) return row
    const match = unclaimed[next]
    next += 1
    return match ? { ...row, backendId: match.id } : row
  })
}

export function syncItemBackendIds(items: DraftItem[], responseItems: ApiConsignmentItem[]): DraftItem[] {
  return syncBackendIds(items, responseItems)
}

export function syncPaymentBackendIds(payments: DraftPayment[], responsePayments: { id: number }[]): DraftPayment[] {
  return syncBackendIds(payments, responsePayments)
}

export function syncAddendumBackendIds(addenda: DraftAddendum[], responseAddenda: { id: number }[]): DraftAddendum[] {
  return syncBackendIds(addenda, responseAddenda)
}


export function apiToDraft(c: ApiConsignment): ConsignmentDraft {
  return {
    ...DRAFT_DEFAULT_VALUES,
    systemId: String(c.id),
    consignmentNumber: c.consignment_number ?? '',

    branch: c.branch?.name ?? '',
    supplier: c.supplier?.name ?? '',
    origin: c.origin ?? '',
    currency: c.currency ?? '',
    consignmentType: (c.consignment_type ? (CONSIGNMENT_TYPE_FROM_API[c.consignment_type] ?? '') : '') as ConsignmentDraft['consignmentType'],
    incoterm: (c.incoterm ?? '') as ConsignmentDraft['incoterm'],
    poDate: c.po_date ?? '',
    requisitionDate: earliestLineDate(c, 'requisition_date') ?? '',
    requiredDate: c.required_date ?? '',

    items: (c.items ?? []).filter((i) => !i.is_deleted).map((item, i) => {
      const allocationLine = item.order_item_id != null
        ? (c.allocation ?? []).find((a) => a.order_item_id === item.order_item_id)
        : undefined
      const orderedQuantity = allocationLine
        ? (toNumber(allocationLine.ordered_quantity) ?? undefined)
        : (toNumber(item.quantity) ?? undefined)

      return {
        ...emptyItem(`item-${c.id}-${item.id ?? i}`),
        backendId: item.id,
        orderItemId: item.order_item_id ?? undefined,
        priceBasis: (item.price_basis === 'weight' ? 'weight' : 'quantity'),
        weightUnitPrice: toNumber(item.weight_unit_price) ?? undefined,
        unitWeight: toNumber(item.unit_weight) ?? undefined,
        orderedQuantity,
        requisitionType: (item.requisition_type ? (REQ_TYPE_FROM_API[item.requisition_type] ?? undefined) : undefined) as DraftItem['requisitionType'],
        referenceNo: item.reference_number ?? '',
        jobNo: item.job_number ?? '',
        moNo: item.mo_number ?? '',
        othersDescription: item.description ?? '',
        itemId: item.item_id != null ? String(item.item_id) : '',
        itemName: item.item_name ?? '',
        placeholderName: item.placeholder_name ?? '',
        itemCode: item.item_code ?? '',
        specification: item.specification ?? '',
        quantity: toNumber(item.quantity) ?? undefined,
        uom: item.unit_of_measurement ?? '',
        batchNo: item.batch_no ?? '',
        hsCode: item.hs_code ?? '',
        foreignUnitPrice: toNumber(item.unit_price) ?? undefined,
        netWeight: toNumber(item.net_weight) ?? undefined,
        grossWeight: toNumber(item.gross_weight) ?? undefined,
        length: toNumber(item.length) ?? undefined,
        width: toNumber(item.width) ?? undefined,
        height: toNumber(item.height) ?? undefined,
      }
    }),

    paymentInstrument: (c.payment_instrument ?? '') as ConsignmentDraft['paymentInstrument'],
    instrumentNo: c.instrument_number ?? '',
    instrumentDate: c.opening_or_retirement_date ?? '',
    exchangeRate: toNumber(c.exchange_rate) ?? undefined,
    rateDate: c.rate_booked_on ?? '',
    rateSource: c.rate_source ?? '',
    insuranceAmount: toNumber(c.insurance_amount) ?? undefined,

    modeOfShipment: (c.mode_of_shipment ?? '') as ConsignmentDraft['modeOfShipment'],
    portOfLoading: c.loading_port?.name ?? '',
    portOfLoadingId: c.loading_port?.id ?? undefined,
    portOfDelivery: c.delivery_port?.name ?? '',
    portOfDeliveryId: c.delivery_port?.id ?? undefined,
    readinessDate: c.cargo_readiness_date ?? '',
    etd: c.etd ?? '',
    eta: c.eta ?? '',
    etaWorks: c.eta_works ?? '',
    etaRevisions: (c.eta_revisions ?? [])
      .filter((r) => r.eta_type === 'eta')
      .map((r) => ({
        id: String(r.id),
        from: r.previous_eta ?? '',
        to: r.new_eta ?? '',
        reason: r.cause_of_revision ?? '',
        changedBy: '',
        changedAt: '',
      })),

    payments: (c.payments ?? []).filter((p) => !p.is_deleted).map((payment, i) => ({
      ...emptyPayment(`pay-${c.id}-${payment.id ?? i}`),
      backendId: payment.id,
      date: payment.retirement_date ?? '',
      value: toNumber(payment.value) ?? undefined,
      exchangeRate: toNumber(payment.payment_exchange_rate) ?? undefined,
      status: (payment.status === 'Paid' ? 'Paid' : 'Unpaid'),
      reference: payment.bank_reference ?? '',
      bankCharges: toNumber(payment.bank_charges) ?? undefined,
    })),

    addenda: (c.addenda ?? []).filter((a) => !a.is_deleted).map((addendum, i) => ({
      ...emptyAddendum(`add-${c.id}-${addendum.id ?? i}`),
      backendId: addendum.id,
      date: addendum.addendum_date ?? '',
      reference: addendum.reference ?? '',
      value: toNumber(addendum.value) ?? undefined,
      description: addendum.description ?? '',
      bankCharges: toNumber(addendum.bank_charges) ?? undefined,
    })),

    status: (c.current_status ?? '') as ConsignmentDraft['status'],
    statusHistory: (c.status_updates ?? []).map((s) => ({
      id: String(s.id),
      from: s.previous_status,
      to: (s.new_status ?? '') as ConsignmentDraft['statusHistory'][number]['to'],
      effectiveDate: s.effective_date ?? '',
      note: s.remarks ?? '',
      changedBy: '',
      changedAt: '',
    })),
    systemRemarks: c.system_remarks ?? '',
    userRemarks: c.remarks ?? '',

    clearingAgent: c.clearing_agent?.name ?? '',
    gdNumber: c.gd_number ?? '',
    gdDate: c.gd_filing_date ?? '',
    freeDays: c.free_days_allowed ?? undefined,
    gateOutDate: c.gate_out_date ?? '',
    demurrageCost: toNumber(c.demurrage_or_detention_paid) ?? undefined,
    containerDetention: toNumber(c.container_detention) ?? undefined,

    recordState: c.record_state === SUBMITTED ? SUBMITTED : DRAFT_DEFAULT_VALUES.recordState,
    isDeleted: c.is_deleted,
    createdBy: c.created_by ?? '',
  }
}
