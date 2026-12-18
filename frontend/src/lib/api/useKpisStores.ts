import { useQuery } from '@tanstack/react-query'
import { getKpisStores, type KpisStoresFilters } from './kpisStores'
import { DASHBOARD_QUERY_OPTIONS } from './queryOptions'

export function useKpisStores(filters: KpisStoresFilters = {}) {
  return useQuery({
    queryKey: ['kpis-stores', filters],
    queryFn: () => getKpisStores(filters),
    ...DASHBOARD_QUERY_OPTIONS,
  })
}
