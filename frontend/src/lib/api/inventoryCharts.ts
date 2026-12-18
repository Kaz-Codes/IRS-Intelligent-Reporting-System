import { useQuery } from '@tanstack/react-query'

import { apiFetch } from './client'
import { DASHBOARD_QUERY_OPTIONS } from './queryOptions'
import type { ResolvedPeriod } from '@/components/PeriodFilter'

export interface TrendBucket {
  start: string
  end: string

  purchases: number | null
  issued: number | null
}

export interface PurchaseIssuanceTrend {
  granularity: 'daily' | 'weekly' | 'monthly'
  buckets: TrendBucket[]
  totals: { purchases: number; issued: number }
  coverage: {
    purchases: { min: string | null; max: string | null }
    issuance: { min: string | null; max: string | null }
  }
  period: ResolvedPeriod
}

export interface TopCategory {
  name: string
  quantity: number

  mixed_units: boolean

  amount: number

  available: number
  stock_days: number | null

  issued_in_period: number
  is_others: boolean
  member_count: number
}

export interface TopCategories {
  categories: TopCategory[]
  total_amount: number
  period: ResolvedPeriod
  period_days: number
}

export interface ChartFilters {
  start?: string
  end?: string
  branch?: string
}

function qs(filters: ChartFilters, extra: Record<string, string> = {}) {
  const params = new URLSearchParams()
  if (filters.start) params.set('start', filters.start)
  if (filters.end) params.set('end', filters.end)
  if (filters.branch) params.set('branch', filters.branch)
  for (const [k, v] of Object.entries(extra)) params.set(k, v)
  const s = params.toString()
  return s ? `?${s}` : ''
}

export async function getPurchaseIssuanceTrend(filters: ChartFilters = {}) {
  const { data } = await apiFetch<{ data: PurchaseIssuanceTrend }>(
    `/dashboard/inventory/purchase-issuance-trend${qs(filters)}`,
  )
  return data
}

export async function getTopCategories(filters: ChartFilters = {}) {
  const { data } = await apiFetch<{ data: TopCategories }>(
    `/dashboard/inventory/top-categories${qs(filters)}`,
  )
  return data
}

export function usePurchaseIssuanceTrend(filters: ChartFilters = {}) {
  return useQuery({
    queryKey: ['inventory-trend', filters],
    queryFn: () => getPurchaseIssuanceTrend(filters),
    ...DASHBOARD_QUERY_OPTIONS,
  })
}

export function useTopCategories(filters: ChartFilters = {}) {
  return useQuery({
    queryKey: ['inventory-top-categories', filters],
    queryFn: () => getTopCategories(filters),
    ...DASHBOARD_QUERY_OPTIONS,
  })
}
