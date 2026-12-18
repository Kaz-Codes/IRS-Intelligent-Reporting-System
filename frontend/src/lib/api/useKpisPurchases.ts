import { useQuery } from '@tanstack/react-query'
import { getKpisPurchases, type KpisPurchasesFilters } from './kpisPurchases'
import { DASHBOARD_QUERY_OPTIONS } from './queryOptions'

export function useKpisPurchases(filters: KpisPurchasesFilters = {}) {
  return useQuery({
    queryKey: ['kpis-purchases', filters],
    queryFn: () => getKpisPurchases(filters),
    ...DASHBOARD_QUERY_OPTIONS,
  })
}
