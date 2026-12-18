import { z } from 'zod'

/* ------------------------------------------------------------------ */
/* Enumerations                                                        */
/* ------------------------------------------------------------------ */


export const CONSIGNMENT_STATUSES = [

  'Pending to be order',
  'TT/LC in Process',
  'Under Production',

  'Under Inspection',
  'Ready Awaiting Sailing',
  'In Transit',
  'Arrived at Port',
  'Under Custom Clearance',
  'Under Examination',
  'Under Assessment',

  'Under De-Stuffing',

  'Assigned to Gate Out',
  'Arrived at HUB',
  'On Road',
  'Arrived at Works',

  'Order Cancelled',
] as const
export type ConsignmentStatus = (typeof CONSIGNMENT_STATUSES)[number]


export const CLOSED_STATUS: ConsignmentStatus = 'Arrived at Works'


export const CANCELLED_STATUS: ConsignmentStatus = 'Order Cancelled'

export const REQUISITION_TYPES = ['store', 'engineering', 'others'] as const
export type RequisitionType = (typeof REQUISITION_TYPES)[number]

export const CONSIGNMENT_TYPES = ['efs', 'regular'] as const

export const INCOTERMS = ['FOB', 'CIF', 'CFR', 'EXW', 'DAP'] as const
export const PAYMENT_INSTRUMENTS = ['LC', 'Adv', 'DP', 'CAD'] as const
export type PaymentInstrument = (typeof PAYMENT_INSTRUMENTS)[number]

export const SHIPMENT_MODES = ['Sea freight FCL', 'Sea freight LCL', 'Air freight', 'Land/courier'] as const
export const PAYMENT_STATUSES = ['Paid', 'Unpaid'] as const

export const RATE_SOURCES = ['Bank LC opening rate', 'Bank TT rate', 'SBP inter bank', 'Contract/agreed rate'] as const

export const UNITS_OF_MEASURE = [
  'Pcs', 'Set', 'Pair', 'Roll', 'Box', 'Carton', 'Drum', 'Pallet',
  'Kg', 'Gram', 'Ton', 'Lb',
  'Metre', 'Centimetre', 'Foot', 'Inch',
  'Sq. metre', 'Cu. metre', 'Litre',
] as const


export const REQUISITION_FIELDS: Record<RequisitionType, Array<'referenceNo' | 'jobNo' | 'moNo' | 'othersDescription'>> = {
  store: ['referenceNo'],
  engineering: ['referenceNo', 'jobNo', 'moNo'],
  others: ['othersDescription'],
}

/* ------------------------------------------------------------------ */
/* Helpers                                                             */
/* ------------------------------------------------------------------ */


const optionalNumber = z.preprocess(
  (v) => (v === '' || v === null || Number.isNaN(v) ? undefined : v),
  z.coerce.number().nonnegative().optional(),
)


const signedOptionalNumber = z.preprocess(
  (v) => (v === '' || v === null || Number.isNaN(v) ? undefined : v),
  z.coerce.number().optional(),
)

const optionalDate = z.string().optional().or(z.literal(''))
const optionalText = z.string().optional().or(z.literal(''))

/* ------------------------------------------------------------------ */
/* Step 1 — Consignment                                                */
/* ------------------------------------------------------------------ */


export const consignmentItemSchema = z.object({
  id: z.string(),

  backendId: z.number().optional(),

  requisitionType: z.enum(REQUISITION_TYPES).optional(),
  referenceNo: optionalText,
  jobNo: optionalText,
  moNo: optionalText,
  othersDescription: optionalText,


  orderItemId: optionalNumber,

  orderedQuantity: optionalNumber,

  itemId: optionalText,              // FK to item master once one exists
  itemName: z.string().default(''),

  placeholderName: optionalText,
  itemCode: z.string().default(''),
  specification: optionalText,
  quantity: optionalNumber,
  uom: optionalText,
  batchNo: optionalText,

  hsCode: optionalText,


  priceBasis: z.enum(['quantity', 'weight']).default('quantity'),
  foreignUnitPrice: optionalNumber,

  weightUnitPrice: optionalNumber,

  unitWeight: optionalNumber,

  netWeight: optionalNumber,   // kg per item line (total for its quantity)
  grossWeight: optionalNumber, // kg incl. packaging
  length: optionalNumber,      // cm
  width: optionalNumber,       // cm
  height: optionalNumber,      // cm
})
export type ConsignmentItem = z.infer<typeof consignmentItemSchema>

export const consignmentStepSchema = z.object({

  systemId: z.string().default(''),

  consignmentNumber: z.string().default(''),
  branch: optionalText,
  supplier: optionalText,
  origin: optionalText,
  currency: optionalText,
  consignmentType: z.enum(CONSIGNMENT_TYPES).optional().or(z.literal('')),

  incoterm: z.enum(INCOTERMS).optional().or(z.literal('')),
  poDate: optionalDate,

  requisitionDate: optionalDate,

  requiredDate: optionalDate,
  items: z.array(consignmentItemSchema).default([]),
})

