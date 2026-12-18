import { queryClient } from '@/lib/queryClient'


export function invalidateLogisticsDashboards() {
  queryClient.invalidateQueries({ queryKey: ['logistics-shipments'] })
  queryClient.invalidateQueries({ queryKey: ['logistics-packing'] })
  queryClient.invalidateQueries({ queryKey: ['logistics-transport'] })
  queryClient.invalidateQueries({ queryKey: ['overview-dashboard'] })
}
