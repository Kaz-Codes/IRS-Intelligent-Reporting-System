import { apiFetch } from './client'
import type { ReferenceSet } from '@/components/ReferenceList'
import type { ResolvedPeriod, Coverage } from '@/components/PeriodFilter'
import type { DataNote } from '@/components/DataNotes'


export interface TabMeta {
  period: ResolvedPeriod
  coverage: Coverage
  dataNotes: DataNote[]
  dateField: string
  dateFieldOptions: { value: string; label: string }[]
}

export interface LabelValue {
  [key: string]: unknown
  label: string
  value: number
}

function buildQuery(filters: object): string {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (Array.isArray(value)) {
      for (const v of value) params.append(key, String(v))
    } else if (value) {
      params.set(key, String(value))
    }
  }
  const qs = params.toString()
  return qs ? `?${qs}` : ''
}


export interface ShipmentKpis {
  shipments_shown: number
  delivered: number
  not_yet_linked: number
  countries: number
}


export interface CostBreakdownRow {
  field: string
  label: string
  total: number
  basis: number
}


export interface ContainerMixRow {
  container_type: string
  containers: number
  share_pct: number
  batches: number

  costable: number

  weighed: number

  tonnes: number | null

  cost_per_kg: number | null
}

export interface ContainerMix {
  total: number
  rows: ContainerMixRow[]

  excluded: { container_type: string; containers: number }[]
  excluded_total: number

  multi_type_batches: number

  batches_with_containers: number

  population: number

  cost_basis?: string
}


export interface DestinationRow {
  country: string
  shipments: number
  costable: number
  tonnes: number | null
  cost_per_kg: number | null

  cost: number | null
  named_as: { name: string; kind: string; shipments: number }[]
}

export interface Destinations {
  rows: DestinationRow[]
  top: string[]
  destinations: number
  shipments_placed: number
  population: number

  unstated: number
}


export interface DispatchKpis {
  total_dispatches: number
  total_weight_dispatched_kg: string | null
  on_time_dispatches: number
  delayed_dispatches: number
  on_time_pct: number | null

  basis: number
  avg_days_late: number | null
}

export interface ShipmentsFilters {
  status?: string[]
  stage?: string[]
  shipping_line?: string[]
  country?: string[]
  customer?: string[]
  etd_from?: string
  etd_to?: string
  search?: string

  date_from?: string
  date_to?: string

  all_data?: boolean

  date_field?: string

  scope?: string
}


export interface ShipmentsResponse extends TabMeta {
  kpis: ShipmentKpis
  references: {
    orders: ReferenceSet
    delivered: ReferenceSet
    export: ReferenceSet
    local: ReferenceSet
    not_stated: ReferenceSet

    undated: ReferenceSet
  }

  statusSplit: LabelValue[]
  costBreakdown: CostBreakdownRow[]
  dispatchKpis: DispatchKpis
  containerMix: ContainerMix
  destinations: Destinations
  statuses: string[]
  stages: string[]
  shippingLines: string[]
  countries: string[]
  customers: string[]
}

export async function getShipmentsDashboard(filters: ShipmentsFilters = {}): Promise<ShipmentsResponse> {
  const { data } = await apiFetch<{ data: {
    kpis: ShipmentKpis
    status_split: LabelValue[]
    cost_breakdown: CostBreakdownRow[]
    dispatch_kpis: DispatchKpis
    container_type_usage: ContainerMix
    destinations: Destinations
    statuses: string[]; stages: string[]; shipping_lines: string[]
    countries: string[]; customers: string[]
    references: ShipmentsResponse['references']
    period: ResolvedPeriod
    coverage: Coverage
    data_notes: DataNote[]
    date_field: string
    date_field_options: { value: string; label: string }[]
  } }>(`/dashboard/logistics/shipments${buildQuery(filters)}`)
  return {
    kpis: data.kpis,
    statusSplit: data.status_split,
    costBreakdown: data.cost_breakdown,
    dispatchKpis: data.dispatch_kpis,
    containerMix: data.container_type_usage,
    destinations: data.destinations,
    statuses: data.statuses,
    stages: data.stages,
    shippingLines: data.shipping_lines,
    countries: data.countries,
    customers: data.customers,
    references: data.references,
    period: data.period,
    coverage: data.coverage,
    dataNotes: data.data_notes,
    dateField: data.date_field,
    dateFieldOptions: data.date_field_options,
  }
}


