import { apiFetch } from './client'
import type { Coverage, ResolvedPeriod } from '@/components/PeriodFilter'
import type { ReferencePager, ReferenceSet } from '@/components/ReferenceList'

export type SegmentKey = 'foundries' | 'machine_shops'
export type TabKey = 'executive' | SegmentKey
export type KpiStatus = 'on_target' | 'off_target'

export interface Factory { code: string; name: string; segment: SegmentKey }
export interface SegmentDef { key: SegmentKey; label: string; codes: string[] }
export interface ScopeDef { label: string; codes: string[] }

export interface Figure { label: string; value: number | null; kind: string }
export interface Bucket { label: string; count: number }

export interface KpiScopeValue {
  value: number | null
  kind: string
  support: Figure[]
  measures: Record<string, number | null>
  buckets?: Bucket[]
  status: KpiStatus | null
  gap: number | null
  gap_unit: string | null
  gap_text: string | null
}

export interface FactoryCard {
  scope: string
  code: string
  name: string
  available: number | null
  stock_days: number | null
  turnover: number | null
  purchases: number | null
  issued: number | null
  issued_lines: number
  refs: { purchases?: ReferenceSet | null; issuance?: ReferenceSet | null }
}

export interface Kpi {
  key: string
  pillar: string
  name: string
  description: string
  formula: string
  unit: string
  target: string
  window: { kind: string; text: string; detail: string | null }
  cadence: string
  owner: string
  source: string
  values: Record<string, KpiScopeValue>
  insights: Record<TabKey, string | null>
  refs: Partial<Record<TabKey, ReferenceSet>>
}

export interface HeadlineFigure {
  label: string
  main: { value: number | null; kind: string }
  support: Figure[]
}

export interface MovementClass { count: number; value: number; share?: number | null }
export interface MovementScope { fast: MovementClass; slow: MovementClass; dead: MovementClass }
export type MovementClassKey = 'fast' | 'slow' | 'dead'

export type CardClassKey = MovementClassKey | 'new_stock'

export interface PurchaseIssuanceRow { category: string; purchased: number; issued: number; net: number }
export interface PurchaseIssuance {
  rows: PurchaseIssuanceRow[]
  categories_total: number
  purchased_total: number
  issued_total: number
}

export interface BranchRow {
  scope: string
  label: string
  total_requests: number
  fulfilled: number
  partial: number
  open: number
  fill_pct: number | null
  aged: number
}

export interface DataSource { label: string; table: string; window: string; lines: number; with_available?: number; value: number | null }
export interface Step90 { step: number; title: string; text: string }

export interface KpisStoresResponse {

  payload_version?: number
  period: ResolvedPeriod
  coverage: Coverage
  effective_days: number
  latest_issuance: string | null
  latest_prepare: string | null
  factories: Factory[]
  segments: SegmentDef[]
  scopes: Record<string, ScopeDef>
  pillars: string[]
  factory_cards: FactoryCard[]
  kpis: Kpi[]
  headline: HeadlineFigure[]
  stock_value: number
  movement: {
    scopes: Record<string, MovementScope>
    refs: Partial<Record<TabKey, Partial<Record<MovementClassKey, ReferenceSet>>>>
    windows: string
  }
  purchase_vs_issuance: Record<TabKey, PurchaseIssuance>
  branch_by_factory: {
    rows: BranchRow[]
    aged_label: string
    excluded_unmapped: number
    excluded_rejected: number
    latest_prepare_date: string | null
    note: string
  }
  data_sources: DataSource[]
  first_90_days: Step90[]
  reference_page_size: number
  standards: Record<string, number | string[]>
  targets?: Record<string, string>
  segment_tabs?: Partial<Record<SegmentKey, SegmentTab>>
  basis?: { available: string; positions: string; status: string }
}

export interface KpisStoresFilters { date_from?: string; date_to?: string }

export async function getKpisStores(filters: KpisStoresFilters = {}): Promise<KpisStoresResponse> {
  const params = new URLSearchParams()
  if (filters.date_from) params.set('date_from', filters.date_from)
  if (filters.date_to) params.set('date_to', filters.date_to)
  const qs = params.toString()
  const { data } = await apiFetch<{ data: KpisStoresResponse }>(`/kpis/stores${qs ? `?${qs}` : ''}`)
  return data
}


export function kpisStoresRefPager(filters: KpisStoresFilters = {}) {
  return (key: string, scope: string): ReferencePager =>
    async (page: number, search?: string) => {
      const params = new URLSearchParams({ key, scope, page: String(page) })
      if (search) params.set('list_search', search)
      if (filters.date_from) params.set('date_from', filters.date_from)
      if (filters.date_to) params.set('date_to', filters.date_to)
      const { data } = await apiFetch<{ data: ReferenceSet }>(`/kpis/stores/references?${params.toString()}`)
      return data
    }
}

/* ---------------- Foundries / Machine Shops tabs (`segment_tabs`) ---------------- */

export interface SegmentCard {
  scope: string
  code: string
  name: string
  stock_value: number | null
  available: number | null
  stock_days: number | null
  turnover: number | null
  fast: MovementClass
  slow: MovementClass
  dead: MovementClass
  new_stock: MovementClass
  refs: Partial<Record<CardClassKey, ReferenceSet>>
}

export interface PurchaseRow { category: string; is_others: boolean; purchased: number; issued: number; net: number }

export interface CategoryRow {
  category: string
  is_others: boolean
  available: number
  consumed: number
  stock_days: number | null
  turnover: number | null
  no_issuance: boolean
}

export interface RequestRow {
  scope: string
  label: string
  total: number
  fulfilled: number
  partial: number
  open: number
  fill_pct: number | null
}

export interface SegmentScope {
  label: string
  purchases_vs_issuance: {
    rows: PurchaseRow[]
    totals: { purchased: number; issued: number; net: number }
  }
  categories: {
    rows: CategoryRow[]
    totals: { available: number; consumed: number; stock_days: number | null; turnover: number | null }
  }
  requests: RequestRow
  refs: { partially_sourced?: ReferenceSet | null; pending?: ReferenceSet | null }
  insights: { purchases?: string | null; days?: string | null; requests?: string | null }
}

export interface SegmentTab {
  key: SegmentKey
  label: string
  codes: string[]
  cards: SegmentCard[]
  scopes: Record<string, SegmentScope>
  request_table: RequestRow[]
  labels: { partial: string; open: string }
}
