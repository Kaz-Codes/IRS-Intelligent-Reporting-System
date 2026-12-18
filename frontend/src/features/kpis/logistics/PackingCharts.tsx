import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { RankedBar } from '@/components/charts/RankedBar'
import { axisLabel, tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { BRAND, GOLD } from '@/theme/tokens'
import { count, money, pct } from '@/lib/kpiFormat'
import type { PackingBlock } from '@/lib/api/kpisLogistics'
import { ChartCard, Empty, monthLabel } from '../shared'


export function PackingCharts({ data }: { data: PackingBlock }) {
  const { colors } = useTheme()
  const p01 = data.p01_rfd_adherence
  const p04 = data.p04_on_time_packing
  const p05 = data.p05_backlog
  const p06 = data.p06_throughput
  const p07 = data.p07_tare_ratio
  const p08 = data.p08_pack_to_gate
  const p09 = data.p09_cost_per_package

  const slip = p01.slip_buckets.map((b) => ({ label: b.bucket, lines: b.lines }))
  const tare = p07.buckets.map((b) => ({ label: b.bucket, lines: b.lines }))
  const statuses = p05.by_status.map((s) => ({ label: s.status, lines: s.lines }))
  const months = p06.by_month.map((m) => ({ ...m, label: monthLabel(m.month) }))
  const onTime = p04.by_month.map((m) => ({ ...m, label: monthLabel(m.month) }))
  const dwell = p08.by_month.map((m) => ({ ...m, label: monthLabel(m.month) }))
  const costs = p09.by_month
    .filter((m) => m.cost_per_package !== null)
    .map((m) => ({ ...m, label: monthLabel(m.month) }))

  return (
    <section aria-label="Packing KPI breakdowns"
      className="grid grid-cols-1 gap-4 xl:grid-cols-2">

      {/* 1 — the shape of the slippage */}
      <ChartCard title="Slipped RFD lines by days late"
        help={{
          what: 'How far behind the lines that missed their first RFD date actually were.',
          how: 'Actual RFD minus First RFD, bucketed, over lines that slipped at all. Lines released on or before the promised date are not plotted — they are the headline.',
          differs: 'A rate says how many slipped; this says by how much. A week late and two months late are not the same miss.',
          basis: `${count(p01.late)} slipped line(s) of ${count(p01.measured)} measured.`,
        }}>
        {p01.late === 0 ? <Empty text="No line slipped its first RFD date in this window." /> : (
          <div role="img" aria-label="Bar chart of slipped RFD lines grouped by how many days late they were.">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={slip} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }}
                  tickLine={false} label={axisLabel('Days late', 'x', colors.muted)} />
                <YAxis allowDecimals={false} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('Lines', 'y', colors.muted)} />
                <Tooltip {...tooltipStyle}
                  formatter={(v: unknown) => [`${count(Number(v))} lines`, '']} />
                <Bar dataKey="lines" fill={GOLD} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 4 — the recovery a single percentage hides */}
      <ChartCard title="On-time packing by month"
        help={{
          what: 'How the on-time packing rate moved through the book.',
          how: 'Lines packed on or before their target packing date, per month of the packing date. The line count behind each point is in the tooltip — a thin month moves further on one late line.',
          differs: `A month with no packed line is a gap in the line, not a zero — the point is left out rather than drawn at zero. The reference line is the ${pct(p04.target_pct)} target.`,
          basis: `${count(onTime.length)} month(s) with a measured line.`,
        }}>
        {onTime.length === 0 ? <Empty /> : (
          <div role="img" aria-label="Line chart of the on-time packing rate by month, against its target.">
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={onTime} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('% on time', 'y', colors.muted)} />
                <ReferenceLine y={p04.target_pct} stroke={colors.muted} strokeDasharray="3 3" />
                <Tooltip {...tooltipStyle}
                  formatter={(v: unknown, _n: unknown, p: unknown) => {
                    const row = (p as { payload?: { measured?: number } })?.payload
                    return [`${pct(Number(v))} of ${count(row?.measured ?? 0)} lines`, '']
                  }} />
                <Line type="monotone" dataKey="on_time_pct" stroke={BRAND}
                  strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 8 — the figure that actually moved */}
      <ChartCard title="Share gated out within 3 days, by month"
        help={{
          what: 'How quickly packed goods left the yard, quarter by quarter.',
          how: 'Gate-out within three days of packing, per month of the packing date. Lines whose gate-out precedes their packing date are excluded as date faults. The line count behind each point is in the tooltip.',
          differs: `Packing can be on time while this falls — they measure different stages. A month with no measurable line is a gap, not a zero. The reference line is the ${pct(p08.target_pct)} target.`,
          basis: `${count(dwell.length)} month(s) with a measured line.`,
        }}>
        {dwell.length === 0 ? <Empty /> : (
          <div role="img" aria-label="Line chart of the share of packed lines gated out within three days, by month.">
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={dwell} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('% within 3 days', 'y', colors.muted)} />
                <ReferenceLine y={p08.target_pct} stroke={colors.muted} strokeDasharray="3 3" />
                <Tooltip {...tooltipStyle}
                  formatter={(v: unknown, _n: unknown, p: unknown) => {
                    const row = (p as { payload?: { measured?: number } })?.payload
                    return [`${pct(Number(v))} of ${count(row?.measured ?? 0)} lines`, '']
                  }} />
                <Line type="monotone" dataKey="within_pct" stroke={BRAND}
                  strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 7 — the tail the average hides */}
      <ChartCard title="Packing lines by tare ratio"
        footnote={p07.negative
          ? `${count(p07.negative)} line(s) record a net weight above gross and sit in the lowest bucket; that is a weighing fault, not a tare.`
          : undefined}
        help={{
          what: 'How packing material is distributed across lines, rather than averaged into one figure.',
          how: 'Gross minus net over gross, per packing line, bucketed.',
          differs: `The overall ratio is ${pct(p07.tare_pct)} but the median line is ${pct(p07.median_line_pct)} — heavy lines pull the total down, which is exactly why the tail needs its own view.`,
          basis: `${count(p07.measured)} line(s) carrying both weights.`,
        }}>
        {p07.measured === 0 ? <Empty /> : (
          <div role="img" aria-label="Bar chart of packing lines grouped by their tare ratio.">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={tare} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }}
                  tickLine={false} label={axisLabel('Tare ratio', 'x', colors.muted)} />
                <YAxis allowDecimals={false} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('Lines', 'y', colors.muted)} />
                <Tooltip {...tooltipStyle}
                  formatter={(v: unknown) => [`${count(Number(v))} lines`, '']} />
                <Bar dataKey="lines" fill={GOLD} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 6 — capacity */}
      <ChartCard title="Packages packed per month"
        help={{
          what: 'What left the packing section each month.',
          how: 'Packages summed by the packing date of the line that holds them. Tonnes ride in the tooltip.',
          differs: 'No target line is drawn: the framework governs throughput against a monthly packing plan, which this system does not hold.',
          basis: `${count(months.length)} month(s) with a packed line.`,
        }}>
        {months.length === 0 ? <Empty /> : (
          <div role="img" aria-label="Bar chart of packages packed per month.">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={months} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fill: colors.muted, fontSize: 12 }}
                  axisLine={false} tickLine={false}
                  label={axisLabel('Packages', 'y', colors.muted)} />
                <Tooltip {...tooltipStyle}
                  formatter={(v: unknown, _n: unknown, p: unknown) => {
                    const row = (p as { payload?: { tonnes?: number; lines?: number } })?.payload
                    return [`${count(Number(v))} packages · ${count(row?.tonnes ?? 0)} t · ${count(row?.lines ?? 0)} lines`, '']
                  }} />
                <Bar dataKey="packages" fill={GOLD} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* 5 — what the backlog is made of */}
      <ChartCard title="Open lines by packing status"
        help={{
          what: 'What the unpacked backlog is actually waiting on.',
          how: 'Lines whose packing status is anything but Packed, grouped by that status. Counted now rather than over the period.',
          differs: 'A line with no status recorded is shown as "Not stated" rather than folded into a stage it may not have reached.',
          basis: `${count(p05.open)} open line(s).`,
        }}>
        {statuses.length === 0 ? <Empty text="Nothing is open — every line is packed." /> : (
          <div role="img" aria-label="Ranked bar chart of open packing lines by their status.">
            <RankedBar data={statuses} category="label" value="lines"
              unit="Lines" countNoun="line"
              height={Math.max(200, statuses.length * 40)} />
          </div>
        )}
      </ChartCard>

      {/* 9 — standing in for the deck's wood-cost chart */}
      <ChartCard title="Packing cost per package by month"
        footnote="The framework charts 2024 wood cost per package by segment, which needs the Wooden Material Report sheet; no loader reads it. This answers the same question from the costs we hold."
        help={{
          what: 'What it cost to pack a package, month by month.',
          how: 'Actual packing cost divided by the packages on costed batches, by packing month. A month with no costed batch is absent rather than zero.',
          differs: 'Only batches carrying an actual cost are plotted, so this is a rate over the costed part of the book, not over all of it.',
          basis: basisLineOf(p09.costed, p09.basis.population),
        }}>
        {costs.length === 0 ? <Empty text="No costed batch carries a packing date in this window." /> : (
          <div role="img" aria-label="Line chart of packing cost per package by month.">
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={costs} margin={{ top: 5, right: 16, left: 0, bottom: 18 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                <YAxis tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false}
                  tickLine={false} label={axisLabel('PKR / package', 'y', colors.muted)} />
                <Tooltip {...tooltipStyle}
                  formatter={(v: unknown, _n: unknown, p: unknown) => {
                    const row = (p as { payload?: { packages?: number } })?.payload
                    return [`${money(Number(v))} over ${count(row?.packages ?? 0)} packages`, '']
                  }} />
                <Line type="monotone" dataKey="cost_per_package" stroke={BRAND}
                  strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>
    </section>
  )
}


function basisLineOf(costed: number, population: number): string {
  return `${count(costed)} of ${count(population)} batches carry an actual packing cost.`
}
