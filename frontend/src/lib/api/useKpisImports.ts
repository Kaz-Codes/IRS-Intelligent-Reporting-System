import { useQuery } from '@tanstack/react-query'
import { getKpisImports, type KpisImportsFilters } from './kpisImports'
import { DASHBOARD_QUERY_OPTIONS } from './queryOptions'

export function useKpisImports(filters: KpisImportsFilters = {}) {
  return useQuery({
    queryKey: ['kpis-imports', filters],
    queryFn: () => getKpisImports(filters),
    ...DASHBOARD_QUERY_OPTIONS,
  })
}
