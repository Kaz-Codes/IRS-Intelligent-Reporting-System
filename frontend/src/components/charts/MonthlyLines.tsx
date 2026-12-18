import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts'
import { useTheme } from '@/theme/ThemeContext'
import { tooltipStyle, compactNumber, axisLabel } from './utils'

export interface MonthlySeries {

  key: string
  name: string
  colour: string
}

interface Props {
  data: Record<string, unknown>[]

  x: string
  series: MonthlySeries[]

  unit?: string
  height?: number

  format?: (value: number) => string

  note?: (row: Record<string, unknown>, series: MonthlySeries) => string | null
}


export function MonthlyLines({
  data, x, series, unit, height = 280, format, note,
}: Props) {
  const { colors } = useTheme()
  const byLabel = new Map(data.map((d) => [String(d[x]), d]))
  const single = series.length === 1

  return (
    <div role="img"
      aria-label={`Line chart by month of ${series.map((s) => s.name).join(', ')}.`}>
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
          <CartesianGrid vertical={false} stroke={colors.line} />
          <XAxis dataKey={x} tick={{ fill: colors.muted, fontSize: 12 }}
            tickLine={false} axisLine={{ stroke: colors.line }}
            interval={Math.max(0, Math.ceil(data.length / 12) - 1)} />
          <YAxis tick={{ fill: colors.muted, fontSize: 12 }}
            axisLine={false} tickLine={false} tickFormatter={compactNumber}
            label={axisLabel(unit, 'y', colors.muted)} />
          <Tooltip
            {...tooltipStyle}
            formatter={(v: unknown, name: unknown, p: unknown) => {
              const row = byLabel.get(
                String((p as { payload?: Record<string, unknown> })?.payload?.[x] ?? ''))
              const s = series.find((one) => one.name === name)
              const shown = format ? format(Number(v)) : Number(v).toLocaleString()
              const extra = row && s && note ? note(row, s) : null
              return [extra ? `${shown} ${extra}` : shown, String(name)]
            }} />
          {/* One series needs no key telling you which line is which. */}
          {!single && (
            <Legend verticalAlign="top" height={28}
              wrapperStyle={{ fontSize: 12, color: colors.muted }} />
          )}
          {series.map((s) => (
            <Line key={s.key} type="monotone" dataKey={s.key} name={s.name}
              stroke={s.colour} strokeWidth={2} dot={{ r: 3 }} activeDot={{ r: 5 }}
              connectNulls={false} isAnimationActive={false} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
