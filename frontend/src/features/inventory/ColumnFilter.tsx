import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Filter, Search, X } from 'lucide-react'


export function ColumnFilter({
  label, options, selected, onChange, searchable = false,
  textValue, onTextChange, portal = false,
}: {
  label: string

  options?: string[]
  selected?: string[]
  onChange?: (next: string[]) => void
  searchable?: boolean
  textValue?: string
  onTextChange?: (next: string) => void

  portal?: boolean
}) {
  const [open, setOpen] = useState(false)
  const [term, setTerm] = useState('')
  const box = useRef<HTMLSpanElement>(null)
  const panel = useRef<HTMLDivElement>(null)
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null)

  const isText = !options
  const active = isText ? Boolean(textValue) : Boolean(selected?.length)

  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => {
      const t = e.target as Node
      if (box.current?.contains(t) || panel.current?.contains(t)) return
      setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  const place = () => {
    const btn = box.current?.getBoundingClientRect()
    if (!btn) return
    const height = panel.current?.offsetHeight ?? 0
    const width = 240
    const below = window.innerHeight - btn.bottom >= height + 12 || btn.top < height + 12
    const top = below ? btn.bottom + 4 : Math.max(8, btn.top - height - 4)
    const left = Math.min(Math.max(8, btn.left), Math.max(8, window.innerWidth - width - 8))
    setPos((old) => (old && old.top === top && old.left === left ? old : { top, left }))
  }
  useLayoutEffect(() => {
    if (!portal || !open) return
    place()
    const on = () => place()
    window.addEventListener('scroll', on, true)
    window.addEventListener('resize', on)
    return () => {
      window.removeEventListener('scroll', on, true)
      window.removeEventListener('resize', on)
    }
  })

  const shown = (options ?? []).filter(
    (o) => !term.trim() || o.toLowerCase().includes(term.trim().toLowerCase()),
  )

  const toggle = (option: string) => {
    const now = selected ?? []
    onChange?.(now.includes(option)
      ? now.filter((v) => v !== option)
      : [...now, option])
  }

  const wrap = (node: React.ReactNode) => (portal ? createPortal(node, document.body) : node)

  return (
    <span ref={box} className="relative inline-flex items-center">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-label={active
          ? `${label} filter, active — ${isText ? textValue : `${selected?.length} selected`}`
          : `Filter by ${label}`}
        aria-expanded={open}
        className={`ml-1 rounded p-0.5 transition-colors ${
          active ? 'bg-brand-soft text-brand' : 'text-muted hover:text-ink'
        }`}
      >
        <Filter size={12} fill={active ? 'currentColor' : 'none'} />
      </button>

      {open && wrap(
        <div ref={panel}
          style={portal ? { position: 'fixed', top: pos?.top ?? -9999, left: pos?.left ?? -9999,
                            width: 240, visibility: pos ? 'visible' : 'hidden' } : undefined}
          className={portal
            ? 'z-[100] rounded-lg border border-line bg-surface p-2 shadow-lg'
            : 'absolute left-0 top-full z-20 mt-1 w-60 rounded-lg border border-line bg-surface p-2 shadow-lg'}>
          {isText ? (
            <label className="relative block">
              <Search size={12} className="pointer-events-none absolute left-2 top-1/2 -translate-y-1/2 text-muted" />
              <input
                autoFocus
                value={textValue ?? ''}
                onChange={(e) => onTextChange?.(e.target.value)}
                placeholder={`Search ${label.toLowerCase()}…`}
                aria-label={`Search ${label}`}
                className="h-8 w-full rounded-md border border-line bg-surface pl-6 pr-2 text-xs normal-case tracking-normal text-ink placeholder:text-muted focus:border-brand focus:outline-none"
              />
            </label>
          ) : (
            <>
              {searchable && (
                <label className="relative mb-1.5 block">
                  <Search size={12} className="pointer-events-none absolute left-2 top-1/2 -translate-y-1/2 text-muted" />
                  <input
                    autoFocus
                    value={term}
                    onChange={(e) => setTerm(e.target.value)}
                    placeholder={`Search ${label.toLowerCase()}…`}
                    aria-label={`Search ${label} options`}
                    className="h-8 w-full rounded-md border border-line bg-surface pl-6 pr-2 text-xs normal-case tracking-normal text-ink placeholder:text-muted focus:border-brand focus:outline-none"
                  />
                </label>
              )}
              <div className="max-h-56 overflow-y-auto">
                {shown.length === 0 && (
                  <p className="px-1 py-2 text-xs normal-case tracking-normal text-muted">
                    No matching {label.toLowerCase()}.
                  </p>
                )}
                {shown.map((option) => (
                  <label key={option}
                    className="flex cursor-pointer items-center gap-2 rounded px-1 py-1 text-xs normal-case tracking-normal text-ink hover:bg-canvas-alt">
                    <input
                      type="checkbox"
                      checked={(selected ?? []).includes(option)}
                      onChange={() => toggle(option)}
                      className="accent-[var(--brand)]"
                    />
                    <span className="truncate" title={option}>{option}</span>
                  </label>
                ))}
              </div>
              {Boolean(selected?.length) && (
                <button
                  type="button"
                  onClick={() => onChange?.([])}
                  className="mt-1.5 inline-flex items-center gap-1 text-xs normal-case tracking-normal text-brand hover:underline"
                >
                  <X size={11} /> Clear {label.toLowerCase()}
                </button>
              )}
            </>
          )}
        </div>
      )}
    </span>
  )
}
