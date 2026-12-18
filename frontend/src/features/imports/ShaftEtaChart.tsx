import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Cell, ResponsiveContainer } from 'recharts'
import { useTheme } from '@/theme/ThemeContext'
import { BRAND } from '@/theme/tokens'
import { tooltipStyle, compactNumber, axisLabel } from '@/components/charts/utils'
import { compactMoney } from '@/lib/format'
import type { ShaftEtaDay } from '@/lib/api/importsDashboard'

function day(value: string): string {
  return new Date(value).toLocaleDateString('en-GB', { day: '2-digit', month: 'short' })
}


export function ShaftEtaChart({ rows, overdueLines, undatedLines, undatedQuantity, height = 300 }: {
  rows: ShaftEtaDay[]
  overdueLines: number
  undatedLines: number
  undatedQuantity: number
  height?: number
}) {
  const { colors } = useTheme()

  if (rows.length === 0) {
    return (
      <p className="py-12 text-center text-sm text-muted">
        No open shaft line carries an ETA at works, so there is nothing to schedule.
      </p>
    )
  }

  return (
    <>
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={rows} margin={{ top: 8, right: 12, left: 8, bottom: 18 }}>
          <CartesianGrid vertical={false} stroke={colors.line} />
          <XAxis
            dataKey="date"
            tickFormatter={day}
            tick={{ fill: colors.muted, fontSize: 11 }}
            axisLine={{ stroke: colors.line }}
            tickLine={false}
            interval={0}
            angle={-35}
            textAnchor="end"
            height={54}
          />
          <YAxis
            tick={{ fill: colors.muted, fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            allowDecimals={false}
            tickFormatter={compactNumber}
            label={axisLabel('Shafts', 'y', colors.muted)}
          />
          <Tooltip
            {...tooltipStyle}
            itemStyle={{ ...tooltipStyle.itemStyle, whiteSpace: 'pre-line' }}
            labelFormatter={(d: unknown) => day(String(d))}
            formatter={(raw: unknown, _n: unknown, entry: unknown) => {
              const row = (entry as { payload?: ShaftEtaDay })?.payload
              if (!row) return [String(raw), '']
              const parts = [
                `${Number(raw).toLocaleString()} shaft${Number(raw) === 1 ? '' : 's'}`,
                compactMoney(row.value),
              ]
              if (row.overdue) {
                parts.push(`overdue by ${row.days_overdue} day${row.days_overdue === 1 ? '' : 's'}`)
              }
              const bySupplier = (row.suppliers ?? []).map(
                (sup) => `${sup.name} — ${Number(sup.quantity).toLocaleString()} shaft${
                  Number(sup.quantity) === 1 ? '' : 's'}`)
              return [[parts.join(' · '), ...bySupplier].join('\n'), '']
            }}
          />
          <Bar dataKey="quantity" radius={[4, 4, 0, 0]} maxBarSize={44} isAnimationActive={false}>
            {rows.map((r, i) => (
              <Cell key={i} fill={r.overdue ? colors.risk : BRAND} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>

      <p className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: BRAND }} />
          due
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm" style={{ backgroundColor: colors.risk }} />
          overdue — the ETA has already passed
          {overdueLines > 0 && ` (${overdueLines} line${overdueLines === 1 ? '' : 's'})`}
        </span>
        {/* Counted, never dropped: a line with no ETA appears on no bar, and is
            exactly the one nobody can plan around. */}
        {undatedLines > 0 && (
          <span>
            {undatedLines} open line{undatedLines === 1 ? '' : 's'} ({undatedQuantity.toLocaleString()}{' '}
            shaft{undatedQuantity === 1 ? '' : 's'}) carry no ETA and are on no bar
          </span>
        )}
      </p>
    </>
  )
}
