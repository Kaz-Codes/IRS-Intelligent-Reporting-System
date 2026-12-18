import { apiFetch } from './client'
import type { ReferenceSet, ReferencePager } from '@/components/ReferenceList'

type Query = Record<string, string | number | boolean | string[] | undefined | null>

function toParams(query: Query): URLSearchParams {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null || value === '') continue
    if (Array.isArray(value)) {
      for (const v of value) params.append(key, v)
    } else {
      params.set(key, String(value))
    }
  }
  return params
}

function pagerFor(path: string) {

  return (key: string, query: Query = {}): ReferencePager => async (page: number, search?: string) => {
    const params = toParams({ ...query, key, page, list_search: search })
    const { data } = await apiFetch<{ data: ReferenceSet }>(`${path}?${params.toString()}`)
    return data
  }
}

export const overviewRefPager = pagerFor('/dashboard/overview/references')
export const importsRefPager = pagerFor('/dashboard/imports/references')
export const purchasesRefPager = pagerFor('/dashboard/purchases/references')
export const inventoryRefPager = pagerFor('/dashboard/inventory/references')


export const logisticsRefPager = pagerFor('/dashboard/logistics/references')
