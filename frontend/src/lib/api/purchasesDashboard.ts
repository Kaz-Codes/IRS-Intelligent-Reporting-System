import { apiFetch } from './client'
import type { Coverage, ResolvedPeriod } from '@/components/PeriodFilter'

export interface BranchRow {

  [key: string]: string | number | null

  branch: string | null
  value: number
  value_pct: number | null
  orders: number
}

export interface PurchasesByBranch {
  rows: BranchRow[]

  unstated: BranchRow | null

  shared_orders: number
}


export interface PurchasePopulation {

  in_house: 'excluded' | 'included'
  in_house_suppliers: string[]
  non_suppliers: string[]
  excluded_branches: string[]
}


export function populationNote(p: PurchasePopulation | undefined): string | undefined {
  if (!p) return undefined
  const house = p.in_house === 'excluded'
    ? 'Purchases from in-house suppliers (Blueforge Engineering) are left out of this group-wide view, because they are money the group paid itself; choose a branch to include them.'
    : 'With branches chosen, purchases from in-house suppliers (Blueforge Engineering) are included.'
  return `${house} Import (HQ1) is not a supplier and is never counted, and the branches ${p.excluded_branches.join(' and ')} are outside the purchases scope.`
}

export interface PurchaseTotals {
  value: number

  orders: number
}


export interface BranchValueSeries {
  branch: string

  key: string

  overall: boolean
  value: number
  orders: number

  peak: number

  months: number
}

export interface BranchMonthlyValue {

  months: string[]
  series: BranchValueSeries[]

  rows: Array<Record<string, string | number>>

  undated_records: number
}

/* ------------------------------------- THE CATEGORY-MONTH DIALOG
 *
 * Clicking a month on the by-category grid opens a dialog, not an in-panel
 * table. It answers three questions about that one cell: what was bought,
 * what each of those items has cost over time, and who sold it — which is
 * the supplier comparison the in-panel table could only half make.
 *
 * NONE OF IT IS IN THE DASHBOARD PAYLOAD. A cell holds a median of 28 items
 * and as many as 289, over 27 categories and 50 months; shipping that would
 * be orders of magnitude past this screen's "aggregates only, payloads in
 * KBs" design. All three are fetched when the dialog opens.
 */


export interface CategoryItemRow {
  id: string
  reference: string
  detail?: string | null
  meta?: string | null
  badge?: string | null
  item_code: string | null
  item: string | null
  uom: string | null
  spend: number
  spend_pct: number
  quantity: number
  orders: number

  suppliers: number
}


export interface ItemSupplierRow {
  supplier: string

  price: number | null
  spend: number
  orders: number

  months?: number
}


export interface ItemPurchaseRow {

  order: string | null
  supplier: string
  date: string | null
  price: number | null
  spend: number

  base: number
}


export interface ItemPricePoint {
  month: string
  price: number | null

  orders: number
  suppliers: ItemSupplierRow[]
}


export interface ItemPriceSeries {
  item_code: string | null
  item: string | null
  specification: string | null
  material: string | null
  standard: string | null
  uom: string | null
  quantity: number
  value: number

  basis: 'quantity' | 'weight' | null

  points: ItemPricePoint[]

  scope_month: string | null

  purchases: ItemPurchaseRow[]

  suppliers: ItemSupplierRow[]

  spread: {
    cheapest: string
    cheapest_price: number | null
    dearest: string
    dearest_price: number | null
    ratio: number | null
  } | null
  low: number | null
  high: number | null
  latest: number | null
  months: number
  orders_used: number

  orders_excluded: number
}

/* ------------------------------------------- STEP 4 — BY CATEGORY
 *
 * The same spend cut by CATEGORY rather than by branch, in its own card. One
 * panel per category, for a sharper version of the branch grid's reason: the
 * biggest category's spend is about 85,000x the smallest's, so a single
 * shared axis would draw twenty-six flat lines beside Raw Materials & Alloys.
 */


export interface CategoryValueSeries {
  category: string

  key: string

  overall: boolean

  rank: number
  value: number
  orders: number

  peak: number

  months: number
}

export interface CategoryMonthlyValue {
  months: string[]
  series: CategoryValueSeries[]

  rows: Array<Record<string, string | number>>

