import { useQuery } from '@tanstack/react-query'
import { getKpisLogistics, type KpisLogisticsFilters } from './kpisLogistics'
import { DASHBOARD_QUERY_OPTIONS } from './queryOptions'

export function useKpisLogistics(filters: KpisLogisticsFilters = {}) {
  return useQuery({
    queryKey: ['kpis-logistics', filters],
    queryFn: () => getKpisLogistics(filters),
    ...DASHBOARD_QUERY_OPTIONS,
  })
}
