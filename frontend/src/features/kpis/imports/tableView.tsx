import { useMemo, useState, type ReactNode } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react'
import { ColumnFilter } from '@/features/inventory/ColumnFilter'

export type Cell = string | number | null | undefined
type Dir = 'asc' | 'desc'

function compare(a: Cell, b: Cell, dir: Dir): number {
  const an = a === null || a === undefined || a === ''
  const bn = b === null || b === undefined || b === ''
  if (an && bn) return 0
  if (an) return 1 // empty values sort last in both directions
  if (bn) return -1
  const c = typeof a === 'number' && typeof b === 'number'
    ? a - b
    : String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: 'base' })
  return dir === 'asc' ? c : -c
}

export interface ColumnDef<T> {
  key: string
  label: string
  get: (row: T) => Cell

  filter?: 'options' | 'text'
  align?: 'left' | 'right'
}

export function useTableView<T>(rows: T[], columns: ColumnDef<T>[]) {
  const [sort, setSort] = useState<{ key: string; dir: Dir } | null>(null)
  const [picked, setPicked] = useState<Record<string, string[]>>({})
  const [typed, setTyped] = useState<Record<string, string>>({})

  const filtersOn = Object.values(picked).some((v) => v.length > 0) || Object.values(typed).some((v) => v.trim() !== '')

  const options = useMemo(() => {
    const out: Record<string, string[]> = {}
    for (const c of columns) {
      if (c.filter !== 'options') continue
      const set = new Set<string>()
      for (const r of rows) {
        const v = c.get(r)
        if (v !== null && v !== undefined && v !== '') set.add(String(v))
      }
      out[c.key] = [...set].sort((a, b) => a.localeCompare(b))
    }
    return out
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows])

  const view = useMemo(() => {
    const indexed = rows.map((row, i) => ({ row, i }))
    const kept = indexed.filter(({ row }) => columns.every((c) => {
      const v = c.get(row)
      const sel = picked[c.key]
      if (sel && sel.length > 0 && !sel.includes(String(v ?? ''))) return false
      const t = typed[c.key]?.trim().toLowerCase()
      if (t && !String(v ?? '').toLowerCase().includes(t)) return false
      return true
    }))
    const col = sort ? columns.find((c) => c.key === sort.key) : undefined
    if (sort && col) kept.sort((x, y) => compare(col.get(x.row), col.get(y.row), sort.dir))
    return kept
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, sort, picked, typed])

  const toggleSort = (key: string) =>
    setSort((s) => (s?.key !== key ? { key, dir: 'asc' } : s.dir === 'asc' ? { key, dir: 'desc' } : null))
  const clear = () => { setPicked({}); setTyped({}) }

  return { view, sort, toggleSort, picked, setPicked, typed, setTyped, options, filtersOn, clear }
}

type View<T> = ReturnType<typeof useTableView<T>>

const TH = 'whitespace-nowrap px-2 py-1.5 text-xs font-semibold text-muted'

export function SortableTh<T>({ col, v, extra }: { col: ColumnDef<T>; v: View<T>; extra?: ReactNode }) {
  const active = v.sort?.key === col.key
  const dir = active ? v.sort!.dir : null
  const Icon = dir === 'asc' ? ArrowUp : dir === 'desc' ? ArrowDown : ArrowUpDown
  const right = col.align === 'right'
  return (
    <th scope="col" className={`${TH} ${right ? 'text-right' : 'text-left'}`}
      aria-sort={dir === 'asc' ? 'ascending' : dir === 'desc' ? 'descending' : 'none'}>
      <span className={`inline-flex items-center ${right ? 'justify-end' : ''}`}>
        <button type="button" onClick={() => v.toggleSort(col.key)}
          className="inline-flex items-center gap-1 rounded hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50"
          aria-label={`Sort by ${col.label}${dir ? `, currently ${dir === 'asc' ? 'ascending' : 'descending'}` : ''}`}>
          {col.label}
          <Icon size={12} className={active ? 'text-brand' : 'opacity-50'} aria-hidden />
        </button>
        {col.filter === 'options' && (
          <ColumnFilter portal label={col.label} options={v.options[col.key] ?? []} searchable
            selected={v.picked[col.key] ?? []}
            onChange={(next) => v.setPicked((p) => ({ ...p, [col.key]: next }))} />
        )}
        {col.filter === 'text' && (
          <ColumnFilter portal label={col.label} textValue={v.typed[col.key] ?? ''}
            onTextChange={(next) => v.setTyped((t) => ({ ...t, [col.key]: next }))} />
        )}
        {extra}
      </span>
    </th>
  )
}


export function FilterStatus<T>({ v, total }: { v: View<T>; total: number }) {
  if (!v.filtersOn) return null
  return (
    <p className="mb-2 flex items-center gap-3 text-xs text-muted" role="status">
      <span>{v.view.length} of {total} rows</span>
      <button type="button" onClick={v.clear} className="text-brand underline underline-offset-2">Clear filters</button>
    </p>
  )
}
