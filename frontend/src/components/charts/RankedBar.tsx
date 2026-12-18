import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Cell, ReferenceLine, ResponsiveContainer } from 'recharts'
import { useTheme } from '@/theme/ThemeContext'
import { BRAND, BRAND_LIGHT, BRAND_DEEP, GOLD } from '@/theme/tokens'
import { lerpColor, tooltipStyle, compactNumber, axisLabel } from './utils'
import { compactMoney, count } from '@/lib/format'

interface Props {
  data: Record<string, unknown>[]
  category: string
  value: string
  height?: number
  benchmark?: number

  invertColor?: boolean

  unit?: string

  valueKey?: string

  countNoun?: string

  moneyAxis?: boolean

  percentPair?: { value: string; other: string }

  tooltip?: (row: Record<string, unknown>) => string
}

const MIN_AXIS_WIDTH = 130
const MAX_AXIS_WIDTH = 240
const CHAR_PX = 6.2


export function RankedBar({
  data, category, value, height = 320, benchmark, invertColor = false, unit,
  valueKey, countNoun, moneyAxis = false, percentPair, tooltip,
}: Props) {
  const { colors } = useTheme()
  const sorted = [...data].sort((a, b) => (a[value] as number) - (b[value] as number))
  const values = sorted.map((d) => d[value] as number)
  const max = Math.max(...values)
  const min = Math.min(...values)

  const longestLabel = sorted.reduce((n, d) => Math.max(n, String(d[category] ?? '').length), 0)
  const axisWidth = Math.min(MAX_AXIS_WIDTH, Math.max(MIN_AXIS_WIDTH, Math.ceil(longestLabel * CHAR_PX)))
  const maxChars = Math.floor(axisWidth / CHAR_PX)
  const formatTick = (tick: unknown) => {
    const label = String(tick ?? '')
    return label.length > maxChars ? `${label.slice(0, maxChars - 1)}…` : label
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={sorted} layout="vertical" margin={{ top: 5, right: 24, left: 8, bottom: unit ? 18 : 5 }}>
        <CartesianGrid horizontal={false} stroke={colors.line} />
        <XAxis
          type="number"
          tick={{ fill: colors.muted, fontSize: 12 }}
          axisLine={{ stroke: colors.line }}
          tickLine={false}
          tickFormatter={compactNumber}
          label={axisLabel(unit, 'x', colors.muted)}
        />
        <YAxis
          type="category"
          dataKey={category}
          width={axisWidth}
          tickFormatter={formatTick}
          tick={{ fill: colors.ink, fontSize: 12 }}
          axisLine={false}
          tickLine={false}
          interval={0}
        />
        <Tooltip
          {...tooltipStyle}
          formatter={(raw: unknown, _name: unknown, entry: unknown) => {
            const n = Number(raw)
            const row = (entry as { payload?: Record<string, unknown> })?.payload
            const other = valueKey ? Number(row?.[valueKey]) : NaN

            if (tooltip) return [tooltip(row ?? {}), '']

            if (percentPair) {
              const shown = `${n.toFixed(1)}% ${percentPair.value}`
              return Number.isFinite(other)
                ? [`${shown} · ${other.toFixed(1)}% ${percentPair.other}`, '']
                : [shown, '']
            }

            if (moneyAxis) {
              const shown = compactMoney(n)
              return Number.isFinite(other)
                ? [`${shown} · ${countNoun ? count(other, countNoun) : other.toLocaleString()}`, '']
                : [shown, '']
            }

            const shown = countNoun ? count(n, countNoun) : n.toLocaleString()
            return Number.isFinite(other)
              ? [`${shown} · ${compactMoney(other)}`, '']
              : [shown, '']
          }}
        />
        {benchmark !== undefined && (
          <ReferenceLine x={benchmark} stroke={GOLD} strokeDasharray="4 4" label={{ value: 'target', fill: GOLD, fontSize: 11, position: 'insideTopRight' }} />
        )}
        <Bar dataKey={value} radius={[0, 4, 4, 0]} maxBarSize={40} isAnimationActive={false}>
          {sorted.map((d, i) => {
            const v = d[value] as number
            const fill = invertColor
              ? v === max ? colors.risk : BRAND
              : lerpColor(BRAND_LIGHT, BRAND_DEEP, max === min ? 1 : (v - min) / (max - min))
            return <Cell key={i} fill={fill} />
          })}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
