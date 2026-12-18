import { apiFetch } from './client'
import type { Coverage, ResolvedPeriod } from '@/components/PeriodFilter'
import type { KpiHealth } from '@/components/KpiCard'

export interface BandRow {
  label: string
  count: number | null

  value: string | null
  pct: number | null
  status: 'good' | 'normal' | 'bad' | null
}


export interface Bands {

  kind: 'verdict' | 'composition'
  noun: string
  measured: number
  rows: BandRow[]
  note: string | null
}


export interface Basis {
  measurable: number
  population: number
  noun: string
  coverage_pct: number | null
}


export interface CostPerKgRow {
  freight: number
  weight: number
  per_kg: number
  trips: number
  target_per_kg: number | null

  target_kind: string
  health: KpiHealth | null
}

export interface VehicleTypeRow {
  vehicle_type: string
  per_kg: number
  freight: number
  trips: number
}

export interface SavingsMonth {
  month: string
  saved: number
  saved_pct: number | null
  trips: number
}


export interface ComplianceMonth {
  month: string
  done: number
  trips: number
  done_pct: number | null
}

export interface PlacementBucket {
  label: string
  trips: number
  pct: number | null
}

export interface SavingsRow {
  quoted: number
  actual: number
  saved: number
  saved_pct: number | null
  trips: number
  over_quote: number

  target_pct: number | null
  target_kind: string
  health: KpiHealth | null
}

export interface ConcentrationRow {

  total: number
  transporters: number
  top_name: string
  top_vehicles: number
  top_share: number | null

  top_rows: {
    name: string
    vehicles: number
    share: number | null
    freight: number | null
    freight_share: number | null
  }[]
}

interface Flowed<T> {
  overall: T | null
  by_movement: Record<string, T | null>
  basis: Basis
  note?: string
}

export interface TransportBlock {
  t01_cost_per_kg: Flowed<CostPerKgRow> & {

    bands: Bands | null
    by_vehicle_type: VehicleTypeRow[]

    vehicle_types_excluded: { types: number; trips: number; min_trips: number }
  }
  t02_savings: Flowed<SavingsRow> & { by_month: SavingsMonth[]; bands: Bands | null }
  t03_extra_charges: {

    bands: Bands | null
    extra: number
    haulage: number

    pct: number | null
    shipments_with_extra: number
    shipments_with_haulage: number
    target_pct: number | null
    target_kind: string
    health: KpiHealth | null
    basis: Basis
  }
  t04_concentration: Flowed<ConcentrationRow> & { bands: Bands | null }
  t07_placement: {

    bands: Bands | null
    within_pct: number | null
    within: number
    late: number
    measured: number
    avg_days: number | null

    target_pct: number | null
    target_kind: string
    health: KpiHealth | null

    negative: number
    target_days: number
    by_movement: Record<string, { within: number; measured: number; within_pct: number | null }>
    distribution: PlacementBucket[]
    basis: Basis
  }
  t08_cutoff: {

    bands: Bands | null
    on_time_pct: number | null
    on_time: number
    late: number

    same_day: number
    measured: number
    avg_days_late: number | null

    target_pct: number | null
    target_kind: string
    health: KpiHealth | null
    basis: Basis
  }
  t12_bill_compliance: {

    bands: Bands | null
    done_pct: number | null
    done: number

    outstanding?: number
    measured: number
    by_month?: ComplianceMonth[]

    by_movement?: Record<string, { done: number; trips: number; done_pct: number | null }>

    target_pct: number | null
    target_kind: string
    health: KpiHealth | null
    basis: Basis
    note?: string
  }
  t14_payment_cycle: {

    bands: Bands | null

    distribution?: { label: string; bills: number; value: number; pct: number | null }[]
    within_pct: number | null
    within?: number
    late?: number
    measured: number
    target_pct: number | null
    target_kind: string
    health: KpiHealth | null

    bills?: number
    avg_days?: number | null

    median_days?: number | null
    outstanding: number | null
    outstanding_bills?: number

    overdue?: number | null
    overdue_bills?: number
    target_days?: number
    basis: Basis
    note?: string
  }
  trips: number
  shipments: number
  insights: string[]
}

export interface KpisLogisticsTab {
  key: string
  label: string

  built: boolean
}

export interface LegSpread {
  mean_days: number | null
  p90_days: number | null
  measured: number

  within_pct: number | null
  within: number
  short: number

  target_days: number
  target_pct: number
  target_kind: string
  health: KpiHealth | null

  by_month: { month: string; rate_pct: number | null; measured: number }[]
  buckets?: { bucket: string; shipments: number }[]
  basis: Basis

  bands: Bands | null
  note: string
}


export interface ThresholdRate {
  within_pct: number | null
  within: number
  short: number
  measured: number
  target_pct: number
  target_kind: string
  health: KpiHealth | null
  buckets: { bucket: string; shipments: number }[]
  basis: Basis

  bands: Bands | null
  note: string
}

export interface ShipmentsBlock {
  e01_hub_dwell: LegSpread & {
    over_long: number
    long_days: number
    before_arrival: number
  }

