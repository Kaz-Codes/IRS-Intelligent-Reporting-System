import { createContext, useContext } from 'react'
import type { ReactNode } from 'react'
import type { ApiLogisticsOrder } from '@/lib/api/logistics'
import type { ExternalAllocationSource, PackageAllocation } from '../schema'


export interface LogisticsBatchState {

  batches: ApiLogisticsOrder[] | null

  isFounding: boolean

  isSplit: boolean
  batchesEver: number | null

  moDisplay: string | null
  loading: boolean
  refresh: () => void

  siblingPackages: ExternalAllocationSource[]
}

export const DEFAULT_LOGISTICS_BATCH_STATE: LogisticsBatchState = {
  batches: null,
  isFounding: true,
  isSplit: false,
  batchesEver: null,
  moDisplay: null,
  loading: false,
  refresh: () => {},
  siblingPackages: [],
}

const LogisticsBatchContext = createContext<LogisticsBatchState>(DEFAULT_LOGISTICS_BATCH_STATE)

export function useLogisticsBatch(): LogisticsBatchState {
  return useContext(LogisticsBatchContext)
}

export function LogisticsBatchProvider({ value, children }: { value: LogisticsBatchState; children: ReactNode }) {
  return <LogisticsBatchContext.Provider value={value}>{children}</LogisticsBatchContext.Provider>
}


export function siblingPackagesFrom(
  currentOrderId: number | null,
  batches: ApiLogisticsOrder[] | null,
): ExternalAllocationSource[] {
  if (!batches) return []
  return batches
    .filter((b) => b.id !== currentOrderId)
    .flatMap((b) => (b.packages ?? []).filter((p) => !p.is_deleted))
    .map((p) => ({
      allocations: Array.isArray(p.allocations) ? (p.allocations as PackageAllocation[]) : [],
    }))
}
