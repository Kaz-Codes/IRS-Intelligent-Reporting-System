import { useEffect, useState } from 'react'
import { Check, TriangleAlert, Circle, type LucideIcon } from 'lucide-react'
import { MetricInfo, type MetricHelp } from './MetricInfo'
import { ReferenceList, type ReferenceSet, type ReferencePager } from './ReferenceList'
import { Card, CardContent } from './ui/card'
import { toneClasses, type CardTone } from './cardTone'
import { useTheme } from '@/theme/ThemeContext'
import { BRAND } from '@/theme/tokens'


export interface KpiHealth {
  status: 'good' | 'normal' | 'bad'
  fill: number
  detail: string
}


const HEALTH_COLOURS: Record<KpiHealth['status'], { ink: string; wash: string }> = {
  good: { ink: 'var(--color-healthy)', wash: 'var(--color-healthy-bg)' },
  normal: { ink: 'var(--color-watch)', wash: 'var(--color-watch-bg)' },
  bad: { ink: 'var(--color-risk)', wash: 'var(--color-risk-bg)' },
}

const PREFERS_REDUCED_MOTION = () =>
  typeof window !== 'undefined'
  && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true


function useGrowOnMount(): boolean {
  const [grown, setGrown] = useState(PREFERS_REDUCED_MOTION)
  useEffect(() => {
    if (grown) return
    const id = requestAnimationFrame(() => setGrown(true))
    return () => cancelAnimationFrame(id)
  }, [grown])
  return grown
}

export interface KpiData {
  label: string
  value: string
  delta?: string
  direction?: 'up' | 'down' | null
  goodWhen?: 'up' | 'down'
  sub?: string

  spark?: number[]

  icon?: LucideIcon

  help?: MetricHelp

  refs?: ReferenceSet

  lazyRefs?: boolean

  fetchRefs?: ReferencePager

  tone?: CardTone

  health?: KpiHealth | null

  subClassName?: string

  hideLabel?: boolean

  valueAside?: React.ReactNode

  target?: { label: string; value: string } | null
}

function Sparkline({ values, color, gradientId }: { values: number[]; color: string; gradientId: string }) {
  const clean = values.filter((v) => v !== null && v !== undefined)
  if (clean.length < 2) return null
  const width = 160
  const height = 32
  const lo = Math.min(...clean)
  const hi = Math.max(...clean)
  const span = hi - lo || 1
  const points = clean.map((v, i) => {
    const x = (i / (clean.length - 1)) * width
    const y = height - 2 - ((v - lo) / span) * (height - 4)
    return [x, y] as const
  })
  const line = points.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ')
  const area = `0,${height} ${line} ${width},${height}`

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="mt-2.5 w-full" preserveAspectRatio="none">
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity={0.35} />
          <stop offset="100%" stopColor={color} stopOpacity={0} />
        </linearGradient>
      </defs>
      <polygon points={area} fill={`url(#${gradientId})`} />
      <polyline points={line} fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function KpiCard({ label, value, delta, direction, goodWhen = 'down', sub, spark, icon, help, refs, fetchRefs, lazyRefs, tone, subClassName,
  hideLabel = false, valueAside, health, target }: KpiData) {
  const { colors } = useTheme()
  const grown = useGrowOnMount()
  const hasDirection = direction === 'up' || direction === 'down'
  const isGood = hasDirection && direction === goodWhen
  const band = health ? HEALTH_COLOURS[health.status] : null
  const ink = band ? band.ink
    : hasDirection ? (isGood ? colors.healthy : colors.risk) : BRAND
  const Icon = icon ?? (hasDirection ? (isGood ? Check : TriangleAlert) : Circle)
  const gradientId = `spark-${label.replace(/\s+/g, '-').toLowerCase()}`

  return (
    <Card
      className={`relative overflow-hidden border-l-4 ${toneClasses(tone)}`}
      style={{ borderLeftColor: ink }}
      aria-label={health ? `${label}. ${health.detail}` : label}
      title={health?.detail}
    >
      {/* THE HEALTH BAR. Behind the content and clipped by the card's own
          `overflow-hidden`; `CardContent` is already `relative`, so it paints
          over this without needing a z-index. Rendered only when a health
          reading exists, which is what keeps every other screen untouched. */}
      {band && (
        <div
          aria-hidden
          className="pointer-events-none absolute inset-y-0 left-0 transition-[width] duration-700 ease-out motion-reduce:transition-none"
          style={{
            width: grown ? `${Math.round(health!.fill * 100)}%` : 0,
            backgroundColor: band.wash,
          }}
        />
      )}
      <CardContent className="relative p-5">
        <div className="flex items-center justify-between">
          <div
            className="flex h-8 w-8 items-center justify-center rounded-lg"
            style={{ backgroundColor: `${ink}1A`, color: ink }}
          >
            <Icon size={16} fill={Icon === Circle ? ink : 'none'} />
          </div>
          <span className="flex items-center gap-1.5">
            {hasDirection && delta && (
              <span
                className="rounded-full px-2 py-0.5 text-xs font-semibold"
                style={{ backgroundColor: colors.canvasAlt, color: ink }}
              >
                {direction === 'up' ? '▲' : '▼'} {delta}
              </span>
            )}
            {refs && <ReferenceList label={label} refs={refs} fetchPage={fetchRefs} lazy={lazyRefs} />}
            {help && <MetricInfo help={help} label={label} />}
          </span>
        </div>
        {valueAside || target ? (
          <div className="mt-3 flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <p className="font-display text-3xl font-extrabold text-navy">{value}</p>
            {target && (
              <span className="flex items-baseline gap-2">
                <span className="text-xl font-semibold text-muted" aria-hidden>/</span>
                {/* A GOLD WASH, IN THE BRAND FAMILY RATHER THAN THE STATUS
                    ONE. A bar a figure is measured against is not itself
                    good, watchful or at risk; tinting it green or red would
                    put a second verdict beside the real one, on a card whose
                    background already carries the verdict. Its own surface
                    is also what keeps the chip legible over the health wash.
                    Both stops are tokens defined in :root AND under dark, so
                    this reads in either theme.
                    IT IS CLOSE TO `--watch-bg`, and that is the one risk —
                    amber means "close, not there" on these cards. The chip
                    is told apart by its dotted border and its label, not by
                    hue, which is why both stay.
                    SIZED TO BE READ, not to be noticed: at `text-xs` against
                    a `text-3xl` headline the bar was legible only on
                    purpose, and it is the half of the pair a reader does not
                    already know. */}
                <span
                  className="rounded-md border border-dotted border-[var(--color-brand)]/45 px-2.5 py-1"
                  style={{
                    backgroundImage:
                      'linear-gradient(135deg, var(--color-gold-bg), var(--color-gold-bg-deep))',
                  }}
                >
                  <span className="text-sm font-medium text-[var(--color-brand)]">{target.label} </span>
                  <span className="text-base font-bold tabular-nums text-ink">{target.value}</span>
                </span>
              </span>
            )}
            {valueAside}
          </div>
        ) : (
          <p className="font-display mt-3 text-3xl font-extrabold text-navy">{value}</p>
        )}
        {!hideLabel && <p className="text-sm font-medium text-muted">{label}</p>}
        {!hasDirection && delta && <p className="mt-1 text-xs text-muted">{delta}</p>}
        {sub && <p className={`mt-1 text-muted ${subClassName ?? 'text-xs'}`}>{sub}</p>}
        {spark && <Sparkline values={spark} color={ink} gradientId={gradientId} />}
      </CardContent>
    </Card>
  )
}
