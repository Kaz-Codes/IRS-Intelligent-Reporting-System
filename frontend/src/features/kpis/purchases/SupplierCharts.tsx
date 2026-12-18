import {
  Bar, BarChart, CartesianGrid, Cell,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { ChartCard, Empty } from '../shared'
import { InsightRow } from './InsightRow'
import { tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { BRAND } from '@/theme/tokens'
import { count, money, pct } from '@/lib/kpiFormat'
import type { SupplierBaseBlock } from '@/lib/api/kpisPurchases'

const CHART_H = 300

export function SupplierCharts({ data }: { data: SupplierBaseBlock }) {
  const { colors } = useTheme()
  const { p08_concentration: p08, p09_single_source: p09 } = data
  const tick = { fill: colors.muted, fontSize: 11 }
  const nameAxis = { type: 'category' as const, tick, tickLine: false,
    axisLine: false, width: 168 }

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">

      <ChartCard title="Top suppliers by spend"
        help={{
          what: 'The ten suppliers holding the most of the book, in rupees.',
          how: 'Spend summed per supplier over every purchase line. EVERY named supplier is ranked, the group companies and Import (HQ1) included. Both used to be withheld and are now counted as suppliers by decision, so the largest supplier here can legitimately be a Northstar company or the in-house import channel rather than a third party. A line is unattributed only when its supplier cell is blank.',
          differs: 'THE CHART BESIDE THIS RANKS THE SAME SUPPLIERS BY ORDERS, and the two lists barely overlap. Money and workload sit with different suppliers; each chart carries the other figure in its hover so neither can be read alone.',
          basis: `${count(p08.suppliers)} suppliers carrying ${money(p08.total_spend)}.`
            + (p08.unattributed_spend
              ? ` A further ${money(p08.unattributed_spend)} names no supplier at all and is in no bar.`
              : ''),
        }}>
        {p08.top_by_value_rows.length ? (
          <ResponsiveContainer width="100%" height={CHART_H}>
            <BarChart data={[...p08.top_by_value_rows].reverse()} layout="vertical"
              margin={{ top: 4, right: 12, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.line} horizontal={false} />
              <XAxis type="number" tick={tick} tickLine={false}
                tickFormatter={(v: number) => `${(v / 1e6).toFixed(0)}m`} />
              <YAxis dataKey="supplier" {...nameAxis} />
              <Tooltip {...tooltipStyle}
                formatter={(v, _n, item) => {
                  const row = item?.payload as
                    { spend_pct: number | null; orders: number } | undefined
                  return [
                    `${money(Number(v))} · ${pct(row?.spend_pct ?? null)} of attributed `
                    + `spend · ${count(row?.orders)} purchase orders`,
                    '',
                  ]
                }} />
              <Bar dataKey="spend" fill={BRAND} radius={[0, 3, 3, 0]}
                isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </ChartCard>

      <ChartCard title="Top suppliers by orders"
        help={{
          what: 'The ten suppliers appearing on the most purchase orders.',
          how: 'Distinct purchase orders a supplier appears on. An order naming several suppliers counts for each of them, so these are not a partition of the order total.',
          differs: 'A SUPPLIER CAN BE BUSY AND CHEAP. This ranks the ones the department deals with most often, which is a workload and a relationship-management question rather than an exposure one. The spend rides in the hover so the gap is visible on every bar.',
          basis: `${count(p08.total_orders)} purchase orders naming a supplier`
            + (p08.shared_orders
              ? `; ${count(p08.shared_orders)} of them name more than one.`
              : '.'),
        }}>
        {p08.top_by_orders_rows.length ? (
          <ResponsiveContainer width="100%" height={CHART_H}>
            <BarChart data={[...p08.top_by_orders_rows].reverse()} layout="vertical"
              margin={{ top: 4, right: 12, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.line} horizontal={false} />
              <XAxis type="number" tick={tick} tickLine={false} allowDecimals={false} />
              <YAxis dataKey="supplier" {...nameAxis} />
              <Tooltip {...tooltipStyle}
                formatter={(v, _n, item) => {
                  const row = item?.payload as
                    { spend: number; spend_pct: number | null } | undefined
                  return [
                    `${count(Number(v))} purchase orders · ${money(row?.spend)} `
                    + `(${pct(row?.spend_pct ?? null)} of spend)`,
                    '',
                  ]
                }} />
              <Bar dataKey="orders" fill={colors.info} radius={[0, 3, 3, 0]}
                isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </ChartCard>

      <InsightRow items={data.insights.concentration} />

      <ChartCard title="Sole-source suppliers"
        help={{
          what: 'The suppliers that are the only vendor an item code has ever been bought from, ranked by the money locked to them.',
          how: 'An item code with exactly one supplier across the window is single-sourced; its spend, its orders and its name are attributed to that supplier. Ranked by spend, with the item count beside it.',
          differs: 'BREADTH AND EXPOSURE ARE DIFFERENT RISKS. A supplier sole-sourcing hundreds of cheap item codes is an administrative dependency; one sole-sourcing a single enormous line is a continuity risk. The hover carries both and the insight names them apart.',
          basis: `${count(p09.sole_suppliers)} suppliers are the only source of at least one item code.`,
        }}>
        {p09.top_suppliers.length ? (
          <ResponsiveContainer width="100%" height={CHART_H}>
            <BarChart data={[...p09.top_suppliers].reverse()} layout="vertical"
              margin={{ top: 4, right: 12, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.line} horizontal={false} />
              <XAxis type="number" tick={tick} tickLine={false}
                tickFormatter={(v: number) => `${(v / 1e6).toFixed(0)}m`} />
              <YAxis dataKey="supplier" {...nameAxis} />
              <Tooltip {...tooltipStyle}
                formatter={(v, _n, item) => {
                  const row = item?.payload as {
                    items: number; orders: number; spend_pct: number | null
                    item_names: string[]
                  } | undefined
                  const named = (row?.item_names ?? []).slice(0, 3).join(', ')
                  return [
                    `${money(Number(v))} · ${pct(row?.spend_pct ?? null)} of the exposure`
                    + ` · ${count(row?.items)} item codes over ${count(row?.orders)} purchase orders`
                    + (named ? ` · ${named}` : ''),
                    '',
                  ]
                }} />
              <Bar dataKey="spend" fill={colors.watch} radius={[0, 3, 3, 0]}
                isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </ChartCard>

      <ChartCard title="Single-sourced items"
        help={{
          what: 'The ten item codes with no second supplier that carry the most spend, each named with the one vendor it comes from.',
          how: 'Spend per item code over items bought from exactly one supplier in the window.',
          differs: 'THIS IS THE REGISTER. The tile gives a percentage and the supplier chart gives a ranking; only this says which specific purchases have no fallback and no competitive reference price. It is the list to act on.',
          basis: `${count(p09.single_items)} single-sourced item codes carrying ${money(p09.single_spend)}.`,
        }}>
        {p09.top_items.length ? (
          <ResponsiveContainer width="100%" height={CHART_H}>
            <BarChart data={[...p09.top_items].reverse()} layout="vertical"
              margin={{ top: 4, right: 12, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.line} horizontal={false} />
              <XAxis type="number" tick={tick} tickLine={false}
                tickFormatter={(v: number) => `${(v / 1e6).toFixed(0)}m`} />
              <YAxis dataKey="item" {...nameAxis} />
              <Tooltip {...tooltipStyle}
                formatter={(v, _n, item) => {
                  const row = item?.payload as {
                    code: string; supplier: string
                    spend_pct: number | null; orders: number
                  } | undefined
                  return [
                    `${money(Number(v))} · ${pct(row?.spend_pct ?? null)} of the exposure`
                    + ` · only from ${row?.supplier ?? ''}`
                    + ` · ${count(row?.orders)} purchase orders · item ${row?.code ?? ''}`,
                    '',
                  ]
                }} />
              {/* ONE ITEM CAN BE MOST OF THE EXPOSURE, and on this book one
                  is — 61% of it. The top bar takes the risk ink so the
                  reader sees that before reading any ranking into the rest. */}
              <Bar dataKey="spend" radius={[0, 3, 3, 0]} isAnimationActive={false}>
                {[...p09.top_items].reverse().map((r, i, all) => (
                  <Cell key={r.code}
                    fill={i === all.length - 1 ? colors.risk : colors.watch} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </ChartCard>

      <InsightRow items={data.insights.single_source} />
    </div>
  )
}
