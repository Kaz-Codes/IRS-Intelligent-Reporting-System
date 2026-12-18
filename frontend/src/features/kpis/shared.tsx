import { useEffect, useRef, useState, type ReactNode } from 'react'
import {
  ChevronDown, CircleCheck, CircleX, Minus, TriangleAlert, type LucideIcon,
} from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import { MetricInfo, type MetricHelp } from '@/components/MetricInfo'
import { count, pct } from '@/lib/kpiFormat'
import type { Bands as BandsT, BandRow as BandRowT, Basis } from '@/lib/api/kpisLogistics'

export const basisLine = (b: Basis) =>
  `${count(b.measurable)} of ${count(b.population)} ${b.noun} measurable` +
  (b.coverage_pct === null ? '' : ` (${pct(b.coverage_pct)})`)


export function NotMeasured({ label, note, icon: Icon, help }: {
  label: string
  note: string
  icon: LucideIcon
  help: MetricHelp
}) {
  return (
    <Card className="border-l-4 border-l-line" aria-label={label}>
      <CardContent className="p-5">
        <div className="flex items-center justify-between">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-canvas-alt text-muted">
            <Icon size={16} aria-hidden />
          </span>
          <MetricInfo help={help} label={label} />
        </div>
        <p className="mt-3 text-sm font-medium text-muted">{label}</p>
        <p className="mt-1 text-2xl font-semibold tabular-nums text-muted">—</p>
        <p className="mt-2 text-xs text-muted">{note}</p>
      </CardContent>
    </Card>
  )
}

export function Empty({ text = 'Nothing measurable in this window.' }: { text?: string }) {
  return <p className="py-10 text-center text-sm text-muted">{text}</p>
}

export function ChartCard({ title, help, footnote, wide, children }: {
  title: string
  help: MetricHelp
  footnote?: ReactNode

  wide?: boolean
  children: ReactNode
}) {
  return (
    <Card className={wide ? 'xl:col-span-2' : undefined}>
      <CardContent className="p-5">
        <div className="mb-4 flex items-start justify-between gap-2">
          <p className="text-sm font-semibold text-ink">{title}</p>
          <MetricInfo help={help} label={title} />
        </div>
        {children}
        {footnote && <p className="mt-3 text-xs text-muted">{footnote}</p>}
      </CardContent>
    </Card>
  )
}

export { monthLabel } from '@/lib/format'


/* ------------------------------------------------------------------ bands */

export const BAND_INK: Record<string, string> = {
  good: 'var(--color-healthy)',
  normal: 'var(--color-watch)',
  bad: 'var(--color-risk)',
}

export const BAND_ICON = { good: CircleCheck, normal: TriangleAlert, bad: CircleX } as const

function BandRow({ row }: { row: BandRowT }) {
  const Icon = row.status ? BAND_ICON[row.status as keyof typeof BAND_ICON] : Minus
  const ink = row.status ? BAND_INK[row.status] : 'var(--color-muted)'
  return (
    <li className="flex items-center justify-between gap-3 py-[3px]">
      <span className="flex min-w-0 items-center gap-1.5">
        <Icon size={13} style={{ color: ink }} aria-hidden className="shrink-0" />
        <span className="truncate text-xs text-ink">{row.label}</span>
      </span>
      <span className="flex shrink-0 items-baseline gap-2">
        {row.value && <span className="text-xs tabular-nums text-muted">{row.value}</span>}
        <span className="text-xs font-semibold tabular-nums text-ink">{count(row.count)}</span>
        {row.pct === null ? null : (
          <span className="w-11 text-right text-xs tabular-nums text-muted">{pct(row.pct)}</span>
        )}
      </span>
    </li>
  )
}


const VISIBLE_ROWS = 3


export function TileWithBands({ bands, className, children }: {
  bands: BandsT | null | undefined

  className?: string
  children: ReactNode
}) {
  const [open, setOpen] = useState(false)
  const tileRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    const onOutside = (e: PointerEvent) => {
      if (!tileRef.current?.contains(e.target as Node)) setOpen(false)
    }
    window.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onOutside)
    return () => {
      window.removeEventListener('keydown', onKey)
      document.removeEventListener('pointerdown', onOutside)
    }
  }, [open])

  if (!bands) {
    return className ? <div className={className}>{children}</div> : <>{children}</>
  }

  const shown = bands.rows.slice(0, VISIBLE_ROWS)
  const hidden = bands.rows.slice(VISIBLE_ROWS)
  const hiddenBad = hidden.filter((r) => r.status === 'bad').length

  return (
    <div
      ref={tileRef}
      className={`group relative flex h-full flex-col transition-transform
        duration-200 ease-out hover:-translate-y-0.5
        [&>:first-child]:flex-1
        [&>:first-child]:rounded-b-none [&>:first-child]:border-b-0
        [&>:first-child]:hover:translate-y-0 ${open ? 'z-30' : ''}
        ${className ?? ''}`}>
      {children}
      {/* `mt-auto` is belt and braces: if a tile ever renders something
          between the card and the strip, the strip still sits on the floor
          of the tile rather than floating in the middle of it. */}
      <div className={`relative mt-auto border border-t-0 border-line/90
        bg-canvas-alt/70 px-4 py-2.5 backdrop-blur-[2px] dark:border-line/60
        ${open ? 'rounded-b-none' : 'rounded-b-2xl'}`}>
        <ul aria-label={`Breakdown of ${count(bands.measured)} ${bands.noun}`}>
          {shown.map((r) => <BandRow key={r.label} row={r} />)}
        </ul>

        <div className="mt-1.5 flex items-baseline justify-between gap-2
          border-t border-line/60 pt-1.5">
          <p className="min-w-0 truncate text-[11px] text-muted">
            {bands.note ?? `${count(bands.measured)} ${bands.noun} in total`}
          </p>
          {hidden.length > 0 && (
            <button
              type="button"
              onClick={() => setOpen((v) => !v)}
              aria-expanded={open}
              className="flex shrink-0 items-center gap-0.5 rounded px-0.5
                text-[11px] font-semibold text-ink hover:underline
                focus-visible:outline-none focus-visible:ring-2
                focus-visible:ring-brand/50">
              {open ? 'Show less' : `+${hidden.length} more`}
              {hiddenBad > 0 && !open && (
                <span className="text-[var(--color-risk)]">
                  &nbsp;({count(hiddenBad)} over)
                </span>
              )}
              <ChevronDown size={12} aria-hidden
                className={`transition-transform ${open ? 'rotate-180' : ''}`} />
            </button>
          )}
        </div>

        {/* THE OVERFLOW PANEL IS ABSOLUTE ON PURPOSE. Expanding it must not
            change the tile's height: these sit in a stretched grid, so a
            tile that grew would drag every tile in its row with it and the
            layout would jump under the cursor. It hangs off the bottom
            edge instead and overlays whatever is beneath.

            IT IS OPAQUE WHERE THE STRIP IS TRANSLUCENT -- `bg-surface`
            rather than `bg-canvas-alt/70` -- because a translucent panel
            over a card shows that card's text through its own rows. */}
        {open && hidden.length > 0 && (
          <div className="absolute inset-x-[-1px] top-full z-30 rounded-b-2xl
            border border-t-0 border-line/90 bg-surface px-4 pb-2.5 pt-1
            shadow-lg dark:border-line/60">
            <ul aria-label={`The remaining ${count(hidden.length)} of ${count(bands.rows.length)} rows`}>
              {hidden.map((r) => <BandRow key={r.label} row={r} />)}
            </ul>
          </div>
        )}
      </div>
    </div>
  )
}
