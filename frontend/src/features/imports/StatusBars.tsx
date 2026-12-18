import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'
import { useTheme } from '@/theme/ThemeContext'
import { BRAND_LIGHT, BRAND_DEEP } from '@/theme/tokens'
import { lerpColor, tooltipStyle, compactNumber, axisLabel } from '@/components/charts/utils'
import { compactMoney, count } from '@/lib/format'

export interface StatusRow {
  status: string
  count: number
  value: number
}

interface Props {
  rows: StatusRow[]
  height?: number

  domainMax?: number

  countNoun?: string
}


export function StatusBars({ rows, height = 300, domainMax, countNoun = 'consignment' }: Props) {
  const { colors } = useTheme()
  const counts = rows.map((r) => r.count)
  const max = Math.max(...counts, 0)
  const min = 0

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={rows} layout="vertical" margin={{ top: 5, right: 20, left: 4, bottom: 18 }}>
        <CartesianGrid horizontal={false} stroke={colors.line} />
        <XAxis
          type="number"
          domain={[0, domainMax ?? 'auto']}
          allowDecimals={false}
          tick={{ fill: colors.muted, fontSize: 11 }}
          axisLine={{ stroke: colors.line }}
          tickLine={false}
          tickFormatter={compactNumber}
          label={axisLabel(`${countNoun.charAt(0).toUpperCase()}${countNoun.slice(1)}s`, 'x', colors.muted)}
        />
        <YAxis
          type="category"
          dataKey="status"
          width={132}
          tick={{ fill: colors.ink, fontSize: 10 }}
          axisLine={false}
          tickLine={false}
          interval={0}
        />
        <Tooltip
          {...tooltipStyle}
          formatter={(raw: unknown, _name: unknown, entry: unknown) => {
            const n = Number(raw)
            const row = (entry as { payload?: StatusRow })?.payload
            const amount = Number(row?.value)
            return Number.isFinite(amount)
              ? [`${count(n, countNoun)} · ${compactMoney(amount)}`, '']
              : [count(n, countNoun), '']
          }}
        />
        <Bar dataKey="count" radius={[0, 3, 3, 0]} maxBarSize={14} isAnimationActive={false}
          fill={lerpColor(BRAND_LIGHT, BRAND_DEEP, max === min ? 1 : 0.65)} />
      </BarChart>
    </ResponsiveContainer>
  )
}