export interface PackingKpis {

  total_packages: number

  packing_jobs_shown: number

  orders_packed: number

  orders: number
  total_cost: number
  categories: number

  on_time_count: number
  delayed_count: number
  on_time_pct: number | null
  delayed_pct: number | null
  delay_basis: number

  missing_rfd_dates: number

  avg_rfd_lateness_days: number | null
  rfd_lateness_basis: number

  rfd_adherence_pct: number | null

  packing_material_delays: number
  packing_material_delay_basis: number

  packing_material_readiness_pct: number | null
}

export interface PackingCostKpis {
  total_packages: number
  package_rows: number
  total_weight_kg: number
  packages_with_weight: number
  batches: number
  total_quoted_cost: number
  batches_with_quoted_cost: number
  total_actual_cost: number
  batches_with_actual_cost: number

  total_savings: number | null
  avg_saving_per_kg: number | null
  savings_basis: number
}

export interface PackingFilters {
  status?: string[]
  works?: string[]
  product_category?: string[]
  business_type?: string[]
  customer?: string[]
  packing_from?: string
  packing_to?: string
  search?: string
  date_from?: string
  date_to?: string

  all_data?: boolean

  date_field?: string
}

export interface PackingResponse extends TabMeta {
  kpis: PackingKpis
  packingCostKpis: PackingCostKpis
  references: {
    packages: ReferenceSet
    packed: ReferenceSet

    packed_packages: ReferenceSet
    on_time_packing: ReferenceSet
    delayed_packing: ReferenceSet
    rfd_lateness: ReferenceSet
    missing_rfd_dates: ReferenceSet
    packing_material_delays: ReferenceSet
    cost_savings: ReferenceSet
  }
  statusSplit: LabelValue[]

  byCategory: MeasuredSplit[]
  byBusinessType: MeasuredSplit[]
  onTimeTrend: OnTimeTrendPoint[]
  byWorks: WorksSplit
  costPerKgByWorks: CostPerKgByWorks
  statuses: string[]
  works: string[]
  productCategories: string[]
  businessTypes: string[]
  customers: string[]
}


export interface MeasuredSplit extends LabelValue {
  amount: number
  amount_basis: number
}


export interface OnTimeTrendPoint {
  label: string
  measured: number
  on_time: number
  delayed: number
  on_time_pct: number | null
  delayed_pct: number | null
}

export interface WorksSplit {
  rows: (MeasuredSplit & { batches: number })[]
  lines: number
  batches: number

  multi_works_batches: number
  lines_without_works: number
}

export interface CostPerKgByWorks {

  rows: { label: string; value: number; cost: number; weight_kg: number; basis: number }[]
  comparable_batches: number
  batches: number
  multi_works_batches: number
  overall: number | null
}

export async function getPackingDashboard(filters: PackingFilters = {}): Promise<PackingResponse> {
  const { data } = await apiFetch<{ data: {
    kpis: PackingKpis
    packing_cost_kpis: PackingCostKpis
    status_split: LabelValue[]; by_category: MeasuredSplit[]
    by_business_type: MeasuredSplit[]
    on_time_trend: OnTimeTrendPoint[]
    by_works: WorksSplit; cost_per_kg_by_works: CostPerKgByWorks
    statuses: string[]; works: string[]; product_categories: string[]
    business_types: string[]; customers: string[]
    references: PackingResponse['references']
    period: ResolvedPeriod
    coverage: Coverage
    data_notes: DataNote[]
    date_field: string
    date_field_options: { value: string; label: string }[]
  } }>(`/dashboard/logistics/packing${buildQuery(filters)}`)
  return {
    kpis: data.kpis,
    packingCostKpis: data.packing_cost_kpis,
    statusSplit: data.status_split,
    byCategory: data.by_category,
    byBusinessType: data.by_business_type,
    onTimeTrend: data.on_time_trend,
    byWorks: data.by_works,
    costPerKgByWorks: data.cost_per_kg_by_works,
    statuses: data.statuses,
    works: data.works,
    productCategories: data.product_categories,
    businessTypes: data.business_types,
    customers: data.customers,
    references: data.references,
    period: data.period,
    coverage: data.coverage,
    dataNotes: data.data_notes,
    dateField: data.date_field,
    dateFieldOptions: data.date_field_options,
  }
}

