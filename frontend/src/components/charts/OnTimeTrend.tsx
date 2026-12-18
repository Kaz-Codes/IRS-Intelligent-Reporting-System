import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts'
import { useTheme } from '@/theme/ThemeContext'
import { tooltipStyle, axisLabel } from './utils'
import { count } from '@/lib/format'
import type { OnTimeTrendPoint } from '@/lib/api/logisticsDashboard'


export const THIN_MONTH_LINES = 10

interface Props {
  data: OnTimeTrendPoint[]
  height?: number
}


export function OnTimeTrend({ data, height = 300 }: Props) {
  const { colors } = useTheme()

  const byLabel = new Map(data.map((d) => [d.label, d]))

  const dot = (fill: string) => (props: { cx?: number; cy?: number; payload?: OnTimeTrendPoint }) => {
    const { cx, cy, payload } = props
    if (cx == null || cy == null || !payload) return <g />
    const thin = payload.measured < THIN_MONTH_LINES
    return (
      <circle
        cx={cx} cy={cy} r={3.5}
        fill={thin ? colors.surface : fill}
        stroke={fill}
        strokeWidth={thin ? 2 : 0}
      />
    )
  }

  return (
    <div role="img" aria-label="Line chart comparing the on-time and delayed packing rates by month.">
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
          <CartesianGrid vertical={false} stroke={colors.line} />
          <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false}
            axisLine={{ stroke: colors.line }}
            interval={Math.max(0, Math.ceil(data.length / 10) - 1)} />
          <YAxis domain={[0, 100]} tick={{ fill: colors.muted, fontSize: 12 }}
            axisLine={false} tickLine={false}
            label={axisLabel('% of lines', 'y', colors.muted)} />
          <Tooltip
            {...tooltipStyle}
            formatter={(v: unknown, name: unknown, p: unknown) => {
              const row = byLabel.get(
                (p as { payload?: OnTimeTrendPoint })?.payload?.label ?? '')
              const n = Number(v)
              const which = name === 'On time' ? row?.on_time : row?.delayed
              return [
                `${n.toFixed(1)}% — ${count(which ?? 0, 'line')} of ${row?.measured ?? 0}`,
                String(name),
              ]
            }} />
          <Legend verticalAlign="top" height={28}
            wrapperStyle={{ fontSize: 12, color: colors.muted }} />
          {/* On time takes the healthy token and delayed the risk one — the
              same colour vocabulary the KPI health bars use, so green/red
              mean here what they mean everywhere else on these screens. */}
          <Line type="monotone" dataKey="on_time_pct" name="On time"
            stroke={colors.healthy} strokeWidth={2} dot={dot(colors.healthy)}
            activeDot={{ r: 5 }} connectNulls={false} />
          <Line type="monotone" dataKey="delayed_pct" name="Delayed"
            stroke={colors.risk} strokeWidth={2} dot={dot(colors.risk)}
            activeDot={{ r: 5 }} connectNulls={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
