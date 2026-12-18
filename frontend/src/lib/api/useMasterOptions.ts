import { useEffect, useState } from 'react'
import type { SearchableOption } from '@/components/ui/SearchableSelect'


export function useMasterOptions<T>(fetcher: () => Promise<T[]>) {
  const [rows, setRows] = useState<T[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    setLoading(true)

    fetcher()
      .then((res) => { if (!cancelled) setRows(res) })
      .catch(() => { if (!cancelled) setRows([]) })
      .finally(() => { if (!cancelled) setLoading(false) })

    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return { rows, loading }
}


export function toOptions<T extends { id: number; name: string }>(
  rows: T[],
  hint?: (row: T) => string | undefined,
): SearchableOption<T>[] {
  return rows.map((row) => ({
    value: row.name,
    label: row.name,
    hint: hint?.(row),
    data: row,
  }))
}


export function isKnownMasterValue(
  rows: { name: string }[],
  value: string | undefined | null,
): boolean {
  const needle = value?.trim().toLowerCase()
  if (!needle) return true
  return rows.some((row) => row.name?.trim().toLowerCase() === needle)
}
