import {
  Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

import { useTheme } from '@/theme/ThemeContext'
import { BRAND_DEEP, BRAND_LIGHT } from '@/theme/tokens'
import { axisLabel, compactNumber, lerpColor, tooltipStyle } from '@/components/charts/utils'
import { money } from '@/lib/format'
import type { TopCategories, TopCategory } from '@/lib/api/inventoryCharts'


export function TopCategoriesChart({ data, height = 300 }: {
  data: TopCategories
  height?: number
}) {
  const { colors } = useTheme()
  const rows = data.categories
  const max = Math.max(...rows.map((r) => r.amount), 0)

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={rows} layout="vertical"
        margin={{ top: 5, right: 20, left: 4, bottom: 18 }}>
        <CartesianGrid horizontal={false} stroke={colors.line} />
        <XAxis type="number" tick={{ fill: colors.muted, fontSize: 11 }}
          axisLine={{ stroke: colors.line }} tickLine={false}
          tickFormatter={compactNumber}
          label={axisLabel('PKR', 'x', colors.muted)} />
        <YAxis type="category" dataKey="name" width={150}
          tick={{ fill: colors.ink, fontSize: 10 }}
          axisLine={false} tickLine={false} interval={0} />
        <Tooltip
          {...tooltipStyle}
          formatter={(_value: unknown, _name: unknown, entry: unknown) => {
            const row = (entry as { payload?: TopCategory })?.payload
            if (!row) return ['', '']
            return [categoryHover(row), '']
          }}
        />
        <Bar dataKey="amount" radius={[0, 3, 3, 0]} maxBarSize={18}
          isAnimationActive={false}>
          {rows.map((row, i) => (
            <Cell
              key={row.name}
              fill={row.is_others
                ? colors.muted
                : lerpColor(BRAND_LIGHT, BRAND_DEEP, max === 0 ? 1 : 0.35 + (i / Math.max(rows.length - 1, 1)) * 0.5)}
            />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}


export function categoryHover(row: TopCategory) {
  const qty = row.mixed_units
    ? `${row.quantity.toLocaleString()} (mixed units)`
    : row.quantity.toLocaleString()

  const days = row.stock_days != null
    ? `${row.stock_days} days`
    : row.issued_in_period > 0 ? '—' : 'No issues in period'

  const parts = [
    row.name,
    `Qty ${qty}`,
    money(row.amount),
    `Stock days ${days}`,
  ]
  if (row.available !== row.amount) {
    parts.push(`on ${money(row.available)} available`)
  }
  if (row.is_others) parts.push(`${row.member_count} categories`)
  return parts.join(' · ')
}
