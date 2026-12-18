import { apiFetch } from './client'
import type { Coverage, ResolvedPeriod } from '@/components/PeriodFilter'
import type { Bands, Basis } from './kpisLogistics'
import type { KpiHealth } from '@/components/KpiCard'

export interface DayBucket {
  bucket: string
  orders: number
}


export interface MonthPoint {
  month: string
  rate_pct: number | null
  orders: number
  thin: boolean
}


export interface BranchBand {
  name: string
  key: string
}


export interface BranchRow {
  [key: string]: string | number
  branch: string
  measured: number

  value: number
}


export interface BranchSplit {
  bands: BranchBand[]
  rows: BranchRow[]

  unstated: number
}


export interface BranchSeries {
  name: string
  key: string
  overall: boolean
  orders: number

  value: number

  months: number

  sparse: boolean
}


export interface BranchMonthly {
  series: BranchSeries[]
  rows: Array<Record<string, string | number | boolean>>

  min_months: number

  thin_orders: number
}

export interface P01OnTime {
  on_time_pct: number | null
  delayed_pct: number | null
  on_time: number
  delayed: number

  pending: number
  measured: number
  avg_days_late: number | null
  target_pct: number
  target_kind: string
  health: KpiHealth | null
  distribution: DayBucket[]
  by_branch: BranchSplit
  by_month: MonthPoint[]
  by_branch_month: BranchMonthly
  basis: Basis
  bands: Bands | null
}

export interface P02OnTimeValue {
  on_time_pct: number | null
  delayed_pct: number | null
  on_time_value: number
  delayed_value: number
  pending_value: number
  measured_value: number
  measured: number
  target_pct: number
  target_kind: string
  health: KpiHealth | null
  basis: Basis
  bands: Bands | null
}


export interface CycleLeg {
  name: string
  mean_days: number | null
  median_days: number | null
  p90_days: number | null
  measured: number
  basis: Basis
}

export interface MonthLegs {
  month: string

  internal_mean: number | null
  supplier_mean: number | null
  cycle_mean: number
  orders: number

  thin: boolean
}


export interface LegsAxis {

  max: number | null

  clipped: number

  clipped_max: number | null
}

export interface P04CycleTime {
  within_pct: number | null
  within: number
  over: number
  measured: number

  target_days: number
  target_pct: number
  target_kind: string
  health: KpiHealth | null
  internal: CycleLeg
  supplier: CycleLeg
  cycle: CycleLeg
  distribution: DayBucket[]
  by_branch: BranchSplit
  by_month: MonthLegs[]
  legs_axis: LegsAxis
  basis: Basis
  bands: Bands | null
}

export interface DeliveryBlock {
  p01_on_time: P01OnTime
  p02_on_time_value: P02OnTimeValue
  p04_cycle_time: P04CycleTime
  orders: number

  branch_order: string[]

  insights: {
    branch_bands: string[]
    branch_trend: string[]
    cycle_legs: string[]
  }
}

/* ------------------------------------------------- PILLAR B — COST
 *
 * THE COMPARISON IS STILL MADE PER LINE — a price belongs to an ITEM, and an
 * order is several items at several prices — but NO LINE COUNT IS REPORTED.
 * This page is read in purchase orders throughout, so the basis on these two
 * names ITEM-YEARS, the comparable unit, and the count of records behind each
 * one is deliberately not stated. */

export interface CategoryExcess {
  label: string
  excess: number

  share: number | null
}

export interface ItemExcess {
  code: string
  label: string
  excess: number
}

export interface P05PriceVariance {
  excess: number
  excess_pct: number | null
  scope_spend: number
  item_years: number

  min_lines: number
  target_pct: number
  target_kind: string
  health: KpiHealth | null
  by_category: CategoryExcess[]
  top_items: ItemExcess[]

  top_category: string | null
  top_share: number | null
  basis: Basis
  bands: Bands | null
}

export interface SpreadBucket {
  bucket: string
  item_years: number
}

export interface WorstSpread {
  code: string
  label: string
  year: string
  spread: number
  suppliers: number
  spend: number

  dearest: string
  dearest_price: number
  cheapest: string
  cheapest_price: number
}


export interface P06SupplierSpread {
  within_pct: number | null
  within: number
  over: number
  measured: number

  single_supplier: number
  limit: number
  target_pct: number
  target_kind: string
  health: KpiHealth | null
  distribution: SpreadBucket[]
  worst: WorstSpread[]
  basis: Basis
  bands: Bands | null
}

export interface CostBlock {
  p05_price_variance: P05PriceVariance
  p06_supplier_spread: P06SupplierSpread
  insights: {
    price_variance: string[]
    supplier_spread: string[]
  }
}
/* ------------------------------------------- PILLAR D — SUPPLIER BASE
 *
 * THE UNIT IS THE PURCHASE LINE, as it is for cost: a supplier and an item
 * code both belong to a line. */


export interface SupplierRow {
  supplier: string
  spend: number
  spend_pct: number | null

