import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { Filter } from 'lucide-react'

export interface Range { from: string; to: string }
export const EMPTY_RANGE: Range = { from: '', to: '' }
export const rangeActive = (r: Range) => !!(r.from || r.to)

export interface ListOption { value: string; label: string }

const BOX_WIDTH = 280
const MARGIN = 8

function Popover({ active, label, children }: {
  active: boolean
  label: string
  children: (close: () => void) => ReactNode
}) {
  const [open, setOpen] = useState(false)
  const [pos, setPos] = useState<{ top: number; left: number; maxHeight: number } | null>(null)
  const buttonRef = useRef<HTMLButtonElement>(null)
  const boxRef = useRef<HTMLDivElement>(null)

  const place = () => {
    const r = buttonRef.current?.getBoundingClientRect()
    if (!r) return
    const left = Math.min(Math.max(MARGIN, r.left), window.innerWidth - BOX_WIDTH - MARGIN)
    const top = r.bottom + 4
    setPos({ top, left, maxHeight: Math.max(220, window.innerHeight - top - MARGIN) })
  }

  useLayoutEffect(() => { if (open) place() }, [open])

  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => {
      const t = e.target as Node
      if (boxRef.current?.contains(t) || buttonRef.current?.contains(t)) return
      setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    const onMove = () => place()
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    window.addEventListener('resize', onMove)
    window.addEventListener('scroll', onMove, true)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
      window.removeEventListener('resize', onMove)
      window.removeEventListener('scroll', onMove, true)
    }
  }, [open])

  return (
    <>
      <button
        ref={buttonRef}
        type="button"
        onClick={(e) => { e.stopPropagation(); setOpen((o) => !o) }}
        className={`ml-1 inline-flex h-5 w-5 items-center justify-center rounded align-middle hover:bg-surface ${
          active ? 'text-accent' : 'text-muted opacity-60 hover:opacity-100'}`}
        title={active ? `${label}: filtered — click to change` : `Filter ${label}`}
        aria-label={`Filter ${label}`}
        aria-expanded={open}
      >
        <Filter size={12} fill={active ? 'currentColor' : 'none'} />
      </button>
      {open && pos && createPortal(
        <div
          ref={boxRef}
          role="dialog"
          aria-label={`Filter ${label}`}
          onClick={(e) => e.stopPropagation()}
          style={{ position: 'fixed', top: pos.top, left: pos.left, width: BOX_WIDTH, maxHeight: pos.maxHeight }}
          className="z-50 flex flex-col overflow-hidden rounded-lg border border-line bg-surface text-sm font-normal normal-case text-ink shadow-lg"
        >
          {children(() => setOpen(false))}
        </div>,
        document.body,
      )}
    </>
  )
}

function Footer({ onClear, onApply, canApply = true }: { onClear: () => void; onApply: () => void; canApply?: boolean }) {
  return (
    <div className="flex items-center justify-between gap-2 border-t border-line px-3 py-2">
      <button type="button" onClick={onClear} className="text-xs text-muted hover:text-ink hover:underline">
        Clear filter
      </button>
      <button
        type="button"
        onClick={onApply}
        disabled={!canApply}
        className="rounded bg-brand px-3 py-1 text-xs font-medium text-on-brand disabled:opacity-40"
      >
        Apply
      </button>
    </div>
  )
}


export function ListColumnFilter({ label, options, value, onChange }: {
  label: string
  options: ListOption[]
  value: string[]
  onChange: (next: string[]) => void
}) {
  return (
    <Popover active={value.length > 0} label={label}>
      {(close) => <ListBody options={options} value={value} onChange={onChange} close={close} />}
    </Popover>
  )
}