/* ------------------------------------------------------------------ */
/* Step 2 — Finance                                                    */
/* ------------------------------------------------------------------ */


export const financeStepSchema = z.object({
  paymentInstrument: z.enum(PAYMENT_INSTRUMENTS).optional().or(z.literal('')),
  instrumentNo: optionalText,

  instrumentDate: optionalDate,
  exchangeRate: optionalNumber,
  rateDate: optionalDate,
  rateSource: optionalText,
})


export const INSTRUMENT_WORDING: Record<PaymentInstrument, {
  numberLabel: string
  dateLabel: string
  paymentNoun: string
  paymentDateLabel: string
  paymentValueLabel: string
}> = {
  LC: {
    numberLabel: 'LC number', dateLabel: 'Retirement date',
    paymentNoun: 'retirement',
    paymentDateLabel: 'Retirement date', paymentValueLabel: 'Retirement value',
  },
  Adv: {
    numberLabel: 'Advance payment reference', dateLabel: 'Opening date',
    paymentNoun: 'advance payment',
    paymentDateLabel: 'Advance payment date', paymentValueLabel: 'Advance payment value',
  },
  DP: {
    numberLabel: 'DP document number', dateLabel: 'Opening date',
    paymentNoun: 'payment',
    paymentDateLabel: 'Payment date', paymentValueLabel: 'Payment value',
  },
  CAD: {
    numberLabel: 'CAD document number', dateLabel: 'Opening date',
    paymentNoun: 'payment',
    paymentDateLabel: 'Payment date', paymentValueLabel: 'Payment value',
  },
}

/* ------------------------------------------------------------------ */
/* Step 3 — Shipping                                                   */
/* ------------------------------------------------------------------ */


export const etaRevisionSchema = z.object({
  id: z.string(),
  from: z.string(),
  to: z.string(),
  reason: z.string().min(1, 'A reason is required when the ETA changes'),
  changedBy: z.string(),
  changedAt: z.string(),
})
export type EtaRevision = z.infer<typeof etaRevisionSchema>

export const shippingStepSchema = z.object({
  modeOfShipment: z.enum(SHIPMENT_MODES).optional().or(z.literal('')),
  portOfLoading: optionalText,

  portOfLoadingId: z.number().optional(),

  portOfDelivery: optionalText,
  portOfDeliveryId: z.number().optional(),
  readinessDate: optionalDate,
  etd: optionalDate,
  eta: optionalDate,
  etaWorks: optionalDate,
  etaRevisions: z.array(etaRevisionSchema).default([]),
})

/* ------------------------------------------------------------------ */
/* Step 4 — Payments                                                   */
/* ------------------------------------------------------------------ */


export const paymentSchema = z.object({
  id: z.string(),

  backendId: z.number().optional(),
  date: optionalDate,
  value: optionalNumber,
  exchangeRate: optionalNumber,
  status: z.enum(PAYMENT_STATUSES).default('Unpaid'),
  reference: optionalText,

  bankCharges: optionalNumber,
})
export type Payment = z.infer<typeof paymentSchema>


export const addendumSchema = z.object({
  id: z.string(),
  backendId: z.number().optional(),
  date: optionalDate,
  reference: optionalText,
  value: signedOptionalNumber,
  description: optionalText,
  bankCharges: optionalNumber,
})
export type Addendum = z.infer<typeof addendumSchema>

export const paymentsStepSchema = z.object({
  payments: z.array(paymentSchema).default([]),
  addenda: z.array(addendumSchema).default([]),

  insuranceAmount: optionalNumber,
})

/* ------------------------------------------------------------------ */
/* Step 5 — Status & Remarks                                           */
/* ------------------------------------------------------------------ */


export const statusChangeSchema = z.object({
  id: z.string(),
  from: z.string().nullable(),
  to: z.enum(CONSIGNMENT_STATUSES),
  effectiveDate: z.string(),
  note: optionalText,
  changedBy: z.string(),
  changedAt: z.string(),
})
export type StatusChange = z.infer<typeof statusChangeSchema>

export const statusRemarksStepSchema = z.object({
  status: z.enum(CONSIGNMENT_STATUSES).optional().or(z.literal('')),
  statusHistory: z.array(statusChangeSchema).default([]),

  systemRemarks: z.string().default(''),
  userRemarks: optionalText,
})

/* ------------------------------------------------------------------ */
/* Step 6 — Clearance                                                  */
/* ------------------------------------------------------------------ */