  shown: number

  categories: number

  uncategorised_records: number
  undated_records: number
}


export interface CategorySupplierRow {
  id: string
  reference: string
  detail?: string | null
  meta?: string | null
  badge?: string | null
  spend: number
  spend_pct: number
  orders: number
}


export interface ItemIdentity {
  item_code: string | null
  item: string | null
  specification: string | null
  material: string | null
  standard: string | null
  uom: string | null
}

export interface TopItem extends ItemIdentity {
  quantity: number
  value: number

  value_pct: number | null
  orders: number
  suppliers: number

  items_in_period: number

  top_by_value: {
    item_code: string
    item: string | null
    value: number
    quantity: number
  } | null
}

export interface MonthlyTopItem extends ItemIdentity {
  month: string
  quantity: number
  value: number
  orders: number

  items: number
}

export interface TopItemByMonth {
  rows: MonthlyTopItem[]

  units: string[]
  items: number
}

export interface PricePoint {
  month: string
  price: number | null

  orders: number
}

export interface PurchasesDashboardFilters {
  status?: string[]
  supplier?: string[]
  branch?: string[]
  item_category?: string[]
  mop?: string[]
  sourcing_o?: string[]
  po_from_date?: string
  po_to_date?: string

  date_from?: string
  date_to?: string

  date_field?: string

  search?: string
}

interface RawResponse {
  status_code: number
  detail: string
  data: {
    totals: PurchaseTotals
    population: PurchasePopulation
    by_branch: PurchasesByBranch
    branch_order: string[]
    by_branch_month: BranchMonthlyValue
    top_item: TopItem | null
    top_item_by_month: TopItemByMonth
    by_category_month: CategoryMonthlyValue
    period: ResolvedPeriod
    coverage: Coverage
    date_field: string
    date_field_options: { value: string; label: string }[]
    statuses: string[]
    suppliers: string[]
    branches: string[]
    sourcing_officers: string[]
    mops: string[]
    item_categories: string[]
  }
}


export interface PurchasesDashboardResponse {
  totals: PurchaseTotals
  population: PurchasePopulation
  byBranch: PurchasesByBranch
  branchOrder: string[]
  byBranchMonth: BranchMonthlyValue
  topItem: TopItem | null
  topItemByMonth: TopItemByMonth
  byCategoryMonth: CategoryMonthlyValue
  period: ResolvedPeriod
  coverage: Coverage
  dateField: string
  dateFieldOptions: { value: string; label: string }[]
  statuses: string[]
  suppliers: string[]
  branches: string[]
  sourcingOfficers: string[]
  mops: string[]
  itemCategories: string[]
}

export async function getPurchasesDashboard(filters: PurchasesDashboardFilters = {}): Promise<PurchasesDashboardResponse> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (Array.isArray(value)) {
      for (const v of value) params.append(key, v)
    } else if (value) {
      params.set(key, value)
    }
  }
  const qs = params.toString()
  const { data } = await apiFetch<RawResponse>(`/dashboard/purchases${qs ? `?${qs}` : ''}`)
  return {
    totals: data.totals,
    population: data.population,
    byBranch: data.by_branch,
    branchOrder: data.branch_order,
    byBranchMonth: data.by_branch_month,
    topItem: data.top_item,
    topItemByMonth: data.top_item_by_month,
    byCategoryMonth: data.by_category_month,
    period: data.period,
    coverage: data.coverage,
    dateField: data.date_field,
    dateFieldOptions: data.date_field_options,
    statuses: data.statuses,
    suppliers: data.suppliers,
    branches: data.branches,
    sourcingOfficers: data.sourcing_officers,
    mops: data.mops,
    itemCategories: data.item_categories,
  }
}


export async function getItemPriceSeries(
  itemCode: string,
  filters: PurchasesDashboardFilters = {},

  month?: string | null,
): Promise<ItemPriceSeries | null> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (Array.isArray(value)) {
      for (const v of value) params.append(key, v)
    } else if (value) {
      params.set(key, value)
    }
  }
  params.set('item_code', itemCode)
  if (month) params.set('month', month)
  const { data } = await apiFetch<{ data: ItemPriceSeries | null }>(
    `/dashboard/purchases/item-price?${params.toString()}`)
  return data
}
