import {
  CartesianGrid, Line, LineChart, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { monthLabel } from '../shared'
import { tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { count, money, pct } from '@/lib/kpiFormat'
import { branchColours } from './branchColour'
import type { BranchMonthly } from '@/lib/api/kpisPurchases'

const PANEL_H = 128

export function BranchTrend({ data, branchOrder, target }: {
  data: BranchMonthly

  branchOrder: string[]
  target?: { value: number; label: string }
}) {
  const { colors } = useTheme()
  const colourOf = branchColours(branchOrder)

  return (
    <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 xl:grid-cols-4">
      {data.series.map((s) => {
        const colour = s.overall ? colors.ink : colourOf(s.name)
        return (
          /* A LIGHT RULE ROUND EACH PANEL, so eight charts in one card read
             as eight rather than as one busy picture. The card was tinted
             for a while so the panels could sit on a grey field; that is
             gone again by instruction and the rule carries the separation
             on its own, as it did before. `bg-surface` stays: `Card` is
             translucent glass, so a solid panel still reads a shade cleaner
             than the card behind it.
             `border-line` at 60% is the weight the band strips and the cards
             themselves already use — it has to separate without competing
             with the plotted line, which is the only thing in the panel that
             should draw the eye.

             A BOX RATHER THAN DIVIDERS BETWEEN CELLS, deliberately. The
             tidier trick — a tinted grid container with `gap-px` showing
             through as hairlines — breaks the moment the panel count does
             not fill its last row: the container's tint then shows as a
             solid block where the missing cells would be. The grid runs 1,
             2 or 4 columns and the branch count changes with the window, so
             that would be a layout that works today and not next month. */
          <div key={s.key}
            className="min-w-0 rounded-lg border border-line/60 bg-surface px-2.5 pb-1.5 pt-2">
            <div className="mb-1 flex items-baseline justify-between gap-2">
              <span className="truncate text-xs font-semibold"
                style={{ color: colour }}>
                {s.name}
              </span>
              <span className="shrink-0 text-[10px] text-muted">
                {count(s.orders)}
              </span>
            </div>

            <ResponsiveContainer width="100%" height={PANEL_H}>
              <LineChart data={data.rows} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.line} vertical={false} />
                {/* THE X AXIS IS DELIBERATELY SPARSE. At this width a tick
                    per month is unreadable; two or three anchor the reader
                    in time and the tooltip names the exact month. */}
                <XAxis dataKey="month" tick={{ fill: colors.muted, fontSize: 9 }}
                  tickLine={false} tickFormatter={monthLabel} minTickGap={48} />
                {/* EVERY PANEL SHARES 0-100. That is what keeps the grid a
                    comparison rather than eight unrelated pictures — a panel
                    scaled to its own range would make a branch moving two
                    points look like one moving fifty. */}
                {/* THE TICKS CARRY THEIR UNIT. A bare 0 / 50 / 100 beside a
                    line could be days, orders or rupees — every other axis
                    on this tab says what it is, and a panel small enough to
                    tempt you to drop the sign is exactly the one with no
                    other context to infer it from. `width` grows with it, or
                    "100%" clips against the plot. */}
                <YAxis tick={{ fill: colors.muted, fontSize: 9 }} axisLine={false}
                  tickLine={false} domain={[0, 100]} ticks={[0, 50, 100]} width={32}
                  tickFormatter={(v: number) => `${v}%`} />
                <Tooltip {...tooltipStyle}
                  labelFormatter={(m) => `${s.name} — ${monthLabel(String(m))}`}
                  formatter={(v, _n, item) => {
                    const row = (item as { payload?: Record<string, number | boolean> })?.payload
                    const n = row?.[`${s.key}_count`] as number | undefined
                    const worth = row?.[`${s.key}_value`] as number | undefined
                    const isThin = row?.[`${s.key}_thin`] === true
                    return [
                      `${pct(Number(v))} · ${count(n)} purchase orders · ${money(worth)}`
                      + (isThin ? ' (thin)' : ''),
                      'On time',
                    ]
                  }} />
                {target && (
                  <ReferenceLine y={target.value} stroke={colors.muted}
                    strokeDasharray="3 3" />
                )}
                <Line type="monotone" dataKey={s.key} stroke={colour}
                  strokeWidth={s.overall ? 2.5 : 1.75}
                  connectNulls={false}
                  dot={false} activeDot={{ r: 3 }} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>

            {/* A SPARSE PANEL SAYS SO ON ITSELF. It is drawn because a noisy
                panel can harm nothing here — but a reader must not take its
                zig-zag for a trend. */}
            {s.sparse && (
              <p className="mt-0.5 text-[10px] leading-tight text-muted">
                Only {count(s.months)} months carry {data.thin_orders}+ orders —
                read as noise, not a trend.
              </p>
            )}
          </div>
        )
      })}
    </div>
  )
}