  orders: number
  orders_pct: number | null
}


export interface ConcentrationRank {
  rank: number
  spend_pct: number | null

  orders_pct: number | null
}

export interface P08Concentration {
  top_pct: number | null
  top_name: string | null
  top_spend: number
  top_orders_pct: number | null

  top_orders: number
  top_by_orders: string | null
  top_by_orders_count: number
  suppliers: number
  total_spend: number
  total_orders: number

  unattributed_spend: number

  shared_orders: number
  concentration: ConcentrationRank[]
  top_by_value_rows: SupplierRow[]
  top_by_orders_rows: SupplierRow[]
  target_pct: number
  target_kind: string
  health: KpiHealth | null
  basis: Basis
  bands: Bands | null
}

export interface SoleSourceRow {
  supplier: string
  items: number
  orders: number
  spend: number
  spend_pct: number | null

  item_names: string[]
}

export interface SingleSourcedItem {
  code: string
  item: string

  supplier: string
  spend: number
  spend_pct: number | null
  orders: number
}

export interface DepthRow {
  label: string
  items: number
  spend: number
  pct: number | null
}

export interface P09SingleSource {
  exposure_pct: number | null
  single_spend: number
  multi_spend: number
  single_items: number
  multi_items: number

  unattributed_items: number
  unattributed_spend: number
  sole_suppliers: number
  depth: DepthRow[]
  top_suppliers: SoleSourceRow[]
  top_items: SingleSourcedItem[]
  target_pct: number
  target_kind: string
  health: KpiHealth | null
  basis: Basis
  bands: Bands | null
}

export interface SupplierBaseBlock {
  p08_concentration: P08Concentration
  p09_single_source: P09SingleSource
  insights: {
    concentration: string[]
    single_source: string[]
  }
}

/* ------------------------------------- PILLAR E — PROCESS EFFICIENCY
 *
 * TWO UNITS IN ONE BLOCK, deliberately. P11 counts ORDERS so its late rate
 * reconciles with P01; P12 counts LINES because `MOP` is recorded per line.
 * Each KPI's own basis names which. */


export interface LateVerdict {
  status: 'good' | 'normal' | 'bad'
  detail: string
}

export interface BuyerRow {
  officer: string

  stated: boolean
  orders: number
  spend: number
  spend_pct: number | null
  suppliers: number

  late_pct: number | null

  late_health: LateVerdict | null
  judged: number
}

export interface P11BuyerLoad {
  top_name: string | null
  top_pct: number | null
  top_orders: number
  officers: number
  total_spend: number
  rows: BuyerRow[]

  target_pct: number | null
  target_kind: string | null
  health: KpiHealth | null
  basis: Basis
  bands: Bands | null
}

export interface PaymentModeRow {
  mode: string
  stated: boolean

  orders: number
  spend: number
  spend_pct: number | null
  order_pct: number | null
  late_pct: number | null
  judged: number
}

export interface P12PaymentMode {
  advance_pct: number | null
  advance_spend: number
  advance_orders: number
  advance_order_pct: number | null
  advance_late_pct: number | null
  total_spend: number
  modes: number
  rows: PaymentModeRow[]

  other_rows: PaymentModeRow[]
  other_pct: number | null

  shared_orders: number
  target_pct: number
  target_kind: string
  health: KpiHealth | null
  basis: Basis
  bands: Bands | null
}

export interface ProcessBlock {
  p11_buyer_load: P11BuyerLoad
  p12_payment_mode: P12PaymentMode
  orders: number
  insights: {
    buyer_load: string[]
    payment_mode: string[]
  }
}

export interface KpisPurchasesResponse {
  period: ResolvedPeriod
  coverage: Coverage
  filters: {
    date_field: string
    supplier: string[]
    branch: string[]
    sourcing_o: string[]
    all_data: boolean
  }

  notes: {

    population: string
    units: string
    targets: string
  }
  delivery: DeliveryBlock
  cost: CostBlock
  supplier_base: SupplierBaseBlock
  process: ProcessBlock
}

export interface KpisPurchasesFilters {
  date_from?: string
  date_to?: string
  all_data?: boolean
  date_field?: string
  supplier?: string[]
  branch?: string[]
  sourcing_o?: string[]
}

export async function getKpisPurchases(filters: KpisPurchasesFilters = {}) {
  const params = new URLSearchParams()
  if (filters.date_from) params.set('date_from', filters.date_from)
  if (filters.date_to) params.set('date_to', filters.date_to)
  if (filters.all_data) params.set('all_data', 'true')
  if (filters.date_field) params.set('date_field', filters.date_field)
  for (const s of filters.supplier ?? []) params.append('supplier', s)
  for (const b of filters.branch ?? []) params.append('branch', b)
  for (const o of filters.sourcing_o ?? []) params.append('sourcing_o', o)

  const query = params.toString()
  const res = await apiFetch<{ data: KpisPurchasesResponse }>(
    `/kpis/purchases${query ? `?${query}` : ''}`)
  return res.data
}
