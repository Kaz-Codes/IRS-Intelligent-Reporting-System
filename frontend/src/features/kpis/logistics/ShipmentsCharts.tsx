import {
  Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { axisLabel, tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { BRAND, CHART_SEQUENCE, GOLD } from '@/theme/tokens'
import { count, days, pct } from '@/lib/kpiFormat'
import type { ShipmentsBlock } from '@/lib/api/kpisLogistics'
import { ChartCard, Empty, monthLabel } from '../shared'


export function ShipmentsCharts({ data }: { data: ShipmentsBlock }) {
  const { colors } = useTheme()
  const e01 = data.e01_hub_dwell
  const e03 = data.e03_port_in_to_sail
  const e08 = data.e08_docs_lead
  const e04 = data.e04_transit
  const e05 = data.e05_arrival_adherence
  const e06 = data.e06_cycle
  const e09 = data.e09_throughput

  const label = <T extends { month: string }>(rows: T[]) =>
    rows.map((r) => ({ ...r, label: monthLabel(r.month) }))

  const dwell = e01.buckets ?? []
  const docs = e08.buckets.map((b) => ({ label: b.bucket, shipments: b.shipments }))
  const delay = e05.buckets.map((b) => ({ label: b.bucket, shipments: b.shipments }))
  const sailWait = label(e03.by_month).filter((q) => q.rate_pct !== null)
  const transit = label(e04.by_month).filter((q) => q.rate_pct !== null)
  const cycle = label(e06.by_month).filter((q) => q.rate_pct !== null)
  const volume = label(e09.by_month)
  const legs = e06.legs


  const THIN_MONTH = 10
  const chartBasis = (
    rows: { measured: number }[],
    tile: { measured: number },
    noun: string,
  ) => {
    const charted = rows.reduce((n, r) => n + r.measured, 0)
    const thin = rows.filter((r) => r.measured < THIN_MONTH).length
    return `${count(rows.length)} month(s), ${count(charted)} ${noun}`
      + (charted === tile.measured
        ? '.'
        : ` — ${count(tile.measured - charted)} of the tile's `
          + `${count(tile.measured)} carry no sailing date and fall in no month.`)
      + (thin ? ` ${count(thin)} month(s) carry fewer than ${count(THIN_MONTH)}`
        + ' and are drawn as hollow points.' : '')
  }


  const thinDot = (stroke: string) => (props: {
    cx?: number; cy?: number; payload?: { measured?: number }
  }) => {
    const { cx, cy, payload } = props
    if (cx === undefined || cy === undefined) return <g />
    const lean = (payload?.measured ?? 0) < THIN_MONTH
    return (
      <circle cx={cx} cy={cy} r={lean ? 4 : 3} stroke={stroke} strokeWidth={2}
        fill={lean ? colors.surface : stroke} />
    )
  }


  const rateTooltip = (v: unknown, _n: unknown, p: unknown) => {
    const row = (p as { payload?: { measured?: number } })?.payload
    return [`${pct(Number(v))} of ${count(row?.measured ?? 0)} shipments`, '']
  }


  const bucketFill = (index: number, badUpTo: number) =>
    index <= badUpTo ? colors.risk : CHART_SEQUENCE[1]

  return (
    <section aria-label="Export shipment KPI breakdowns"
      className="grid grid-cols-1 gap-4 xl:grid-cols-2">

      {/* 1 — the tail a headline rate cannot show */}
      <ChartCard wide title="Shipments by days waiting at HUB"
        footnote={e01.before_arrival
          ? `${count(e01.before_arrival)} shipment(s) record a port-in before the goods reached the yard; that is a date fault, not a negative wait.`
          : undefined}
        help={{
          what: 'How dwell is distributed, rather than averaged into one figure.',
          how: 'Port-in minus HUB arrival, per shipment, bucketed.',
          differs: `The mean is ${days(e01.mean_days)} days — far above a typical wait, because ${count(e01.over_long)} shipment(s) over ${count(e01.long_days)} days pull it up. That tail is exactly what this view exists to show.`,
          basis: `${count(e01.measured)} shipment(s) carrying both dates.`,
        }}>
        {e01.measured === 0 ? <Empty /> : (
          <div role="img" aria-label="Bar chart of shipments grouped by how many days they waited at HUB.">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={dwell.map((b) => ({ label: b.bucket, shipments: b.shipments }))}
                margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }}
                  tickLine={false} label={axisLabel('Days at HUB', 'x', colors.muted)} />
                <YAxis allowDecimals={false} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('Shipments', 'y', colors.muted)} />
                <Tooltip {...tooltipStyle}
                  formatter={(v: unknown) => [`${count(Number(v))} shipments`, '']} />
                <Bar dataKey="shipments" fill={GOLD} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 3 — the clearest trend in the book */}
      <ChartCard wide title={`Share sailing within ${count(e03.target_days)} days of port-in, by month`}
        help={{
          what: 'How often containers caught their vessel within a week of reaching the terminal, month by month.',
          how: `ETD minus port-in, counted as a pass at ${count(e03.target_days)} days or under — the same test the tile applies, taken per month of sailing. The shipment count behind each point is in the tooltip.`,
          differs: `The tile is one rate over the whole book; this is the direction it is moving. Month to month it is noisy — adjacent months swing by forty points on this leg — but every month of 2024 and most of 2025 sit above the 2026 months, which is the finding. The dashed line is the ${pct(e03.target_pct)} bar the tile is judged against.`,
          basis: chartBasis(sailWait, e03, 'shipment(s)'),
        }}>
        {sailWait.length === 0 ? <Empty /> : (
          <div role="img" aria-label="Line chart of the share of shipments sailing within the target days of port-in, by month.">
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={sailWait} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('% within target', 'y', colors.muted)} />
                <ReferenceLine y={e03.target_pct} stroke={colors.muted} strokeDasharray="3 3" />
                <Tooltip {...tooltipStyle} formatter={rateTooltip} />
                <Line type="monotone" dataKey="rate_pct" stroke={BRAND}
                  strokeWidth={2} dot={thinDot(BRAND)} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 8 — the caveat, drawn */}
      <ChartCard title="Shipments by documentation lead before sailing"
        footnote={e08.after_sailing
          ? `${count(e08.after_sailing)} shipment(s) cleared customs papers after their own sailing date.`
          : undefined}
        help={{
          what: 'How far ahead of sailing the customs papers were ready.',
          how: `ETD minus the C.C. Docs date, bucketed. Anything at ${count(e08.lead_days)} days or more counts as clear.`,
          differs: e08.note,
          basis: `${count(e08.measured)} shipment(s) carrying both dates.`,
        }}>
        {e08.measured === 0 ? <Empty /> : (
          <div role="img" aria-label="Bar chart of shipments grouped by how many days before sailing their customs documents were cleared.">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={docs} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }}
                  tickLine={false} label={axisLabel('Lead before sailing', 'x', colors.muted)} />
                <YAxis allowDecimals={false} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('Shipments', 'y', colors.muted)} />
                <Tooltip {...tooltipStyle}
                  formatter={(v: unknown) => [`${count(Number(v))} shipments`, '']} />
                <Bar dataKey="shipments" radius={[4, 4, 0, 0]}>
                  {docs.map((b, i) => (
                    <Cell key={b.label} fill={bucketFill(i, 1)} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 5 — the weakest figure on the tab */}
      <ChartCard title="Shipments by days late against the promised arrival"
        help={{
          what: 'How late the shipments that missed their promised date actually were.',
          how: 'Actual arrival minus CRO arrival, bucketed, over delivered shipments carrying both.',
          differs: `A rate says how many were late; this says by how much. ${e05.p90_days === null ? '' : `The slowest tenth ran ${days(e05.p90_days)} days or more past the promise.`}`,
          basis: `${count(e05.measured)} delivered shipment(s) carrying both dates.`,
        }}>
        {e05.measured === 0 ? <Empty /> : (
          <div role="img" aria-label="Bar chart of delivered shipments grouped by how many days late they arrived against the promised date.">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={delay} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }}
                  tickLine={false} label={axisLabel('Days late', 'x', colors.muted)} />
                <YAxis allowDecimals={false} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('Shipments', 'y', colors.muted)} />
                <Tooltip {...tooltipStyle}
                  formatter={(v: unknown) => [`${count(Number(v))} shipments`, '']} />
                <Bar dataKey="shipments" radius={[4, 4, 0, 0]}>
                  {delay.map((b, i) => (
                    <Cell key={b.label} fill={i === 0 ? CHART_SEQUENCE[1] : colors.risk} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 4 — the carrier's leg */}
      <ChartCard wide title={`Share arriving within ${count(e04.target_days)} days at sea, by month`}
        help={{
          what: 'How often the ocean leg came in within target, month by month.',
          how: `Actual arrival minus ETD, counted as a pass at ${count(e04.target_days)} days or under, per month of sailing, over delivered shipments.`,
          differs: `This is the shipping line’s performance rather than this team’s, and it is two thirds of the cycle — a cycle that worsens while this line is flat was worsened on shore. The dashed line is the ${pct(e04.target_pct)} bar.`,
          basis: chartBasis(transit, e04, 'delivered shipment(s)'),
        }}>
        {transit.length === 0 ? <Empty /> : (
          <div role="img" aria-label="Line chart of the share of shipments arriving within the target days at sea, by month.">
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={transit} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('% within target', 'y', colors.muted)} />
                <ReferenceLine y={e04.target_pct} stroke={colors.muted} strokeDasharray="3 3" />
                <Tooltip {...tooltipStyle} formatter={rateTooltip} />
                <Line type="monotone" dataKey="rate_pct" stroke={CHART_SEQUENCE[1]}
                  strokeWidth={2} dot={thinDot(CHART_SEQUENCE[1])} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 6a — where the days actually go */}
      <ChartCard wide title="Where the shipping cycle goes"
        help={{
          what: 'The average cycle split into its three legs, so the one worth attacking is visible.',
          how: 'Mean days per leg over the shipments carrying all four dates — the three add to the cycle mean exactly, which is only true over that common population.',
          differs: 'Two thirds of the journey is time at sea, which nobody here controls. The leg this team owns outright is the first one.',
          basis: legs === null ? 'No shipment carries all four dates in this window.'
            : `${count(legs.basis.measurable)} shipment(s) carrying all four dates.`,
        }}>
        {legs === null ? <Empty /> : (
          <div role="img" aria-label="Bar chart of the average days spent in each leg of the shipping cycle.">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart layout="vertical"
                data={legs.rows.map((r) => ({ ...r, label: r.leg }))}
                margin={{ top: 5, right: 40, left: 96, bottom: 18 }}>
                <CartesianGrid horizontal={false} stroke={colors.line} />
                <XAxis type="number" tick={{ fill: colors.muted, fontSize: 12 }}
                  tickLine={false} label={axisLabel('Mean days', 'x', colors.muted)} />
                <YAxis type="category" dataKey="label" width={92}
                  tick={{ fill: colors.muted, fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip {...tooltipStyle}
                  formatter={(v: unknown, _n: unknown, p: unknown) => {
                    const row = (p as { payload?: { share_pct?: number | null } })?.payload
                    return [`${days(Number(v))} days · ${pct(row?.share_pct ?? null)} of the cycle`, '']
                  }} />
                <Bar dataKey="mean_days" radius={[0, 4, 4, 0]}>
                  {legs.rows.map((r, i) => (
                    <Cell key={r.leg} fill={CHART_SEQUENCE[i % CHART_SEQUENCE.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 6b — the roll-up over time */}
      <ChartCard wide title={`Share completing within ${count(e06.target_days)} days, by month`}
        help={{
          what: 'The whole journey, month by month.',
          how: `Actual arrival minus HUB arrival, counted as a pass at ${count(e06.target_days)} days or under, per month of sailing.`,
          differs: `Read it with the sea-leg chart: the two move together whenever the carrier is the cause, and apart whenever it is not. The dashed line is the ${pct(e06.target_pct)} bar.`,
          basis: chartBasis(cycle, e06, 'delivered shipment(s)'),
        }}>
        {cycle.length === 0 ? <Empty /> : (
          <div role="img" aria-label="Line chart of the share of shipments completing the shipping cycle within the target days, by month.">
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={cycle} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('% within target', 'y', colors.muted)} />
                <ReferenceLine y={e06.target_pct} stroke={colors.muted} strokeDasharray="3 3" />
                <Tooltip {...tooltipStyle} formatter={rateTooltip} />
                <Line type="monotone" dataKey="rate_pct" stroke={BRAND}
                  strokeWidth={2} dot={thinDot(BRAND)} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 9 — the denominator */}
      <ChartCard wide title="Shipments sailed per month"
        help={{
          what: 'The volume every rate on this tab is measured over.',
          how: 'Counted by month of ETD Karachi. Tonnes and packages ride in the tooltip.',
          differs: 'No target line is drawn: the business governs volume against a shipping-plan forecast this system does not hold, so the chart reports and does not judge.',
          basis: `${count(e09.sailings)} sailing(s) over ${count(e09.months)} month(s).`,
        }}>
        {volume.length === 0 ? <Empty /> : (
          <div role="img" aria-label="Bar chart of the number of shipments sailed in each month.">
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={volume} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('Shipments', 'y', colors.muted)} />
                <Tooltip {...tooltipStyle}
                  formatter={(v: unknown, _n: unknown, p: unknown) => {
                    const row = (p as { payload?: { tonnes?: number; packages?: number } })?.payload
                    return [
                      `${count(Number(v))} shipments · ${count(row?.tonnes ?? 0)} t · ${count(row?.packages ?? 0)} pkgs`,
                      '',
                    ]
                  }} />
                <Bar dataKey="shipments" fill={CHART_SEQUENCE[0]} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>
    </section>
  )
}