export const clearanceStepSchema = z.object({
  clearingAgent: optionalText,
  gdNumber: optionalText,
  gdDate: optionalDate,
  freeDays: optionalNumber,
  gateOutDate: optionalDate,

  demurrageCost: optionalNumber,

  containerDetention: optionalNumber,
})

/* ------------------------------------------------------------------ */
/* Whole consignment                                                   */
/* ------------------------------------------------------------------ */

export const DRAFT = 'draft'
export const SUBMITTED = 'submitted'

export const consignmentDraftSchema = consignmentStepSchema
  .extend(financeStepSchema.shape)
  .extend(shippingStepSchema.shape)
  .extend(paymentsStepSchema.shape)
  .extend(statusRemarksStepSchema.shape)
  .extend(clearanceStepSchema.shape)
  .extend({
    recordState: z.enum([DRAFT, SUBMITTED]).default(DRAFT),

    isDeleted: z.boolean().default(false),
    createdBy: optionalText,
    createdAt: optionalDate,
    updatedAt: optionalDate,
  })

export type ConsignmentDraft = z.infer<typeof consignmentDraftSchema>

/* ------------------------------------------------------------------ */
/* Defaults                                                            */
/* ------------------------------------------------------------------ */

export const emptyItem = (id: string): ConsignmentItem => ({
  id,
  backendId: undefined,
  orderItemId: undefined,
  orderedQuantity: undefined,
  requisitionType: undefined,
  referenceNo: '', jobNo: '', moNo: '', othersDescription: '',
  priceBasis: 'quantity', weightUnitPrice: undefined, unitWeight: undefined,
  itemId: '', itemName: '', placeholderName: '', itemCode: '', specification: '',
  quantity: undefined, uom: '', batchNo: '', hsCode: '',
  netWeight: undefined, grossWeight: undefined, length: undefined, width: undefined, height: undefined,
  foreignUnitPrice: undefined,
})

export const emptyPayment = (id: string): Payment => ({
  id, backendId: undefined, date: '', value: undefined, exchangeRate: undefined,
  status: 'Unpaid', reference: '', bankCharges: undefined,
})

export const emptyAddendum = (id: string): Addendum => ({
  id, backendId: undefined, date: '', reference: '', value: undefined,
  description: '', bankCharges: undefined,
})

export const DRAFT_DEFAULT_VALUES: ConsignmentDraft = {
  systemId: '', consignmentNumber: '',
  branch: '', supplier: '', origin: '', currency: '',
  consignmentType: '', incoterm: '', poDate: '', requisitionDate: '', requiredDate: '',
  items: [emptyItem('item-1')],

  paymentInstrument: '', instrumentNo: '', instrumentDate: '',
  exchangeRate: undefined, rateDate: '', rateSource: '',

  modeOfShipment: '', portOfLoading: '', portOfLoadingId: undefined,
  portOfDelivery: '', portOfDeliveryId: undefined,
  readinessDate: '', etd: '', eta: '', etaWorks: '', etaRevisions: [],

  payments: [], addenda: [], insuranceAmount: undefined,

  status: '', statusHistory: [], systemRemarks: '', userRemarks: '',

  clearingAgent: '', gdNumber: '', gdDate: '',
  freeDays: undefined, gateOutDate: '', demurrageCost: undefined, containerDetention: undefined,

  recordState: DRAFT,
  isDeleted: false,
  createdBy: '', createdAt: '', updatedAt: '',
}

/* ------------------------------------------------------------------ */
/* Wizard step definitions                                             */
/* ------------------------------------------------------------------ */

export interface WizardStepDef {
  step: number
  key: string
  label: string

  fields: (keyof ConsignmentDraft)[]

  optionalModule?: boolean
}

export const WIZARD_STEPS: WizardStepDef[] = [
  { step: 1, key: 'consignment', label: 'Consignment',
    fields: ['branch', 'supplier', 'origin', 'currency', 'consignmentType', 'incoterm', 'poDate', 'requisitionDate', 'requiredDate', 'items'] },
  { step: 2, key: 'finance', label: 'Finance',
    fields: ['paymentInstrument', 'instrumentNo', 'instrumentDate', 'exchangeRate', 'rateDate', 'rateSource', 'items'] },
  { step: 3, key: 'shipping', label: 'Shipping',
    fields: ['modeOfShipment', 'portOfLoading', 'portOfDelivery', 'readinessDate', 'etd', 'eta', 'etaWorks'] },
  { step: 4, key: 'payments', label: 'Payments',
    fields: ['payments'], optionalModule: true },
  { step: 5, key: 'status-remarks', label: 'Status & Remarks',
    fields: ['status', 'userRemarks'] },
  { step: 6, key: 'clearance', label: 'Clearance',
    fields: ['clearingAgent', 'gdNumber', 'gdDate', 'freeDays', 'gateOutDate', 'demurrageCost', 'containerDetention'], optionalModule: true },
]

