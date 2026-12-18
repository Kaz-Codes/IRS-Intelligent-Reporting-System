import {
  Bar, BarChart, CartesianGrid, Cell, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { ChartCard, Empty } from '../shared'
import { InsightRow } from './InsightRow'
import { tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { BRAND } from '@/theme/tokens'
import { count, money, pct } from '@/lib/kpiFormat'
import type { CostBlock } from '@/lib/api/kpisPurchases'

const CHART_H = 300

export function CostCharts({ data }: { data: CostBlock }) {
  const { colors } = useTheme()
  const { p05_price_variance: p05, p06_supplier_spread: p06 } = data
  const tick = { fill: colors.muted, fontSize: 11 }

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">

      {/* WHERE THE EXCESS SITS. The strip under the tile names the top four;
          this ranks every category it found, because which ones are
          COMMODITIES is the judgement the business still has to make and it
          needs the whole list to make it. */}
      <ChartCard title="Excess over the median, by category"
        help={{
          what: 'The money paid above each item’s own median, grouped by the item’s category.',
          how: 'Each line’s positive excess is added to its category. The category comes from the item master, which resolves on every purchase line.',
          differs: 'THIS IS WHERE THE CAVEAT LIVES. A commodity’s price moves on its own, so excess concentrated in a raw-material category is partly the market rather than overpayment. Nothing is excluded — which categories count as commodities is a rule the business has not set.',
          basis: `${count(p05.item_years)} item-years, each bought ${p05.min_lines}+ times in a year.`,
        }}>
        {p05.by_category.length ? (
          <ResponsiveContainer width="100%" height={CHART_H}>
            <BarChart data={[...p05.by_category].reverse()} layout="vertical"
              margin={{ top: 4, right: 12, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.line} horizontal={false} />
              <XAxis type="number" tick={tick} tickLine={false}
                tickFormatter={(v: number) => `${(v / 1e6).toFixed(0)}m`} />
              <YAxis type="category" dataKey="label" tick={tick} tickLine={false}
                axisLine={false} width={132} />
              <Tooltip {...tooltipStyle}
                formatter={(v, _n, item) => {
                  const row = item?.payload as { share: number } | undefined
                  return [`${money(Number(v))} · ${pct(row?.share ?? null)} of the excess`, '']
                }} />
              <Bar dataKey="excess" fill={BRAND} radius={[0, 3, 3, 0]}
                isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </ChartCard>

      {/* WHICH ITEMS. A category is where to look; an item is what to act on. */}
      <ChartCard title="Items driving the excess"
        help={{
          what: 'The eight items carrying the most money paid above their own median.',
          how: 'Each item’s positive excess summed across every year it was bought enough times to have a median.',
          differs: 'The category chart beside this says WHERE to look; this says what to act on. An item appearing here with a commodity name is the same caveat one level down.',
          basis: `Top 8 of the items on ${count(p05.item_years)} item-years.`,
        }}>
        {p05.top_items.length ? (
          <ResponsiveContainer width="100%" height={CHART_H}>
            <BarChart data={[...p05.top_items].reverse()} layout="vertical"
              margin={{ top: 4, right: 12, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.line} horizontal={false} />
              <XAxis type="number" tick={tick} tickLine={false}
                tickFormatter={(v: number) => `${(v / 1e6).toFixed(0)}m`} />
              <YAxis type="category" dataKey="label" tick={tick} tickLine={false}
                axisLine={false} width={132} />
              <Tooltip {...tooltipStyle}
                formatter={(v, _n, item) => {
                  const row = item?.payload as { code: string } | undefined
                  return [`${money(Number(v))} · item ${row?.code ?? ''}`, '']
                }} />
              <Bar dataKey="excess" fill={colors.watch} radius={[0, 3, 3, 0]}
                isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </ChartCard>

      <InsightRow items={data.insights.price_variance} />

      {/* HOW FAR THE BREACHES RUN. The rate says how often; this says how
          badly, and the far bucket is where the data questions live. */}
      <ChartCard title="Supplier spread, by band"
        help={{
          what: 'Item-years bought from more than one supplier, bucketed by how far the dearest price sat above the cheapest.',
          how: 'Dearest over cheapest within one item and year, as a ratio. An item-year with a single supplier has nothing to be spread against and is in no bar.',
          differs: `The tile says how OFTEN the ${p06.limit}x limit is met; this says how badly it is missed when it is. The far bucket is the one to read sceptically — see the insight below.`,
          basis: basisText(p06.measured, p06.single_supplier),
        }}>
        {p06.distribution.length ? (
          <ResponsiveContainer width="100%" height={CHART_H}>
            <BarChart data={p06.distribution} margin={{ top: 8, right: 8, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.line} vertical={false} />
              <XAxis dataKey="bucket" tick={tick} tickLine={false} interval={0} />
              <YAxis tick={tick} axisLine={false} tickLine={false} allowDecimals={false} />
              <Tooltip {...tooltipStyle}
                formatter={(v) => [`${count(Number(v))} item-years`, '']} />
              <Bar dataKey="item_years" radius={[3, 3, 0, 0]} isAnimationActive={false}>
                {/* THE LIMIT IS THE COLOUR BREAK. The first two bands are
                    inside it and the rest are not — the same two-tone rule
                    the lateness chart uses, rather than a ramp that would
                    imply a scale nobody set. */}
                {p06.distribution.map((b, i) => (
                  <Cell key={b.bucket} fill={i < 2 ? colors.healthy : colors.risk} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </ChartCard>

      {/* THE WIDEST, NAMED. These are the rows to go and look at. */}
      <ChartCard title="Widest spreads"
        help={{
          what: 'The item-years whose dearest and cheapest prices sit furthest apart.',
          how: 'Dearest over cheapest within one item and year, over item-years bought from more than one supplier.',
          differs: 'READ THESE AS DATA QUESTIONS FIRST. A spread of five times or more is rarely one supplier charging five times another; it is usually one item code covering more than one product, or a mis-keyed price. Checked against units and specifications on the live book — neither explains these, so they are worth opening rather than explaining away.',
          basis: `Top 8 of ${count(p06.over)} item-years over ${p06.limit}x.`,
        }}>
        {p06.worst.length ? (
          <ResponsiveContainer width="100%" height={CHART_H}>
            <BarChart data={[...p06.worst].reverse()} layout="vertical"
              margin={{ top: 4, right: 12, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.line} horizontal={false} />
              {/* LOGARITHMIC, because these run from single digits to
                  thousands. On a linear axis every bar but the first is a
                  sliver, which is the readability problem the leg chart's
                  axis cap already had to solve once. */}
              <XAxis type="number" scale="log" domain={['auto', 'auto']}
                tick={tick} tickLine={false}
                tickFormatter={(v: number) => `${v}x`} />
              <YAxis type="category" dataKey="label" tick={tick} tickLine={false}
                axisLine={false} width={132} />
              <Tooltip {...tooltipStyle}
                formatter={(v, _n, item) => {
                  const row = item?.payload as {
                    year: string; suppliers: number; spend: number
                    dearest: string; dearest_price: number
                    cheapest: string; cheapest_price: number
                  } | undefined
                  return [
                    `${Number(v).toLocaleString()}x in ${row?.year ?? ''} · `
                    + `${row?.dearest ?? ''} ${money(row?.dearest_price)} vs `
                    + `${row?.cheapest ?? ''} ${money(row?.cheapest_price)} · `
                    + `${count(row?.suppliers)} suppliers · ${money(row?.spend)} spent`,
                    '',
                  ]
                }} />
              <ReferenceLine x={p06.limit} stroke={colors.muted} strokeDasharray="4 4" />
              <Bar dataKey="spread" fill={colors.risk} radius={[0, 3, 3, 0]}
                isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </ChartCard>

      <InsightRow items={data.insights.supplier_spread} />
    </div>
  )
}

function basisText(measured: number, single: number) {
  return `${count(measured)} comparable item-years; ${count(single)} more had a single `
    + 'supplier and nothing to compare against.'
}
