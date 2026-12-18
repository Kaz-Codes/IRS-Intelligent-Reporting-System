import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { List, ChevronLeft, ChevronRight, Loader2, Search, X } from 'lucide-react'

export interface ReferenceItem {
  id: number | string

  reference: string

  detail?: string | null

  meta?: string | null

  badge?: string | null

  group?: string | null
}


export interface ReferenceSet {
  total: number

  unit?: string

  groups?: number | null
  group_unit?: string | null
  page: number
  page_size: number
  pages: number
  items: ReferenceItem[]

  weight_total?: number
  weight_unit?: string
}


function countOf(n: number, noun = 'record'): string {
  return `${n.toLocaleString()} ${noun}${n === 1 ? '' : 's'}`
}


function matchesLocally(item: ReferenceItem, term: string): boolean {
  const haystack = [item.reference, item.detail, item.meta, item.badge]
    .filter(Boolean)
    .join(' ')
    .toLowerCase()
  return haystack.includes(term)
}

const SEARCH_DEBOUNCE_MS = 300


export type ReferencePager = (page: number, search?: string) => Promise<ReferenceSet>

const PANEL_WIDTH = 360
const GAP = 8
const MARGIN = 8

export function ReferenceList({
  label, refs, fetchPage, lazy = false,
}: {
  label: string
  refs?: ReferenceSet
  fetchPage?: ReferencePager

  lazy?: boolean
}) {
  const [open, setOpen] = useState(false)
  const opened = useRef(false)
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null)
  const [current, setCurrent] = useState<ReferenceSet | undefined>(refs)
  const [loading, setLoading] = useState(false)
  const [search, setSearch] = useState('')
  const triggerRef = useRef<HTMLButtonElement>(null)
  const panelRef = useRef<HTMLDivElement>(null)
  const listRef = useRef<HTMLDivElement>(null)
  const searchInputRef = useRef<HTMLInputElement>(null)
  const id = useId()

  const fetchPageRef = useRef(fetchPage)
  useEffect(() => { fetchPageRef.current = fetchPage })

  useEffect(() => { setCurrent(refs); setSearch('') }, [refs])

  const searchMounted = useRef(false)

  if (open && !opened.current) {
    opened.current = true
    searchMounted.current = true
  }

  useEffect(() => {
    const pager = fetchPageRef.current
    if (!pager) return
    if (lazy && !opened.current) return
    if (!searchMounted.current) { searchMounted.current = true; return }

    const timer = setTimeout(async () => {
      setLoading(true)
      try {
        setCurrent(await pager(1, search))
        listRef.current?.scrollTo({ top: 0 })
      } finally {
        setLoading(false)
      }
    }, SEARCH_DEBOUNCE_MS)

    return () => clearTimeout(timer)
  }, [search, lazy])

  const place = useCallback(() => {
    const trigger = triggerRef.current
    if (!trigger) return

    const rect = trigger.getBoundingClientRect()
    const height = panelRef.current?.offsetHeight ?? 0

    const spaceBelow = window.innerHeight - rect.bottom
    const below = spaceBelow >= height + GAP + MARGIN || spaceBelow >= rect.top
    const top = below ? rect.bottom + GAP : Math.max(MARGIN, rect.top - height - GAP)

    const ideal = rect.right - PANEL_WIDTH
    const left = Math.min(
      Math.max(MARGIN, ideal),
      Math.max(MARGIN, window.innerWidth - PANEL_WIDTH - MARGIN),
    )

    setPos({ top, left })
  }, [])

  useEffect(() => {
    if (!open) return
    place()

    const onMove = () => place()
    window.addEventListener('scroll', onMove, true)
    window.addEventListener('resize', onMove)

    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    window.addEventListener('keydown', onKey)

    const onOutside = (e: PointerEvent) => {
      const t = e.target as Node
      if (triggerRef.current?.contains(t) || panelRef.current?.contains(t)) return
      setOpen(false)
    }
    document.addEventListener('pointerdown', onOutside)

    return () => {
      window.removeEventListener('scroll', onMove, true)
      window.removeEventListener('resize', onMove)
      window.removeEventListener('keydown', onKey)
      document.removeEventListener('pointerdown', onOutside)
    }
  }, [open, place])

  const goTo = useCallback(async (page: number) => {
    if (!fetchPage || !current || page < 1 || page > current.pages) return
    setLoading(true)
    try {
      setCurrent(await fetchPage(page, search))
      listRef.current?.scrollTo({ top: 0 })
    } finally {
      setLoading(false)
    }
  }, [fetchPage, current, search])

  if (!refs || refs.total === 0) return null
  if (!current) return null

  const { page, pages, total } = current
  const unit = current.unit ?? 'record'
  const groups = current.groups
  const groupUnit = current.group_unit
  const canPage = Boolean(fetchPage) && pages > 1
  const first = (page - 1) * current.page_size + 1
  const last = Math.min(page * current.page_size, total)

  const term = search.trim().toLowerCase()
  const localFilter = !fetchPage && term.length > 0
  const items = localFilter ? current.items.filter((it) => matchesLocally(it, term)) : current.items

  return (
    <span className="relative inline-flex">
      <button
        ref={triggerRef}
        type="button"
        aria-label={`Show the ${countOf(total, unit)} behind ${label}`}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        className="inline-flex h-5 w-5 items-center justify-center rounded text-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50"
        onClick={() => setOpen((v) => !v)}
      >
        <List size={14} />
      </button>

      {open && createPortal(
        <div
          ref={panelRef}
          id={id}
          style={{
            position: 'fixed',
            top: pos?.top ?? -9999,
            left: pos?.left ?? -9999,
            width: PANEL_WIDTH,
            visibility: pos ? 'visible' : 'hidden',
          }}
          className="z-[100] rounded-lg border border-line bg-surface shadow-lg"
        >
          <div className="flex items-baseline justify-between border-b border-line px-3 py-2">
            <p className="text-xs font-semibold text-ink">{label}</p>
            <p className="text-[11px] text-muted">
              {/* The true total, always — and where in it you are. */}
              {pages > 1
                ? `${first.toLocaleString()}–${last.toLocaleString()} of ${countOf(total, unit)}`
                : countOf(total, unit)}
              {current.weight_unit === 'pieces' && current.weight_total !== undefined
                ? ` · ${current.weight_total.toLocaleString()} pieces`
                : ''}
            </p>
          </div>

          {/* Says plainly that the rows are LINES and how many parents they
              belong to, so the tile's own count stays reconcilable with the
              list instead of merely differing from it. Skipped while
              local-filtering: `groups` still describes the loaded set, not
              the narrowed one, and restating it here would misquote it. */}
          {!localFilter && groups != null && groupUnit && (
            <p className="border-b border-line bg-brand-soft/40 px-3 py-1.5 text-[11px] text-muted">
              {countOf(total, unit)} across {countOf(groups, groupUnit)}
            </p>
          )}

          <div className="relative border-b border-line px-2 py-1.5">
            <Search size={12} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted" />
            <input
              ref={searchInputRef}
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={`Search ${unit}s…`}
              aria-label={`Search the ${label} list`}
              className="w-full rounded border border-line bg-canvas py-1 pl-6 pr-6 text-[11px] text-ink outline-none placeholder:text-muted focus:border-brand/60"
            />
            {search && (
              <button
                type="button"
                onClick={() => setSearch('')}
                aria-label="Clear search"
                className="absolute right-3.5 top-1/2 -translate-y-1/2 text-muted hover:text-ink"
              >
                <X size={12} />
              </button>
            )}
          </div>

          <div ref={listRef} className="relative max-h-72 overflow-y-auto">
            {loading && (
              <div className="absolute inset-0 z-10 flex items-center justify-center bg-surface/70">
                <Loader2 size={16} className="animate-spin text-muted" />
              </div>
            )}
            {items.length === 0 && (
              <p className="px-3 py-4 text-center text-[11px] text-muted">
                No {unit}s match "{search.trim()}".
              </p>
            )}
            {items.map((r, idx) => (
              <div key={r.id}>
                {r.group && r.group !== items[idx - 1]?.group && (
                  <p className="bg-canvas-alt px-3 py-1 text-[10px] font-semibold uppercase tracking-wide text-muted">{r.group}</p>
                )}
              <div className="border-b border-line px-3 py-2 last:border-b-0">
                <div className="flex items-baseline justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-ink">{r.reference}</span>
                  {r.badge && (
                    <span className="shrink-0 text-[11px] font-medium text-muted">{r.badge}</span>
                  )}
                </div>
                {r.detail && <p className="mt-0.5 truncate text-xs text-ink">{r.detail}</p>}
                <p className="mt-0.5 truncate text-[11px] text-muted">{r.meta || '—'}</p>
              </div>
              </div>
            ))}
          </div>

          {localFilter && (
            <p className="border-t border-line px-3 py-1.5 text-[11px] text-muted">
              {items.length.toLocaleString()} match{items.length === 1 ? '' : 'es'} in the{' '}
              {total.toLocaleString()} loaded {unit}{total === 1 ? '' : 's'} — this list can't
              fetch further pages to search.
            </p>
          )}

          {canPage && (
            <div className="flex items-center justify-between border-t border-line px-2 py-1.5">
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => goTo(page - 1)}
                className="inline-flex h-6 items-center gap-0.5 rounded px-1.5 text-[11px] text-muted transition-colors hover:text-ink disabled:pointer-events-none disabled:opacity-40"
              >
                <ChevronLeft size={12} /> Prev
              </button>
              <span className="text-[11px] text-muted">
                Page {page.toLocaleString()} of {pages.toLocaleString()}
              </span>
              <button
                type="button"
                disabled={page >= pages || loading}
                onClick={() => goTo(page + 1)}
                className="inline-flex h-6 items-center gap-0.5 rounded px-1.5 text-[11px] text-muted transition-colors hover:text-ink disabled:pointer-events-none disabled:opacity-40"
              >
                Next <ChevronRight size={12} />
              </button>
            </div>
          )}

          {/* A list we cannot page through says so, rather than looking complete.
              Suppressed while local-filtering — the paragraph above already
              covers it, and both at once would say the same thing twice. */}
          {!canPage && !localFilter && pages > 1 && (
            <p className="border-t border-line px-3 py-1.5 text-[11px] text-muted">
              Showing the first {items.length} of {total.toLocaleString()}.
            </p>
          )}
        </div>,
        document.body,
      )}
    </span>
  )
}
