import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Info } from 'lucide-react'

export interface MetricHelp {

  what: string

  how: string

  differs?: string

  standard?: string

  basis?: string

  notes?: { label: string; text: string }[]
}

const PANEL_WIDTH = 288 // w-72
const PANEL_WIDTH_WIDE = 420
const GAP = 8
const MARGIN = 8

export function MetricInfo({ help, label, wide = false }: { help: MetricHelp; label: string; wide?: boolean }) {
  const panelWidth = wide ? PANEL_WIDTH_WIDE : PANEL_WIDTH
  const [open, setOpen] = useState(false)
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const panelRef = useRef<HTMLDivElement>(null)
  const closeTimer = useRef<number | undefined>(undefined)
  const id = useId()

  const place = useCallback(() => {
    const trigger = triggerRef.current
    if (!trigger) return

    const rect = trigger.getBoundingClientRect()
    const height = panelRef.current?.offsetHeight ?? 0

    const spaceBelow = window.innerHeight - rect.bottom
    const below = spaceBelow >= height + GAP + MARGIN || spaceBelow >= rect.top
    const top = below ? rect.bottom + GAP : Math.max(MARGIN, rect.top - height - GAP)

    const ideal = rect.right - panelWidth
    const left = Math.min(
      Math.max(MARGIN, ideal),
      Math.max(MARGIN, window.innerWidth - panelWidth - MARGIN),
    )

    setPos({ top, left })
  }, [panelWidth])

  const show = useCallback(() => {
    window.clearTimeout(closeTimer.current)
    setOpen(true)
  }, [])

  const hide = useCallback(() => {
    window.clearTimeout(closeTimer.current)
    closeTimer.current = window.setTimeout(() => setOpen(false), 120)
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
      const target = e.target as Node
      if (triggerRef.current?.contains(target) || panelRef.current?.contains(target)) return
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

  useEffect(() => () => window.clearTimeout(closeTimer.current), [])

  return (
    <span className="relative inline-flex">
      <button
        ref={triggerRef}
        type="button"
        aria-label={`What is ${label}?`}
        aria-describedby={open ? id : undefined}
        aria-expanded={open}
        className="inline-flex h-5 w-5 items-center justify-center rounded text-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50"
        onMouseEnter={show}
        onMouseLeave={hide}
        onFocus={show}
        onBlur={hide}
        onClick={(e) => { e.preventDefault(); show() }}
      >
        <Info size={14} />
      </button>

      {open && createPortal(
        <div
          ref={panelRef}
          id={id}
          role="tooltip"
          onMouseEnter={show}
          onMouseLeave={hide}
          style={{
            position: 'fixed',
            top: pos?.top ?? -9999,
            left: pos?.left ?? -9999,
            width: panelWidth,
            visibility: pos ? 'visible' : 'hidden',
          }}
          className="z-[100] rounded-lg border border-line bg-surface p-3 text-left shadow-lg"
        >
          <p className="text-xs font-semibold text-ink">{label}</p>
          <p className="mt-1.5 text-xs leading-relaxed text-muted">{help.what}</p>

          <p className="mt-2 text-[11px] font-semibold uppercase tracking-wide text-muted">
            How it's calculated
          </p>
          <p className="text-xs leading-relaxed text-muted">{help.how}</p>

          {help.differs && (
            <>
              <p className="mt-2 text-[11px] font-semibold uppercase tracking-wide text-muted">
                Not to be confused with
              </p>
              <p className="text-xs leading-relaxed text-muted">{help.differs}</p>
            </>
          )}

          {help.standard && (
            <>
              <p className="mt-2 text-[11px] font-semibold uppercase tracking-wide text-muted">
                Standard
              </p>
              <p className="text-xs leading-relaxed text-muted">{help.standard}</p>
            </>
          )}

          {/* Keyed by position: a label is not unique (a continuation paragraph has none),
              and two notes with the same label were two children with the same key. */}
          {help.notes?.map((n, i) => (
            <div key={i}>
              {n.label && <p className="mt-2 text-[11px] font-semibold uppercase tracking-wide text-muted">{n.label}</p>}
              <p className={`text-xs leading-relaxed text-muted${n.label ? '' : ' mt-1'}`}>{n.text}</p>
            </div>
          ))}

          {help.basis && (
            <p className="mt-2 border-t border-line pt-2 text-xs leading-relaxed text-ink">
              {help.basis}
            </p>
          )}
        </div>,
        document.body,
      )}
    </span>
  )
}