function ListBody({ options, value, onChange, close }: {
  options: ListOption[]
  value: string[]
  onChange: (next: string[]) => void
  close: () => void
}) {
  const all = useMemo(() => options.map((o) => o.value), [options])
  const [draft, setDraft] = useState<Set<string>>(() => new Set(value.length ? value : all))
  const [search, setSearch] = useState('')

  const visible = options.filter((o) => o.label.toLowerCase().includes(search.trim().toLowerCase()))
  const allVisibleTicked = visible.length > 0 && visible.every((o) => draft.has(o.value))

  const toggle = (v: string) => setDraft((d) => {
    const next = new Set(d)
    if (next.has(v)) next.delete(v)
    else next.add(v)
    return next
  })
  const toggleVisible = () => setDraft((d) => {
    const next = new Set(d)
    for (const o of visible) {
      if (allVisibleTicked) next.delete(o.value)
      else next.add(o.value)
    }
    return next
  })

  const apply = () => {
    onChange(draft.size === all.length ? [] : all.filter((v) => draft.has(v)))
    close()
  }

  return (
    <>
      <div className="border-b border-line p-2">
        <input
          autoFocus
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search…"
          className="h-8 w-full rounded border border-line bg-surface px-2 text-sm placeholder:text-muted"
        />
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto py-1">
        {options.length === 0 ? (
          <p className="px-3 py-2 text-xs text-muted">No values to filter on.</p>
        ) : (
          <>
            <label className="flex cursor-pointer items-center gap-2 px-3 py-1 font-medium hover:bg-canvas-alt">
              <input type="checkbox" checked={allVisibleTicked} onChange={toggleVisible} />
              {search.trim() ? 'Select all search results' : 'Select all'}
            </label>
            {visible.map((o) => (
              <label key={o.value} className="flex cursor-pointer items-center gap-2 px-3 py-1 hover:bg-canvas-alt">
                <input type="checkbox" checked={draft.has(o.value)} onChange={() => toggle(o.value)} />
                <span className="truncate" title={o.label}>{o.label}</span>
              </label>
            ))}
            {visible.length === 0 && <p className="px-3 py-2 text-xs text-muted">No match.</p>}
          </>
        )}
      </div>
      <Footer onClear={() => { onChange([]); close() }} onApply={apply} canApply={draft.size > 0} />
    </>
  )
}


export function RangeColumnFilter({ label, kind, value, onChange, unit }: {
  label: string
  kind: 'number' | 'date'
  value: Range
  onChange: (next: Range) => void
  unit?: string
}) {
  return (
    <Popover active={rangeActive(value)} label={label}>
      {(close) => <RangeBody kind={kind} value={value} onChange={onChange} close={close} unit={unit} />}
    </Popover>
  )
}

function RangeBody({ kind, value, onChange, close, unit }: {
  kind: 'number' | 'date'
  value: Range
  onChange: (next: Range) => void
  close: () => void
  unit?: string
}) {
  const [draft, setDraft] = useState<Range>(value)
  const backwards = !!(draft.from && draft.to) && (
    kind === 'number' ? Number(draft.from) > Number(draft.to) : draft.from > draft.to)
  const input = (key: keyof Range, text: string) => (
    <label className="flex flex-col gap-1 text-xs text-muted">
      {text}{unit ? ` (${unit})` : ''}
      <input
        type={kind}
        step={kind === 'number' ? 'any' : undefined}
        value={draft[key]}
        onChange={(e) => setDraft((d) => ({ ...d, [key]: e.target.value }))}
        className="h-8 rounded border border-line bg-surface px-2 text-sm text-ink"
      />
    </label>
  )
  return (
    <>
      <div className="flex flex-col gap-2 p-3">
        {input('from', kind === 'date' ? 'From' : 'At least')}
        {input('to', kind === 'date' ? 'To' : 'At most')}
        {backwards && <p className="text-xs text-risk">“From” is after “to”.</p>}
      </div>
      <Footer onClear={() => { onChange(EMPTY_RANGE); close() }} onApply={() => { onChange(draft); close() }} canApply={!backwards} />
    </>
  )
}
