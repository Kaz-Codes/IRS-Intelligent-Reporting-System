import { apiFetch } from './client'
import type { Coverage, ResolvedPeriod } from '@/components/PeriodFilter'
import type { ReferenceSet } from '@/components/ReferenceList'
import type { DataNote } from '@/components/DataNotes'


export interface ValueRow {
  [key: string]: unknown
  label: string
  count: number
  value: number
}


export interface ValueTrend {
  granularity: 'day' | 'week' | 'month' | 'quarter'
  bucket_days: number
  points: { [key: string]: unknown; bucket: string; label: string; value: number; count: number }[]
  undated_consignments: number
}

export interface MonthlyValuePoint {
  [key: string]: unknown
  month: string
  value: number
}

export interface ImportsDashboardKpis {
  total_value_pkr: number
  consignments_shown: number
  open: number
  under_clearance: number
  suppliers: number
}

export interface ShaftsValue {
  value: number
  consignments: number
  lines: number

  unpriced_lines: number
  references: ReferenceSet
}


export interface EfsSplit {
  counts: { label: string; consignments: number; pct: number | null }[]
  efs: number
  efs_value: number
  regular_value: number
  regular: number
  not_stated: number
  efs_pct_of_stated: number | null
  stated_basis: number
  efs_references: ReferenceSet
}


export interface CountAndValue {
  count: number
  value: number
  value_pct?: number | null
}


export interface Population {
  total: CountAndValue
  in_process: CountAndValue
  arrived: CountAndValue
  cancelled: CountAndValue
  references: {
    total: ReferenceSet
    in_process: ReferenceSet
    arrived: ReferenceSet
    cancelled: ReferenceSet
  }
}

export interface DemandCounts {
  received: number
  processed: number
  in_process: number
  processed_pct: number | null

  processed_references: ReferenceSet
}


export interface DeliveryDelay {
  delay_pct: number | null

  delayed_value: number
  delayed: number
  on_time: number
  basis: number
  not_measurable: number
  avg_days_late: number | null
  worst_days_late: number | null
  definition: string

  within_grace: number
  grace_days: number
  delayed_references: ReferenceSet
}

export interface SupplierParetoRow {
  [key: string]: unknown

  label: string
  supplier: string
  count: number
  value: number
  share_pct: number | null
  cumulative_pct: number | null
}

export interface CategoryDelay {
  [key: string]: unknown
  category: string
  consignments: number
  delayed: number
  delay_pct: number | null
  avg_days_late: number | null
}


export interface PeriodValue {
  value: number
  consignments: number
  lines: number
  unpriced_lines: number
  basis: string
  references: ReferenceSet
}


export interface StatusTile {

  key: string

  label: string

  status: string | null
  count: number

  quantity: number | null
  value: number
  references: ReferenceSet
  basis: 'all_time' | 'period'
}

export interface StatusTiles {
  rows: StatusTile[]

  cancelled_note: {
    count: number
    quantity: number | null
    value: number
    references: ReferenceSet
  }
}


export interface Hero {
  value: number

  count: number
  lines: number

  quantity: number | null
  trend: ValueTrend & { undated_lines: number }
  basis: string
}


export interface ShaftStatusRow {
  [key: string]: unknown
  key: string
  label: string
  quantity: number | null
  value: number
  count: number
}

export interface ShaftEtaDay {
  [key: string]: unknown
  date: string
  quantity: number
  lines: number
  value: number
  overdue: boolean
  days_overdue: number

  suppliers: { name: string; quantity: number; value: number }[]
}

export interface ShaftEtaSchedule {
  rows: ShaftEtaDay[]
  total_quantity: number
  total_lines: number
  overdue_quantity: number
  overdue_lines: number

  undated_lines: number
  undated_quantity: number
  today: string
}

export interface FactoryStatusRow {
  status: string
  count: number
  value: number
}

export interface WorksStatus {

  statuses: string[]
  factories: { code: string; rows: FactoryStatusRow[]; count: number; value: number }[]

  branchless: {
    count: number
    value: number

    unvalued: number
    by_status: FactoryStatusRow[]
  }
}

export interface SupplierValueRow {
  [key: string]: unknown
  label: string
  value: number

  count: number

  quantity: number | null

  suppliers_combined?: number
}

export interface SupplierValue {
  rows: SupplierValueRow[]
  suppliers_total: number

  total_value: number
  total_quantity: number | null

  measure: 'lines' | 'shaft_lines'

  basis: string
}

export interface CategoryValueRow {
  [key: string]: unknown
  category: string
  value: number
  lines: number
  share_pct: number | null
}

export interface CategoryValue {
  rows: CategoryValueRow[]
  total_value: number
  categories_total: number
  uncategorised_lines: number
  uncategorised_value: number
}

export interface ShaftTableRow {
  id: string
  consignment_id: number
  reference: string
  branch: string | null
  supplier: string | null
  item_name: string | null
  specification: string | null
  quantity: number | null
  unit: string | null

  previous_eta: string | null
  latest_eta: string | null

  eta_works: string | null
  required_date: string | null
  days_late: number | null
  delayed: boolean

  remarks: string | null
  status: string
  value: number | null
}

export interface ShaftTable {
  rows: ShaftTableRow[]
  total: number
  delayed: number
  grace_days: number
  definition: string
}

export interface ImportsDashboardData {
  kpis: ImportsDashboardKpis
  period_value: PeriodValue

  population: Population

  shafts_only: boolean

  references: ReferenceSet

  data_notes: DataNote[]

  hero: Hero

  status_tiles: StatusTiles

  shaft_status: ShaftStatusRow[] | null

  shaft_eta_schedule: ShaftEtaSchedule | null

  works_status: WorksStatus | null

  supplier_value: SupplierValue

  works_value: SupplierValue | null

  category_value: CategoryValue | null

  shaft_table: ShaftTable | null
  value_trend: ValueTrend
  shafts: ShaftsValue
  efs_split: EfsSplit
  demands: DemandCounts
  delivery_delay: DeliveryDelay
  supplier_pareto: { total: number; suppliers_total: number; rows: SupplierParetoRow[] }

  category_delays: CategoryDelay[] | null
}

export interface ImportsDashboardResponse {
  consignments: ImportsDashboardData
  period: ResolvedPeriod
  coverage: Coverage
  works: string[]
  suppliers: string[]
  countries: string[]
  item_categories: string[]
  status: string[]

  date_field: string
  date_field_options: { value: string; label: string }[]
}


export interface ImportsDashboardFilters {
  work?: string
  supplier?: string
  country?: string
  item_category?: string
  status?: string
  mode_of_shipment?: string
  from_date?: string
  to_date?: string

  date_from?: string
  date_to?: string

  date_field?: string

  search?: string

  shafts_only?: boolean
}

interface RawResponse {
  status_code: number
  detail: string
  data: ImportsDashboardResponse
}

export async function getImportsDashboard(filters: ImportsDashboardFilters = {}): Promise<ImportsDashboardResponse> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== '') params.set(key, String(value))
  }
  const qs = params.toString()
  const res = await apiFetch<RawResponse>(`/dashboard/imports${qs ? `?${qs}` : ''}`)
  return res.data
}