export interface TransportMonth {
  [key: string]: unknown
  label: string
  trips: number
  freight: number
  freight_basis: number
}


export interface TransportMovementSeries {
  name: string
  trips_key: string
  freight_key: string
}

export interface TransportByMonth {
  rows: TransportMonth[]

  movements: TransportMovementSeries[]
  trips: number

  undated: number
}

export interface SavingsMovementSeries {
  name: string
  savings_key: string
  trips_key: string
}


export interface SavingsMonth {
  [key: string]: unknown
  label: string
  savings: number
  trips: number
}

export interface SavingsByMonth {
  rows: SavingsMonth[]

  movements: SavingsMovementSeries[]
  total: number
  trips: number
  undated: number
}


export interface BiltyState {
  name: string

  key: string
}

export interface BiltyMovementRow {
  [key: string]: unknown
  label: string
  trips: number
  cleared: number

  chased: number
  cleared_pct: number | null
}

export interface BiltyStatus {
  rows: LabelValue[]
  by_movement: BiltyMovementRow[]
  states: BiltyState[]
  trips: number
  cleared: number

  chased: number
  cleared_pct: number | null
}

export interface TransportKpis {
  jobs_shown: number
  delivered: number
  in_progress: number

  total_savings: number
}


export interface FreightByMovement {
  movement_type: string
  jobs: number
  actual_freight: number
}

export interface TransportFilters {
  status?: string[]
  movement_type?: string[]
  source?: string[]
  payment_status?: string[]
  transporter?: string[]
  customer?: string[]
  province?: string[]
  exec_from?: string
  exec_to?: string
  search?: string
  date_from?: string
  date_to?: string

  all_data?: boolean

  date_field?: string
}

export interface TransportResponse extends TabMeta {
  kpis: TransportKpis
  freightByMovement: FreightByMovement[]
  references: {
    jobs: ReferenceSet
    delivered: ReferenceSet
    in_progress: ReferenceSet
    inbound: ReferenceSet
    outbound: ReferenceSet
    intrafactory: ReferenceSet
  }
  statusSplit: LabelValue[]
  byMovementType: LabelValue[]
  byTransporter: LabelValue[]
  byPaymentStatus: LabelValue[]
  byMonth: TransportByMonth
  savingsByMonth: SavingsByMonth
  biltyStatus: BiltyStatus
  statuses: string[]

  movementTypes: string[]
  sources: string[]
  paymentStatuses: string[]
  transporters: string[]
  customers: string[]
  provinces: string[]
}

export async function getTransportDashboard(filters: TransportFilters = {}): Promise<TransportResponse> {
  const { data } = await apiFetch<{ data: {
    kpis: TransportKpis
    freight_by_movement: FreightByMovement[]
    status_split: LabelValue[]; by_movement_type: LabelValue[]
    by_transporter: LabelValue[]; by_payment_status: LabelValue[]
    by_month: TransportByMonth; savings_by_month: SavingsByMonth
    bilty_status: BiltyStatus
    statuses: string[]; movement_types: string[]; sources: string[]
    payment_statuses: string[]; transporters: string[]
    customers: string[]; provinces: string[]
    references: TransportResponse['references']
    period: ResolvedPeriod
    coverage: Coverage
    data_notes: DataNote[]
    date_field: string
    date_field_options: { value: string; label: string }[]
  } }>(`/dashboard/logistics/transport${buildQuery(filters)}`)
  return {
    kpis: data.kpis,
    freightByMovement: data.freight_by_movement,
    statusSplit: data.status_split,
    byMovementType: data.by_movement_type,
    byTransporter: data.by_transporter,
    byPaymentStatus: data.by_payment_status,
    byMonth: data.by_month,
    savingsByMonth: data.savings_by_month,
    biltyStatus: data.bilty_status,
    statuses: data.statuses,
    movementTypes: data.movement_types,
    sources: data.sources,
    paymentStatuses: data.payment_statuses,
    transporters: data.transporters,
    customers: data.customers,
    provinces: data.provinces,
    references: data.references,
    period: data.period,
    coverage: data.coverage,
    dataNotes: data.data_notes,
    dateField: data.date_field,
    dateFieldOptions: data.date_field_options,
  }
}
