import {
  Bar, BarChart, CartesianGrid, Cell, Legend, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { ChartCard, Empty, monthLabel } from '../shared'
import { tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { count } from '@/lib/kpiFormat'
import { InsightRow } from './InsightRow'
import type { DeliveryBlock } from '@/lib/api/kpisPurchases'
import { BranchBars } from './BranchBars'
import { BranchTrend } from './BranchTrend'

const CHART_H = 300


const LEGS = [
  { key: 'internal_mean', name: 'Demand to PO (internal)',
    colour: (c: { risk: string }) => c.risk },
  { key: 'supplier_mean', name: 'PO to receipt (supplier)',
    colour: (c: { healthy: string }) => c.healthy },
] as const

export function DeliveryCharts({ data }: { data: DeliveryBlock }) {
  const { colors } = useTheme()
  const { p01_on_time: p01, p04_cycle_time: p04 } = data

  const tick = { fill: colors.muted, fontSize: 12 }
  const branchMonths = p01.by_branch_month
  const sparse = branchMonths.series.filter((s) => s.sparse).length
  const thinLegMonths = p04.by_month.filter((m) => m.thin).length
  const legsAxis = p04.legs_axis

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">

      {/* HOW LATE, AND AT WHICH FACTORY. The tile gives one rate and the
          band strip under it gives the overall split; neither can show that
          the branches run 16.7 percentage points apart. */}
      <ChartCard title="How late the late orders were, by branch"
        help={{
          what: 'Each branch\u2019s own purchase orders split across the same lateness bands the tile uses.',
          how: 'Per branch, the share of ITS purchase orders in each band \u2014 so every group sums to 100%. An order\u2019s lateness is the AVERAGE of its late lines, so one very late line no longer makes a six-line order read as wholly very late.',
          differs: 'SHARES, NOT COUNTS. The branches differ in size by 19 to 1 (NEN runs 7,870 purchase orders against BF-II\u2019s 418), so a count axis would make the small ones invisible and show size rather than performance. The count behind every bar is in the tooltip. Note NEN is Northstar Engineering and BF is Blueforge Engineering \u2014 the opposite of the intuitive reading. Two codes are on no chart here at all: HQ1, the in-house import channel rather than a factory, and NBL \u2014 both were removed from the purchases population.',
          basis: `${count(p01.measured)} purchased orders across ${count(p01.by_branch.rows.length)} branches.`
            + (p01.by_branch.unstated ? ` ${count(p01.by_branch.unstated)} record no branch and are in no group.` : ''),
        }}
        footnote={p01.avg_days_late != null
          ? `The green bar is each branch\u2019s on-time share and the dashed line is its target. Average ${p01.avg_days_late} days late when late.`
          : undefined}>
        {p01.by_branch.rows.length ? (
          <BranchBars split={p01.by_branch}
            target={{ value: p01.target_pct, label: `target ${p01.target_pct}%` }} />
        ) : <Empty />}
      </ChartCard>

      {/* THE INTERNAL LEG AGAINST ITS CEILING, PER BRANCH. The leg the
          business controls, and the branches are not alike on it either. */}
      <ChartCard title="Demand to PO, by branch"
        help={{
          what: 'How long the internal half of the cycle took \u2014 store demand to purchase order \u2014 split by branch against the same bands the tile uses.',
          how: 'Per order: the earliest demand date on its lines to the earliest PO date. The first bar of each group is the compliance band the tile\u2019s rate is built from, so the chart and the tile cannot disagree about what counts as within.',
          differs: 'This is the leg procurement controls; the supplier leg carries no target and is charted by year below instead. Shares rather than counts, for the same reason as the chart above.',
          basis: `${count(p04.measured)} purchase orders carry both dates, across ${count(p04.by_branch.rows.length)} branches.`
            + (p04.by_branch.unstated ? ` ${count(p04.by_branch.unstated)} record no branch.` : ''),
        }}
        footnote={`The green bar is each branch’s share within ${p04.target_days} days and the dashed line is its target.`}>
        {p04.by_branch.rows.length ? (
          <BranchBars split={p04.by_branch}
            target={{ value: p04.target_pct, label: `target ${p04.target_pct}%` }} />
        ) : <Empty />}
      </ChartCard>

      <InsightRow items={data.insights.branch_bands} />

      {/* ON-TIME BY MONTH, ONE LINE PER BRANCH. Full width — five lines over
          fifty months on one axis is a thicket. ONE PANEL PER BRANCH
          instead, on a shared 0–100 axis so the comparison survives, with
          the blended series first in the neutral ink: the twenty-point fall
          over two years is the clearest signal in the book. */}
      <ChartCard title="On-time rate by month, one panel per branch" wide
        help={{
          what: 'The on-time delivery rate month by month, as one small chart per branch.',
          how: 'Each order is counted in the month it was RECEIVED, not the month it was ordered — that is when the outcome happened. Dating by PO would credit a month for a delivery that landed in the next one, and the lines would move whenever the ordering pattern did rather than whenever performance did.',
          differs: 'ONE PANEL PER BRANCH rather than one axis holding every branch. Five series over fifty months cross constantly, and the branch that swings hardest draws the eye regardless of how little it carries; separate panels trade comparing two branches at a single instant — which nobody did reliably in the thicket — for reading any branch’s shape at a glance. The first panel is ALL branches and is the same series the tile is built from, so it cannot disagree with it. A month a branch did no business in is a BREAK in its line, not a bridge: drawing through would invent a rate.',
          basis: `${count(branchMonths.rows.length)} months across ${count(branchMonths.series.length - 1)} branches`
            + (sparse
              ? `. ${count(sparse)} carry too few measurable months to read as a trend, and say so on their own panel.`
              : '.'),
        }}
        footnote={'Every panel shares one 0–100 axis, so the comparison between branches is still '
          + `there by position. The dashed line is the ${p01.target_pct}% target. A branch keeps `
          + 'the same colour on every chart on this tab.'}>
        {branchMonths.rows.length ? (
          <BranchTrend data={branchMonths} branchOrder={data.branch_order}
            target={{ value: p01.target_pct, label: `target ${p01.target_pct}%` }} />
        ) : <Empty />}
      </ChartCard>

      <InsightRow items={data.insights.branch_trend} />

      {/* THE TWO LEGS, BY MONTH — the finding this tab exists to surface.
          GROUPED BARS, which is the module's rule for a SPLIT: lines carry
          the totals, grouped bars carry the breakdowns, exactly as the
          Transport tab charts its own monthly splits. This was briefly
          turned into lines on the half of that rule about a time axis —
          which applies to the totals, not to a split, and the two legs here
          are a split. Side by side they share one axis, which is what the
          question "where does the cycle go" actually asks. */}
      <ChartCard title="Where the cycle goes, by month" wide
        help={{
          what: 'The two halves of the procurement cycle — internal, then supplier — as a mean per month. The two bars add to the whole cycle exactly.',
          how: 'Internal is demand to PO; supplier is PO to the order being fully received. MEANS rather than medians, because only means DECOMPOSE: the two bars add to the cycle exactly, which is what this chart is for. Medians never add — the order that is median on one leg is not the order that is median on the other. Both legs are measured over the orders carrying BOTH, so the sum is exact month by month. Note a mean is not a typical order — the tail is long enough that only about a quarter of orders sit above the internal mean — so read these as how the time DIVIDES, not as what one order looks like. Each order is counted in the month its PO was raised, falling back to its demand date — both legs are anchored on the order being RAISED, so dating by receipt would put an internal leg in a month it had already finished in.',
          differs: 'BY MONTH, the house grain. This was by YEAR first, on the reasoning that a structural figure would only be made noisier by a finer grain — but that made it the one time series in the module on a different grain from every other, and the median month carries 586 orders, so a monthly median is a solid figure rather than a handful of rows of arithmetic.',
          basis: `${count(p04.internal.measured)} purchase orders carry the internal leg, ${count(p04.supplier.measured)} the supplier leg, over ${count(p04.by_month.length)} months`
            + (thinLegMonths ? `. ${count(thinLegMonths)} months rest on under 10 orders and are drawn faded.` : '.'),
        }}
        footnote={'Suppliers deliver close to the day the PO is raised; the time goes into raising it.'
          + (thinLegMonths
            ? ' A faded bar is a thin month — under 10 orders — where one order moves the mean. No month is withheld: a missing bar would read as missing data.'
            : '')
          + (legsAxis.clipped
            ? ` The axis is capped at ${legsAxis.max} days so the ordinary months are readable;`
              + ` ${count(legsAxis.clipped)} months run past it (the longest `
              + `${legsAxis.clipped_max} days) and are drawn with a dotted top edge, with their`
              + ' true figures in the tooltip.'
            : '')}>
        {p04.by_month.length ? (
          <ResponsiveContainer width="100%" height={CHART_H}>
            <BarChart data={p04.by_month} margin={{ top: 8, right: 56, left: 0, bottom: 4 }}
              barCategoryGap={p04.by_month.length <= 4 ? '40%'
                : p04.by_month.length <= 12 ? '26%' : '12%'} barGap={0}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.line} vertical={false} />
              <XAxis dataKey="month" tick={tick} tickLine={false}
                tickFormatter={monthLabel} minTickGap={18} />
              {/* THE AXIS IS CAPPED TO THE MONTHS THAT CAN BE READ, and the
                  ceiling comes from the server — which months are reliable
                  enough to set a scale is a judgement about the DATA, not a
                  rendering choice. `allowDataOverflow` is what actually
                  clips; without it recharts quietly widens the domain back
                  out to fit the outliers and the cap does nothing. */}
              <YAxis tick={tick} axisLine={false} tickLine={false}
                domain={legsAxis.max != null ? [0, legsAxis.max] : undefined}
                allowDataOverflow={legsAxis.max != null}
                tickFormatter={(v: number) => `${v}d`} />
              <Tooltip {...tooltipStyle}
                labelFormatter={(m, payload) => {
                  const row = payload?.[0]?.payload as
                    { orders: number; cycle_mean: number } | undefined
                  return `${monthLabel(String(m))} — ${row?.cycle_mean ?? '—'} days`
                    + ` · ${count(row?.orders)} purchase orders`
                }}
                formatter={(v, n, item) => {
                  const row = (item as { payload?: Record<string, number | boolean> })?.payload
                  return [
                    `${Number(v)} days`
                    + ((row?.thin as boolean) ? ' (thin month)' : ''),
                    String(n),
                  ]
                }} />
              <Legend wrapperStyle={{ fontSize: 12, color: colors.muted }} />
              <ReferenceLine y={p04.target_days} stroke={colors.muted} strokeDasharray="4 4"
                label={{ value: `ceiling ${p04.target_days}d`, position: 'right',
                  fill: colors.muted, fontSize: 10 }} />
              {LEGS.map(({ key, name, colour }) => (
                <Bar key={key} dataKey={key} name={name} fill={colour(colors)}
                  radius={[2, 2, 0, 0]} isAnimationActive={false}>
                  {/* A THIN MONTH IS DRAWN FAINT. The hollow dot a line chart
                      uses has no equivalent on a bar, but the vocabulary has
                      to survive the change — a month resting on two orders
                      must not read as solidly as one resting on six hundred.
                      Opacity rather than a second colour, so it still reads
                      as its own leg. */}
                  {p04.by_month.map((m) => {
                    const v = m[key] as number | null
                    const clipped = legsAxis.max != null && v != null && v > legsAxis.max
                    return (
                      <Cell key={m.month} fillOpacity={m.thin ? 0.35 : 1}
                        stroke={clipped ? colour(colors) : undefined}
                        strokeDasharray={clipped ? '2 2' : undefined} />
                    )
                  })}
                </Bar>
              ))}
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </ChartCard>

      <InsightRow items={data.insights.cycle_legs} />
    </div>
  )
}
