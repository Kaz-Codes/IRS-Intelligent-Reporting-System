import { PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { useTheme } from '@/theme/ThemeContext'
import { tooltipStyle } from './utils'
import { money, count } from '@/lib/format'

export interface MovementSlice {
  name: string
  trips: number
  freight: number
  colour: string
}

interface Props {
  data: MovementSlice[]
  height?: number
}


const MIN_LABEL_PCT = 5

function SliceLabel(props: {
  cx?: number; cy?: number; midAngle?: number
  innerRadius?: number; outerRadius?: number; percent?: number
}) {
  const { cx = 0, cy = 0, midAngle = 0, outerRadius = 0, percent = 0 } = props
  const pct = percent * 100
  if (pct < MIN_LABEL_PCT) return null
  const RADIAN = Math.PI / 180
  const r = outerRadius * 0.62
  const x = cx + r * Math.cos(-midAngle * RADIAN)
  const y = cy + r * Math.sin(-midAngle * RADIAN)
  return (
    <text x={x} y={y} textAnchor="middle" dominantBaseline="central"
      fill="#fff" fontSize={13} fontWeight={700}>
      {pct.toFixed(pct < 10 ? 1 : 0)}%
    </text>
  )
}

export function MovementPie({ data, height = 300 }: Props) {
  const { colors } = useTheme()
  const total = data.reduce((n, d) => n + d.trips, 0)
  const byName = new Map(data.map((d) => [d.name, d]))

  return (
    <div role="img"
      aria-label="Pie chart of the share of trips by movement type, with freight on hover.">
      <ResponsiveContainer width="100%" height={height}>
        <PieChart margin={{ top: 8, right: 8, bottom: 8, left: 8 }}>
          <Pie
            data={data}
            dataKey="trips"
            nameKey="name"
            innerRadius={0}
            outerRadius="78%"
            paddingAngle={1}
            label={SliceLabel}
            labelLine={false}
            isAnimationActive={false}
          >
            {data.map((d) => (
              <Cell key={d.name} fill={d.colour}
                stroke={colors.surface} strokeWidth={2} />
            ))}
          </Pie>
          <Tooltip
            {...tooltipStyle}
            formatter={(value: unknown, name: unknown) => {
              const slice = byName.get(String(name))
              const trips = Number(value) || 0
              const share = total ? (trips / total) * 100 : 0
              return [
                `${count(trips, 'trip')} · ${share.toFixed(1)}% · `
                + `${money(slice?.freight ?? 0)} freight`,
                String(name),
              ]
            }} />
          <Legend wrapperStyle={{ fontSize: 12, color: colors.muted }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  )
}
