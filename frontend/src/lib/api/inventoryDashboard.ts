import { apiFetch } from './client'
import type { ReferenceSet } from '@/components/ReferenceList'
import type { ResolvedPeriod, Coverage } from '@/components/PeriodFilter'

export interface StockRow {
  [key: string]: unknown
  item_code: string | null
  item: string | null
  branch: string | null
  item_category: string | null
  specs: string | null
  available_qty: number | null
  hold_qty: number | null
  reorder_level: number | null

  stock_qty_amount: number | null
  available_amount: number | null
  stock_status: 'Out of Stock' | 'Below Reorder' | 'OK'
  reorder_status: 'Reorder Needed' | 'Adequate'
  days_of_stock: number | null
}


export interface InventoryKpis {

  items_total: number
  items_shown: number
  out_of_stock: number
  below_reorder: number
  total_stock_value: number
  available_value: number
}


export interface MovementKpis {
  issued_value_12m: number
  issued_value_3m: number
  dead_items: number
  dead_value: number
  dead_value_pct: number | null
  window_12m: number
  window_3m: number
}

export interface MovementBucket {
  [key: string]: unknown
  movement: 'Fast moving' | 'Slow moving' | 'Dead'
  items: number
  count: number
  value: number
  items_pct: number | null
  value_pct: number | null
}

export interface BranchMovement {
  [key: string]: unknown
  branch: string
  label: string
  fast: number
  slow: number
  dead: number

  count: number
  value: number
  dead_value: number
  dead_pct: number | null
}

export interface BranchStockDays {
  [key: string]: unknown
  branch: string

  available_value: number
  issued_value: number
  days_of_stock: number | null
  turnover: number | null
}

export interface StockDays {

  total_days_of_stock: number | null

  total_turnover: number | null
  total_available_value: number
  by_branch: BranchStockDays[]
  window_days: number
  basis: string
}


export interface IssuanceWindows {
  latest_issuance: string | null
  from_12m: string | null
  from_3m: string | null
}

export interface LabelValue {
  [key: string]: unknown
  label: string
  count: number
  value: number
}

export interface InventoryDashboardFilters {
  status?: string[]
  reorder_status?: string[]

  movement?: string[]
  category?: string[]
  branch?: string[]
  item?: string[]
  search?: string

  date_from?: string
  date_to?: string
}

interface RawResponse {
  status_code: number
  detail: string
  data: {

    rows?: StockRow[]
    kpis: InventoryKpis
    movement_kpis: MovementKpis
    references: InventoryReferences
    issuance: IssuancePeriod
    period: ResolvedPeriod
    coverage: Coverage
    stock_days: StockDays
    movement_split: MovementBucket[]
    rank_split: RankBucket[]
    movement_by_branch: BranchMovement[]
    issuance_windows: IssuanceWindows
    stock_health: LabelValue[]
    statuses: string[]
    reorder_statuses: string[]
    movement_classes: string[]
    branches: string[]
    items: string[]
    item_categories: string[]
  }
}


export interface InventoryReferences {
  items: ReferenceSet
  dead: ReferenceSet
  fast: ReferenceSet
  issued_12m: ReferenceSet
  issued_3m: ReferenceSet
  out_of_stock: ReferenceSet
  below_reorder: ReferenceSet

  issuance: ReferenceSet

  movement: Record<string, ReferenceSet>

  rank: Record<string, Record<string, ReferenceSet>>
}


export interface RankBucket {
  rank: 'A' | 'B' | 'C'
  value: number
  positions: number
  value_pct: number | null

  being_imported: number
  below_reorder: number
  out_of_stock: number
}


export interface IssuancePeriod {
  value: number
  items: number
  lines: number
  quantity: number
}

export interface InventoryDashboardResponse {
  rows?: StockRow[]
  kpis: InventoryKpis
  references: InventoryReferences
  issuance: IssuancePeriod

  period: ResolvedPeriod
  coverage: Coverage
  movementKpis: MovementKpis
  stockDays: StockDays
  movementSplit: MovementBucket[]
  rankSplit: RankBucket[]
  movementByBranch: BranchMovement[]
  issuanceWindows: IssuanceWindows
  stockHealth: LabelValue[]
  statuses: string[]
  reorderStatuses: string[]
  movementClasses: string[]
  branches: string[]
  items: string[]
  itemCategories: string[]
}

export async function getInventoryDashboard(filters: InventoryDashboardFilters = {}): Promise<InventoryDashboardResponse> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (Array.isArray(value)) {
      for (const v of value) params.append(key, v)
    } else if (value) {
      params.set(key, value)
    }
  }
  const qs = params.toString()
  const { data } = await apiFetch<RawResponse>(`/dashboard/inventory${qs ? `?${qs}` : ''}`)
  return {
    rows: data.rows,
    kpis: data.kpis,
    references: data.references,
    issuance: data.issuance,
    period: data.period,
    coverage: data.coverage,
    movementKpis: data.movement_kpis,
    stockDays: data.stock_days,
    movementSplit: data.movement_split,
    rankSplit: data.rank_split,
    movementByBranch: data.movement_by_branch,
    issuanceWindows: data.issuance_windows,
    stockHealth: data.stock_health,
    statuses: data.statuses,
    reorderStatuses: data.reorder_statuses,
    movementClasses: data.movement_classes,
    branches: data.branches,
    items: data.items,
    itemCategories: data.item_categories,
  }
}
