import { apiFetch } from './client'
import type { Coverage, ResolvedPeriod } from '@/components/PeriodFilter'
import type { ReferencePager, ReferenceSet } from '@/components/ReferenceList'

export type ImportsUnit = 'pieces' | 'consignments'
export type ImportsTabKey = 'shafts' | 'all'

export interface ImportsMetrics {
  arrivals: number
  measurable: number
  not_measurable: number
  on_time: number
  on_time_pct: number | null
  late: number
  avg_delay: number | null
  delayed: { late: number; overdue: number; total: number }
  avg_transit: number | null
  transit_n: number
  customs: number | null
  customs_n: number
  customs_excluded: number
  lead_time: number | null
  lead_n: number
}

export interface MonthlyRow {
  month: string
  arrivals: number
  measurable: number
  on_time_pct: number | null
  avg_delay: number | null
  delayed: number
}

export interface LeadRow {
  name: string
  arrivals: number
  lead_time: number | null
  lead_n: number
}

export interface PipelineRow {
  stage: string
  count: number
  value: number

  pieces: number | null
  statuses: string[]
}

export interface SupplierRow {
  supplier: string
  arrivals: number
  measurable: number
  on_time_pct: number | null
  avg_delay: number | null
  delayed: number
  late: number
  overdue: number
  lead_time: number | null
}

export interface DelayedRow {
  reference: string | null
  number: string | null
  supplier: string | null
  origin: string | null
  etd: string | null
  required: string | null
  eta_works: string | null
  status: string | null

  items: string[]

  lines: number

  weight: number
  kind: 'late' | 'overdue'
  days: number
}

export interface TransitRow {
  name: string
  arrivals: number
  measurable: number
  avg_transit: number | null
}

export const REF_KEYS = [
  'on_time', 'avg_delay', 'delayed', 'transit', 'customs', 'lead_time', 'monthly_on_time',
  'transit_country', 'lead_country', 'lead_supplier', 'pipeline',
] as const
export type ImportsRefKey = (typeof REF_KEYS)[number]

export interface ImportsTab {
  unit: ImportsUnit
  metrics: ImportsMetrics
  monthly: MonthlyRow[]
  lead_by_country: LeadRow[]
  lead_by_supplier: LeadRow[]
  pipeline: PipelineRow[]
  suppliers: SupplierRow[]
  recent_delayed: DelayedRow[]

  delayed_shaft_only: number | null
  transit_by_country: TransitRow[]
  refs: Record<ImportsRefKey, ReferenceSet>
  insights: string[]
}

export interface KpisImportsResponse {

  payload_version?: number
  tabs: Record<ImportsTabKey, ImportsTab>
  grace_days: number
  stages: { stage: string; statuses: string[] }[]
  today: string
  reference_page_size: number
  period: ResolvedPeriod
  coverage: Coverage
  filters: { countries: string[]; suppliers: string[] }
  countries: string[]
  suppliers: string[]
}

export interface KpisImportsFilters {
  date_from?: string
  date_to?: string
  country?: string[]
  supplier?: string[]
}

export async function getKpisImports(filters: KpisImportsFilters = {}): Promise<KpisImportsResponse> {
  const params = new URLSearchParams()
  if (filters.date_from) params.set('date_from', filters.date_from)
  if (filters.date_to) params.set('date_to', filters.date_to)
  for (const c of filters.country ?? []) params.append('country', c)
  for (const s of filters.supplier ?? []) params.append('supplier', s)
  const qs = params.toString()
  const { data } = await apiFetch<{ data: KpisImportsResponse }>(`/kpis/imports${qs ? `?${qs}` : ''}`)
  return data
}


export function kpisImportsRefPager(tab: ImportsTabKey, key: ImportsRefKey, filters: KpisImportsFilters = {}): ReferencePager {
  return async (page: number, search?: string) => {
    const params = new URLSearchParams({ tab, key, page: String(page) })
    if (search) params.set('list_search', search)
    if (filters.date_from) params.set('date_from', filters.date_from)
    if (filters.date_to) params.set('date_to', filters.date_to)
    for (const c of filters.country ?? []) params.append('country', c)
    for (const sp of filters.supplier ?? []) params.append('supplier', sp)
    const { data } = await apiFetch<{ data: ReferenceSet }>(`/kpis/imports/references?${params.toString()}`)
    return data
  }
}