  e02_cutoff: {

    bands: Bands | null
    on_time_pct: number | null
    on_time: number
    late: number
    same_day: number
    measured: number
    avg_days_late: number | null
    target_pct: number
    target_kind: string
    health: KpiHealth | null
    basis: Basis
  }
  e03_port_in_to_sail: LegSpread & {
    over_15: number
    sailed_before_port_in: number
  }
  e08_docs_lead: ThresholdRate & {
    lead_days: number
    after_sailing: number
    by_month: { month: string; rate_pct: number | null; measured: number }[]
  }
  e04_transit: LegSpread
  e05_arrival_adherence: {

    bands: Bands | null
    on_time_pct: number | null
    on_time: number
    late: number
    measured: number
    p90_days: number | null
    buckets: { bucket: string; shipments: number }[]
    by_month: { month: string; rate_pct: number | null; measured: number }[]
    target_pct: number
    target_kind: string
    health: KpiHealth | null
    basis: Basis
    note: string
  }
  e06_cycle: LegSpread & {

    legs: {
      mean_days: number
      rows: { leg: string; mean_days: number; share_pct: number | null }[]
      basis: Basis
    } | null
  }

  e09_throughput: {

    bands: Bands | null
    sailings: number
    avg_per_month: number | null
    months: number
    tonnes: number | null
    packages: number | null
    by_month: {
      month: string; shipments: number; tonnes: number; packages: number
    }[]
    target_pct: null
    target_kind: null
    health: null
    basis: Basis

    weight_basis: Basis
    note: string
  }
  shipments: number

  scope: string

  scope_counts: { all: number; fob: number; other: number; unstated: number }
  insights: string[]
}

export interface OnTimeRow {
  on_time_pct: number | null
  on_time: number
  late: number
  measured: number
  median_overrun_days: number | null
  target_pct: number
  target_kind: string
  health: KpiHealth | null
  basis: Basis

  bands: Bands | null
  note?: string
}

export interface PackingBlock {
  p01_rfd_adherence: OnTimeRow & {
    slip_buckets: { bucket: string; lines: number }[]
  }
  p02_material_readiness: OnTimeRow & { exactly_on_target: number }
  p04_on_time_packing: OnTimeRow & {
    by_month: { month: string; on_time_pct: number | null; measured: number }[]
    packed_on_rfd_day: number
  }
  p05_backlog: {

    bands: Bands | null

    within_pct: number | null
    open: number
    overdue: number
    overdue_any: number
    grace_days: number
    without_rfd: number
    scheduled: number

    target_breaches: number
    target_pct: number
    target_kind: string
    health: KpiHealth | null
    by_status: { status: string; lines: number }[]
    basis: Basis
    note: string
  }
  p06_throughput: {

    bands: Bands | null
    by_month: { month: string; packages: number; lines: number; tonnes: number }[]
    avg_packages: number | null
    avg_tonnes: number | null
    avg_lines: number | null
    months: number

    target_kind: string | null
    health: KpiHealth | null
    basis: Basis
    note: string
  }
  p07_tare_ratio: {

    bands: Bands | null
    tare_pct: number | null
    tare_kg: number | null
    gross_kg: number | null
    median_line_pct: number | null

    within_pct: number | null
    over_threshold: number
    threshold_pct: number
    negative: number
    measured: number
    target_breaches: number
    target_pct: number
    target_kind: string
    health: KpiHealth | null
    buckets: { bucket: string; lines: number }[]
    basis: Basis
    note: string
  }
  p08_pack_to_gate: {

    bands: Bands | null
    within_pct: number | null
    within: number
    late: number
    measured: number
    negative: number
    median_days: number | null
    p90_days: number | null
    target_days: number
    target_pct: number
    target_kind: string
    health: KpiHealth | null
    by_month: { month: string; within_pct: number | null; measured: number }[]
    basis: Basis
    note: string | null
  }
  p09_cost_per_package: {

    bands: Bands | null
    costed_pct: number | null
    costed: number
    cost_per_package: number | null
    total_cost: number | null
    packages: number
    variance_pct: number | null
    variance_target_pct: number
    variance_basis: Basis
    budget: number | null
    target_pct: number
    target_kind: string
    health: KpiHealth | null
    by_month: { month: string; cost_per_package: number | null; packages: number }[]
    basis: Basis
    note: string
  }
  batches: number
  lines: number
  insights: string[]
}

export interface KpisLogisticsResponse {
  period: ResolvedPeriod
  coverage: Coverage
  filters: { movement_type: string[]; transporter: string[] }
  options: { movement_types: string[]; transporters: string[] }
  tabs: KpisLogisticsTab[]
  shipments: ShipmentsBlock
  transport: TransportBlock
  packing: PackingBlock

  packing_coverage: Coverage
  shipments_coverage: Coverage
}

export interface KpisLogisticsFilters {
  date_from?: string
  date_to?: string
  all_data?: boolean
  movement_type?: string[]
  transporter?: string[]

  shipment_scope?: string
}

export async function getKpisLogistics(
  filters: KpisLogisticsFilters = {},
): Promise<KpisLogisticsResponse> {
  const params = new URLSearchParams()
  if (filters.date_from) params.set('date_from', filters.date_from)
  if (filters.date_to) params.set('date_to', filters.date_to)
  if (filters.all_data) params.set('all_data', 'true')
  for (const v of filters.movement_type ?? []) params.append('movement_type', v)
  for (const v of filters.transporter ?? []) params.append('transporter', v)
  if (filters.shipment_scope) params.set('shipment_scope', filters.shipment_scope)
  const qs = params.toString()
  const { data } = await apiFetch<{ data: KpisLogisticsResponse }>(
    `/kpis/logistics${qs ? `?${qs}` : ''}`,
  )
  return data
}
