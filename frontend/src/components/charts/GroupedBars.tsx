import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts'
import { useTheme } from '@/theme/ThemeContext'
import { tooltipStyle, compactNumber, axisLabel } from './utils'
import type { MonthlySeries } from './MonthlyLines'

interface Props {
  data: Record<string, unknown>[]

  x: string

  series: MonthlySeries[]
  unit?: string
  height?: number

  format?: (value: number) => string

  caption?: string
}


export function GroupedBars({
  data, x, series, unit, height = 280, format, caption,
}: Props) {
  const { colors } = useTheme()
  const byLabel = new Map(data.map((d) => [String(d[x]), d]))

  const total = (label: string) => {
    const row = byLabel.get(label)
    if (!row) return 0
    return series.reduce((n, s) => n + (Number(row[s.key]) || 0), 0)
  }

  return (
    <div role="img"
      aria-label={`Grouped bar chart${caption ? ' ' + caption : ''} of `
        + `${series.map((s) => s.name).join(', ')}.`}>
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={data} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}
          barCategoryGap={data.length <= 4 ? '45%' : '26%'} barGap={0}>
          <CartesianGrid vertical={false} stroke={colors.line} />
          <XAxis dataKey={x} tick={{ fill: colors.muted, fontSize: 12 }}
            tickLine={false} axisLine={{ stroke: colors.line }}
            interval={Math.max(0, Math.ceil(data.length / 12) - 1)} />
          <YAxis tick={{ fill: colors.muted, fontSize: 12 }}
            axisLine={false} tickLine={false} tickFormatter={compactNumber}
            label={axisLabel(unit, 'y', colors.muted)} />
          <Tooltip
            {...tooltipStyle}
            cursor={{ fill: colors.line, fillOpacity: 0.25 }}
            labelFormatter={(label: unknown) => {
              const n = total(String(label))
              return `${label} — ${format ? format(n) : n.toLocaleString()} in all`
            }}
            formatter={(v: unknown, name: unknown) => [
              format ? format(Number(v)) : Number(v).toLocaleString(),
              String(name),
            ]} />
          <Legend verticalAlign="top" height={28}
            wrapperStyle={{ fontSize: 12, color: colors.muted }} />
          {series.map((s) => (
            <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.colour}
              radius={[3, 3, 0, 0]} isAnimationActive={false} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
