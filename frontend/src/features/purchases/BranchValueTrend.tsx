import {
  CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { compactMoney, money, count, monthLabel } from '@/lib/format'
import { branchColours } from '@/features/kpis/purchases/branchColour'
import type { BranchMonthlyValue } from '@/lib/api/purchasesDashboard'

const PANEL_H = 128

export function BranchValueTrend({ data, branchOrder }: {
  data: BranchMonthlyValue

  branchOrder: string[]
}) {
  const { colors } = useTheme()
  const colourOf = branchColours(branchOrder)

  if (!data.series.length || !data.rows.length) return null

  return (
    <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 xl:grid-cols-4">
      {data.series.map((s) => {
        const colour = s.overall ? colors.ink : colourOf(s.branch)
        return (
          /* A LIGHT RULE ROUND EACH PANEL, so eight charts in one card read
             as eight rather than as one busy picture — a box rather than
             hairlines between cells, because a tinted container with
             `gap-px` shows as a solid block wherever the last row is short,
             and the column count here runs 1, 2 or 4. */
          <div key={s.key}
            className="min-w-0 rounded-lg border border-line/60 bg-surface px-2.5 pb-1.5 pt-2">
            <div className="mb-1 flex items-baseline justify-between gap-2">
              {/* THE TITLE CARRIES THE COLOUR, so a panel is identifiable
                  without a legend — and there is none, because one key for
                  eight panels each showing a single series would only repeat
                  what every heading already says. */}
              <span className="truncate text-xs font-semibold" style={{ color: colour }}>
                {s.branch}
              </span>
              {/* THE PANEL'S OWN CEILING. The panels do NOT share an axis,
                  so this is what stops two of them being read as comparable
                  heights. It is the server's figure, not one recharts chose
                  for itself. */}
              <span className="shrink-0 text-[10px] tabular-nums text-muted"
                title={`This panel's tallest month: ${money(s.peak)}`}>
                peak {compactMoney(s.peak)}
              </span>
            </div>

            <ResponsiveContainer width="100%" height={PANEL_H}>
              <LineChart data={data.rows} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={colors.line} vertical={false} />
                {/* SPARSE BY DESIGN. At this width a tick per month is
                    unreadable; two or three anchor the reader in time and
                    the tooltip names the exact month. */}
                <XAxis dataKey="month" tick={{ fill: colors.muted, fontSize: 9 }}
                  tickLine={false} tickFormatter={monthLabel} minTickGap={44} />
                {/* THE TICKS CARRY THEIR UNIT, compacted. A bare 2,000,000,000
                    will not fit, and a bare 2 could be days, orders or
                    rupees — a panel small enough to tempt you to drop the
                    unit is exactly the one with no other context to infer
                    it from. */}
                <YAxis tick={{ fill: colors.muted, fontSize: 9 }} axisLine={false}
                  tickLine={false} width={44} tickCount={3}
                  tickFormatter={(v: number) => compactMoney(v)} />
                <Tooltip {...tooltipStyle}
                  labelFormatter={(m) => `${s.branch} — ${monthLabel(String(m))}`}
                  formatter={(v, _n, item) => {
                    const row = (item as { payload?: Record<string, number> })?.payload
                    return [
                      `${money(Number(v))} · `
                      + `${count(row?.[`${s.key}_orders`] ?? 0)} purchase orders`,
                      'Purchased',
                    ]
                  }} />
                <Line type="monotone" dataKey={s.key} stroke={colour}
                  strokeWidth={s.overall ? 2.5 : 1.75}
                  connectNulls={false}
                  dot={false} activeDot={{ r: 3 }} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>

            <p className="mt-0.5 text-[10px] leading-tight text-muted">
              {count(s.months)} of {data.months.length} months · {count(s.orders)} purchase orders
            </p>
          </div>
        )
      })}
    </div>
  )
}