export const stepByKey = (key: string) => WIZARD_STEPS.find((s) => s.key === key)
export const stepByNumber = (n: number) => WIZARD_STEPS.find((s) => s.step === n)

/* ------------------------------------------------------------------ */
/* Derived values — computed, never stored as typed input               */
/* ------------------------------------------------------------------ */

const days = (from?: string, to?: string) =>
  from && to ? Math.round((+new Date(to) - +new Date(from)) / 86_400_000) : undefined


export const effectiveUnitPrice = (item: ConsignmentItem) => {
  if (item.priceBasis === 'weight') {
    if (item.unitWeight === undefined || item.weightUnitPrice === undefined) return undefined
    return item.unitWeight * item.weightUnitPrice
  }
  return item.foreignUnitPrice
}

export const lineTotal = (item: ConsignmentItem) => {
  const rate = effectiveUnitPrice(item)
  return item.quantity !== undefined && rate !== undefined
    ? item.quantity * rate
    : undefined
}

export const foreignTotal = (d: Pick<ConsignmentDraft, 'items'>) =>
  d.items.reduce((sum, i) => sum + (lineTotal(i) ?? 0), 0)

export const localTotal = (d: Pick<ConsignmentDraft, 'items' | 'exchangeRate'>) =>
  d.exchangeRate !== undefined ? foreignTotal(d) * d.exchangeRate : undefined

export const transitDays = (d: Pick<ConsignmentDraft, 'etd' | 'eta'>) => days(d.etd, d.eta)


export const procurementLeadDays = (d: Pick<ConsignmentDraft, 'requisitionDate' | 'poDate'>) =>
  days(d.requisitionDate, d.poDate)


export const requiredVsEtaDelay = (d: Pick<ConsignmentDraft, 'requiredDate' | 'eta'>) =>
  days(d.requiredDate, d.eta)


export const etaSlippage = (d: Pick<ConsignmentDraft, 'eta' | 'etaRevisions'>) =>
  d.etaRevisions.length ? days(d.etaRevisions[0].from, d.eta) : undefined


export const arrivedAtPortDate = (d: Pick<ConsignmentDraft, 'statusHistory'>) =>
  d.statusHistory.find((s) => s.to === 'Arrived at Port')?.effectiveDate


export const clearanceBasis = (d: Pick<ConsignmentDraft, 'statusHistory' | 'eta'>) => {
  const actual = arrivedAtPortDate(d)
  return { date: actual ?? d.eta, kind: actual ? ('arrival' as const) : ('eta' as const) }
}

export const clearanceDays = (
  d: Pick<ConsignmentDraft, 'statusHistory' | 'eta' | 'gateOutDate'>,
) => days(clearanceBasis(d).date, d.gateOutDate)

export const paidTotal = (d: Pick<ConsignmentDraft, 'payments'>) =>
  d.payments.filter((p) => p.status === 'Paid').reduce((s, p) => s + (p.value ?? 0), 0)

export const unpaidTotal = (d: Pick<ConsignmentDraft, 'payments'>) =>
  d.payments.filter((p) => p.status !== 'Paid').reduce((s, p) => s + (p.value ?? 0), 0)

export const bankChargesTotal = (d: Pick<ConsignmentDraft, 'payments'>) =>
  d.payments.reduce((s, p) => s + (p.bankCharges ?? 0), 0)


export const outstandingBalance = (
  d: Pick<ConsignmentDraft, 'items' | 'payments'>,
) => foreignTotal(d) - paidTotal(d) - unpaidTotal(d)


export const totalExpenditure = (
  d: Pick<ConsignmentDraft, 'items' | 'exchangeRate' | 'payments' | 'demurrageCost'>,
) => {
  const goods = localTotal(d) ?? 0
  const bank = bankChargesTotal(d)
  const demurrage = d.demurrageCost ?? 0
  return { goods, bank, demurrage, total: goods + bank + demurrage }
}

/* ------------------------------------------------------------------ */
/* Per-item hints, while typing                                        */
/* ------------------------------------------------------------------ */


export const itemPendingFields = (item: ConsignmentItem): string[] => {
  const out: string[] = []
  if (!item.itemName) out.push('Item name')
  if (!item.itemCode) out.push('Item code')
  if (item.quantity === undefined) out.push('Quantity')
  if (!item.uom) out.push('Unit of measure')
  if (!item.hsCode) out.push('H.S. code')
  if (!item.batchNo) out.push('Batch no.')
  if (!item.requisitionType) {
    out.push('Requisition type')
  } else {
    const labels = { referenceNo: 'Reference no.', jobNo: 'Job no.', moNo: 'MO no.', othersDescription: 'Description' }
    REQUISITION_FIELDS[item.requisitionType].forEach((f) => {
      if (!item[f]) out.push(labels[f])
    })
  }
  return out
}
