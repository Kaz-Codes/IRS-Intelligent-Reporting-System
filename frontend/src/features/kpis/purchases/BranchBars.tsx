import {
  Bar, BarChart, CartesianGrid, Legend, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { count, money, pct } from '@/lib/kpiFormat'
import type { BranchSplit } from '@/lib/api/kpisPurchases'

const TAIL = [
  '#B87F09',  // gold
  '#B4531A',  // burnt orange
  '#3E6E9E',  // blue
  '#3B4654',  // slate
]

function ramp(colors: Record<string, string>, n: number): string[] {
  return [colors.healthy, ...TAIL].slice(0, n)
}

export function BranchBars({ split, height = 300, target }: {
  split: BranchSplit
  height?: number

  target?: { value: number; label: string }
}) {
  const { colors } = useTheme()
  const tick = { fill: colors.muted, fontSize: 11 }
  const palette = ramp(colors as unknown as Record<string, string>, split.bands.length)

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={split.rows} margin={{ top: 8, right: 10, left: 0, bottom: 4 }}
        barCategoryGap={split.rows.length <= 4 ? '34%' : '14%'} barGap={0}>
        <CartesianGrid strokeDasharray="3 3" stroke={colors.line} vertical={false} />
        <XAxis dataKey="branch" tick={tick} tickLine={false} interval={0} />
        {/* PINNED TO 0-100. Every group sums to 100% by construction, so a
            self-scaling axis would only ever magnify noise. */}
        <YAxis tick={tick} axisLine={false} tickLine={false} domain={[0, 100]}
          tickFormatter={(v: number) => `${v}%`} />
        <Tooltip {...tooltipStyle}
          labelFormatter={(b, payload) => {
            const row = payload?.[0]?.payload as
              { measured: number; value: number } | undefined
            return `${b} — ${count(row?.measured)} purchase orders · ${money(row?.value)}`
          }}
          formatter={(v, name, item) => {
            const key = String((item as { dataKey?: string })?.dataKey ?? '')
            const row = (item as { payload?: Record<string, number> })?.payload
            const n = row?.[`${key}_count`]
            const worth = row?.[`${key}_value`]
            return [
              `${pct(Number(v))} · ${count(n)} purchase orders · ${money(worth)}`,
              String(name),
            ]
          }} />
        {/* The legend is the only thing naming a band, now that colour no
            longer encodes severity, so it earns its space on a narrow card. */}
        <Legend wrapperStyle={{ fontSize: 11, color: colors.muted }} iconSize={9} />
        {/* THE TARGET IS THE FIRST BAND'S, not every band's, and the card
            says so. Drawn INSIDE the plot rather than in a right margin —
            at half a row that margin is width the bars need, and the label
            would be the widest thing on the card. */}
        {target && (
          <ReferenceLine y={target.value} stroke={colors.muted} strokeDasharray="4 4"
            label={{ value: target.label, position: 'insideTopRight',
              fill: colors.muted, fontSize: 10 }} />
        )}
        {split.bands.map((band, i) => (
          <Bar key={band.key} dataKey={band.key} name={band.name}
            fill={palette[i]} radius={[3, 3, 0, 0]} isAnimationActive={false} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  )
}
