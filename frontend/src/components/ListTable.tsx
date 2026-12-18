import { useEffect, useRef, useState, type ReactNode } from 'react'
import type { ListOption } from './ColumnFilter'

export const BLANKS = '(Blanks)'


export function TopScrolled({ className, children }: { className: string; children: ReactNode }) {
  const topRef = useRef<HTMLDivElement>(null)
  const bodyRef = useRef<HTMLDivElement>(null)
  const syncing = useRef(false)
  const [widths, setWidths] = useState({ content: 0, visible: 0 })

  useEffect(() => {
    const body = bodyRef.current
    if (!body) return
    const measure = () => setWidths({ content: body.scrollWidth, visible: body.clientWidth })
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(body)
    if (body.firstElementChild) observer.observe(body.firstElementChild)
    return () => observer.disconnect()
  }, [])

  const follow = (from: HTMLDivElement | null, to: HTMLDivElement | null) => {
    if (!from || !to) return
    if (syncing.current) { syncing.current = false; return }
    if (to.scrollLeft !== from.scrollLeft) {
      syncing.current = true
      to.scrollLeft = from.scrollLeft
    }
  }

  const overflowing = widths.content > widths.visible + 1

  return (
    <div className="flex flex-col gap-1">
      {overflowing && (
        <div
          ref={topRef}
          onScroll={() => follow(topRef.current, bodyRef.current)}
          className="overflow-x-auto overflow-y-hidden rounded-md [scrollbar-width:auto]"
          aria-hidden
        >
          <div style={{ width: widths.content, height: 1 }} />
        </div>
      )}
      <div
        ref={bodyRef}
        onScroll={() => follow(bodyRef.current, topRef.current)}
        onWheel={(e) => {
          const body = bodyRef.current
          if (!body) return
          const dx = e.shiftKey && !e.deltaX ? e.deltaY : e.deltaX
          if (dx && Math.abs(dx) >= Math.abs(e.shiftKey ? 0 : e.deltaY)) body.scrollLeft += dx
        }}
        className={className}
      >
        {children}
      </div>
    </div>
  )
}

export const plain = (values: string[]): ListOption[] => values.map((v) => ({ value: v, label: v }))

export const withBlanks = (values: string[]): ListOption[] => [...plain(values), { value: BLANKS, label: BLANKS }]


export function HeaderCell({ label, sortKey, sort, onToggle, align = 'left', filter }: {
  label: string
  sortKey?: string
  sort?: { key: string; dir: 'asc' | 'desc' } | null
  onToggle?: (key: string) => void
  align?: 'left' | 'right'
  filter?: ReactNode
}) {
  const active = !!sortKey && sort?.key === sortKey
  return (
    <th className={`whitespace-nowrap px-3 py-2 ${align === 'right' ? 'text-right' : 'text-left'}`}>
      <span className="inline-flex items-center">
        {sortKey && onToggle ? (
          <button type="button" onClick={() => onToggle(sortKey)} className="select-none hover:text-ink">
            {label}
            <span className={`ml-1 ${active ? 'text-accent' : 'opacity-30'}`}>
              {active ? (sort!.dir === 'asc' ? '▲' : '▼') : '▲'}
            </span>
          </button>
        ) : (
          <span>{label}</span>
        )}
        {filter}
      </span>
    </th>
  )
}


export function Clip({ text, width, className = '' }: { text?: string | null; width: string; className?: string }) {
  const value = text?.trim() ? text : undefined
  return (
    <span className={`block truncate ${width} ${className}`} title={value}>
      {value ?? '—'}
    </span>
  )
}
