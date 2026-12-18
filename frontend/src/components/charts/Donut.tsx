import { PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { useTheme } from '@/theme/ThemeContext'
import { statusColors, CHART_SEQUENCE } from '@/theme/tokens'
import { tooltipStyle } from './utils'

interface Props {
  labels: string[]
  values: number[]
  height?: number

  compact?: boolean

  hideSliceLabels?: boolean
}


function CompactSliceLabel(props: any) {
  const { cx, cy, midAngle, innerRadius, outerRadius, value, pct } = props
  const p = pct(Number(value))
  if (Number(p) < 6) return null
  const RADIAN = Math.PI / 180
  const radius = innerRadius + (outerRadius - innerRadius) * 0.5
  const x = cx + radius * Math.cos(-midAngle * RADIAN)
  const y = cy + radius * Math.sin(-midAngle * RADIAN)
  return (
    <text x={x} y={y} textAnchor="middle" dominantBaseline="central" fill="#fff" fontSize={11} fontWeight={700}>
      {p}%
    </text>
  )
}

export function Donut({ labels, values, height = 300, compact = false, hideSliceLabels = false }: Props) {
  const { colors } = useTheme()
  const data = labels.map((label, i) => ({ label, value: values[i] }))
  const total = values.reduce((a, b) => a + b, 0)

  const pct = (value: number) => {
    if (!total) return '0'
    const raw = (value / total) * 100
    const rounded = Math.round(raw)
    if ((rounded === 0 && raw > 0) || (rounded === 100 && raw < 100)) return raw.toFixed(1)
    return String(rounded)
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <PieChart margin={compact ? { top: 4, right: 4, bottom: 4, left: 4 } : { top: 20, right: 40, bottom: 20, left: 40 }}>
        <Pie
          data={data}
          dataKey="value"
          nameKey="label"
          innerRadius={compact ? '55%' : '50%'}
          outerRadius={compact ? '90%' : '72%'}
          paddingAngle={2}
          label={
            compact
              ? (props) => <CompactSliceLabel {...props} pct={pct} />
              : hideSliceLabels
                ? false
                : ({ name, value }) => `${name} ${pct(Number(value))}%`
          }
          labelLine={!compact && !hideSliceLabels}
          isAnimationActive={false}
        >
          {data.map((d, i) => {
            const [fg] = statusColors(d.label, colors)
            const fill = fg === colors.info ? CHART_SEQUENCE[i % CHART_SEQUENCE.length] : fg
            return <Cell key={i} fill={fill} stroke={colors.surface} strokeWidth={2} />
          })}
        </Pie>
        <Tooltip
          {...tooltipStyle}
          formatter={(value) => `${Number(value).toLocaleString()} (${pct(Number(value))}%)`}
        />
        {!compact && <Legend wrapperStyle={{ fontSize: 12, color: colors.muted }} />}
      </PieChart>
    </ResponsiveContainer>
  )
}
