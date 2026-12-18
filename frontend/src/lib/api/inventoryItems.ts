import { useQuery, keepPreviousData } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { InventoryDashboardFilters } from './inventoryDashboard'

export type ItemClass = 'dead' | 'slow' | 'fast' | 'running_out' | 'out_of_stock'

export const ITEM_CLASSES: { value: ItemClass; label: string }[] = [
  { value: 'dead', label: 'Dead Stock' },
  { value: 'slow', label: 'Slow Moving' },
  { value: 'fast', label: 'Fast Moving' },
  { value: 'running_out', label: 'Running out soon' },
  { value: 'out_of_stock', label: 'Out of stock' },
]

export interface InventoryItemRow {
  item_code: string | null
  name: string | null

  specification: string | null

  available_qty: number | null
  available_value: number | null

  branch: string | null

  branch_name: string | null
  category: string | null

  days_of_cover: number | null

  issued_value: number | null
}

export interface InventoryItemsPage {
  total: number
  unit: string
  page: number
  page_size: number
  pages: number
  items: InventoryItemRow[]
}

interface RawResponse { data: InventoryItemsPage }

export interface InventoryItemsQuery
  extends Omit<InventoryDashboardFilters, 'branch' | 'category' | 'item'> {
  class: ItemClass
  branch?: string[] | string
  category?: string[] | string
  item?: string[] | string
  page?: number
  page_size?: number

  list_search?: string
}

export async function getInventoryItems(query: InventoryItemsQuery): Promise<InventoryItemsPage> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (Array.isArray(value)) {
      for (const v of value) params.append(key, v)
    } else if (value !== undefined && value !== null && value !== '') {
      params.set(key, String(value))
    }
  }
  const { data } = await apiFetch<RawResponse>(`/dashboard/inventory/items?${params.toString()}`)
  return data
}

export function useInventoryItems(query: InventoryItemsQuery) {
  return useQuery({
    queryKey: ['inventory-items', query],
    queryFn: () => getInventoryItems(query),
    placeholderData: keepPreviousData,
    staleTime: 60_000,
    retry: false,
  })
}
