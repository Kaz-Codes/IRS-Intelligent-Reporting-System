import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { getBatches, getConsignment, type ApiConsignment, type ApiAllocationLine } from '@/lib/api/imports'

export interface BatchState {

  allocation: ApiAllocationLine[]

  batches: ApiConsignment[]

  batchSequence: number | null

  isSplit: boolean
  isFoundingBatch: boolean

  groupFrozen: {
    is_frozen: boolean
    frozen_by: { consignment_id: number; consignment_number: string | null } | null
    hard: string[]
    admin: string[]
  } | null
  loading: boolean
  refresh: () => void

  requestSave: () => Promise<boolean>
}

const EMPTY: BatchState = {
  allocation: [], batches: [], batchSequence: null,
  isSplit: false, isFoundingBatch: true, groupFrozen: null,
  loading: false, refresh: () => {},
  requestSave: async () => true,
}

const BatchCtx = createContext<BatchState>(EMPTY)

export function BatchProvider(
  { record, reloadKey = 0, onRequestSave, children }:
  {
    record: ApiConsignment | null
    reloadKey?: number
    onRequestSave?: () => Promise<boolean>
    children: ReactNode
  },
) {
  const [batches, setBatches] = useState<ApiConsignment[]>([])
  const [loading, setLoading] = useState(false)
  const id = record?.id ?? null

  const [detail, setDetail] = useState<ApiConsignment | null>(record)
  useEffect(() => { setDetail(record) }, [record])

  const refresh = useCallback(() => {
    if (id == null) { setBatches([]); return }
    setLoading(true)
    Promise.all([
      getBatches(id).catch(() => [] as ApiConsignment[]),
      getConsignment(id).catch(() => null),
    ])
      .then(([sibs, fresh]) => {
        setBatches(sibs)
        if (fresh) setDetail(fresh)
      })
      .finally(() => setLoading(false))
  }, [id])

  useEffect(() => { refresh() }, [refresh, reloadKey])

  const live = batches.filter((b) => !b.is_deleted)

  return (
    <BatchCtx.Provider value={{
      allocation: detail?.allocation ?? [],
      batches: live,
      batchSequence: detail?.batch_sequence ?? null,
      isSplit: live.length > 1,
      isFoundingBatch: (detail?.batch_sequence ?? 1) === 1,
      groupFrozen: detail?.group_frozen ?? null,
      loading,
      refresh,
      requestSave: onRequestSave ?? EMPTY.requestSave,
    }}>
      {children}
    </BatchCtx.Provider>
  )
}

export function useBatchContext() {
  return useContext(BatchCtx)
}


export function frozenReason(
  state: BatchState, key: string, isAdmin: boolean,
): string | null {
  const gf = state.groupFrozen
  if (!gf?.is_frozen) return null

  const where = gf.frozen_by?.consignment_number
    ? `batch ${gf.frozen_by.consignment_number} has arrived at works`
    : 'a batch on this order has arrived at works'

  if (gf.hard.includes(key)) {
    return `Settled — ${where}. Money has moved against it, so nobody can change it, including an admin.`
  }
  if (gf.admin.includes(key) && !isAdmin) {
    return `Settled — ${where}. An admin can still correct it.`
  }
  return null
}
