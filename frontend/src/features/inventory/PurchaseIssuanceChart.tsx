import {
  CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

import { useTheme } from '@/theme/ThemeContext'
import { BRAND, VIOLET } from '@/theme/tokens'
import { axisLabel, compactNumber, tooltipStyle } from '@/components/charts/utils'
import { compactMoney, money } from '@/lib/format'
import type { PurchaseIssuanceTrend } from '@/lib/api/inventoryCharts'


export function PurchaseIssuanceChart({ data, height = 260 }: {
  data: PurchaseIssuanceTrend
  height?: number
}) {
  const { colors } = useTheme()

  const rows = data.buckets.map((b) => ({
    label: b.start === b.end ? b.start : `${b.start} – ${b.end}`,
    start: b.start,
    end: b.end,
    Purchases: b.purchases,
    Issued: b.issued,
  }))

  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={rows} margin={{ top: 8, right: 16, left: 8, bottom: 18 }}>
        <CartesianGrid vertical={false} stroke={colors.line} />
        <XAxis
          dataKey="start"
          tick={{ fill: colors.muted, fontSize: 10 }}
          axisLine={{ stroke: colors.line }}
          tickLine={false}
          minTickGap={24}
        />
        <YAxis
          tick={{ fill: colors.muted, fontSize: 10 }}
          axisLine={false}
          tickLine={false}
          tickFormatter={compactNumber}
          label={axisLabel('PKR', 'y', colors.muted)}
        />
        <Tooltip
          {...tooltipStyle}
          labelFormatter={(_label: unknown, payload: readonly unknown[]) => {
            const row = (payload?.[0] as { payload?: typeof rows[number] })?.payload
            return row ? row.label : ''
          }}
          formatter={(value: unknown, name: unknown) => [
            value == null ? 'no data' : money(Number(value)), String(name),
          ]}
        />
        <Legend wrapperStyle={{ fontSize: 11, color: colors.muted }} />
        {/* Two fixed series colours from the palette's own constants, not
            theme-dependent ones: these two lines must stay distinguishable
            from each other in both modes, and the brand/slate pair is the
            same contrast the other two-series charts use. */}
        <Line type="monotone" dataKey="Purchases" stroke={BRAND}
          strokeWidth={2} dot={false} isAnimationActive={false} connectNulls={false} />
        <Line type="monotone" dataKey="Issued" stroke={VIOLET}
          strokeWidth={2} dot={false} isAnimationActive={false} connectNulls={false} />
      </LineChart>
    </ResponsiveContainer>
  )
}


export function trendSubtitle(data: PurchaseIssuanceTrend) {
  return `Purchased ${compactMoney(data.totals.purchases)} · Issued ${compactMoney(data.totals.issued)}`
}
