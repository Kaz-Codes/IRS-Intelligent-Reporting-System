import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { RankedBar } from '@/components/charts/RankedBar'
import { ChartCard, Empty, monthLabel } from '../shared'
import { axisLabel, tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { BRAND, GOLD } from '@/theme/tokens'
import { count, money, pct } from '@/lib/kpiFormat'
import type { TransportBlock } from '@/lib/api/kpisLogistics'

export function TransportCharts({ data }: { data: TransportBlock }) {
  const { colors } = useTheme()
  const t01 = data.t01_cost_per_kg
  const t02 = data.t02_savings
  const t04 = data.t04_concentration
  const t07 = data.t07_placement
  const t12 = data.t12_bill_compliance
  const t14 = data.t14_payment_cycle

  const vehicleRows = t01.by_vehicle_type.map((r) => ({
    label: r.vehicle_type, perKg: r.per_kg, trips: r.trips,
  }))
  const excluded = t01.vehicle_types_excluded
  const carriers = (t04.overall?.top_rows ?? []).map((r) => ({
    label: r.name, share: r.share ?? 0, freightShare: r.freight_share,
  }))
  const months = t02.by_month.map((m) => ({ ...m, label: monthLabel(m.month) }))
  const buckets = t07.distribution
  const payBuckets = t14.distribution ?? []

  return (
    <section aria-label="Transport KPI breakdowns"
      className="grid grid-cols-1 gap-4 xl:grid-cols-2">

      {/* T01 — which trucks make a flow dear */}
      <ChartCard title="Freight cost per kg by vehicle type"
        footnote={excluded.types > 0
          ? `${count(excluded.types)} vehicle types (${count(excluded.trips)} trips) are not shown: fewer than ${excluded.min_trips} trips each, where a per-kg rate is arithmetic on one or two rows rather than a fact about the type.`
          : undefined}
        help={{
          what: 'What a kilogram costs to move on each kind of truck. The flow-level rate says a lane is expensive; this says which vehicles make it so.',
          how: `Actual freight over gross weight, pooled per vehicle type, dearest first. Types with fewer than ${excluded.min_trips} trips are excluded and counted below the chart — without that the dearest "type" was a single trip, ranked above one with 40 behind it.`,
          basis: `${count(vehicleRows.length)} vehicle types shown.`,
        }}>
        {vehicleRows.length === 0 ? <Empty /> : (
          <div role="img" aria-label="Ranked bar chart of freight cost per kg by vehicle type, dearest first.">
            <RankedBar data={vehicleRows} category="label" value="perKg"
              unit="PKR / kg" countNoun="trip" valueKey="trips" invertColor
              height={Math.max(220, vehicleRows.length * 34)} />
          </div>
        )}
      </ChartCard>

      {/* T04 — concentration */}
      <ChartCard title="Share of vehicles by transporter"
        help={{
          what: 'How the flow’s vehicles are spread across transporters. One transporter supplying most of them weakens rate negotiation and leaves no backup capacity.',
          how: 'Each transporter’s vehicles as a share of the flow’s total, largest first. Counted in VEHICLES rather than rupees: freight moves with lane length and vehicle type as much as with dependence. Spelling variants are merged by the loader, so one transporter is not split into two bars.',
          differs: 'Vehicles here are DEPLOYMENTS — vehicle records on trips — not distinct registrations. The two diverge sharply on intra, where one transporter runs 1,054 of 1,141 deployments on just 50 of the 93 trucks ever used. Hovering a bar also gives that transporter’s share of the flow’s FREIGHT, which is a different figure: outbound’s largest is 51.2% of the vehicles against 39.3% of the money.',
          basis: t04.overall
            ? `${count(t04.overall.transporters)} transporters, ${count(t04.overall.total)} vehicles.`
            : 'No vehicle attributed to a named transporter in this window.',
        }}>
        {carriers.length === 0 ? <Empty /> : (
          <div role="img" aria-label="Ranked bar chart of each transporter's share of the flow's vehicles.">
            <RankedBar data={carriers} category="label" value="share"
              unit="% of vehicles" valueKey="freightShare"
              percentPair={{ value: 'of vehicles', other: 'of freight' }}
              height={Math.max(220, carriers.length * 34)} />
          </div>
        )}
      </ChartCard>

      {/* T02 — the swing a single percentage hides */}
      <ChartCard title="Savings vs quoted freight by month"
        help={{
          what: 'How the saving against quoted freight moved through the year. A single annual figure reports a healthy year over a deteriorating one.',
          how: 'Quoted minus actual over quoted, per month of execution, on trips whose quote and cost cover the same consignments — for the movement type selected above.',
          differs: 'A month with no comparable trip is a gap in the line, not a zero. The target is judged over the whole window rather than month by month, so no target line is drawn here.',
          basis: `${count(months.length)} months with comparable trips.`,
        }}>
        {months.length === 0 ? <Empty /> : (
          <div role="img" aria-label="Line chart of savings percentage by month for the selected movement type. A month with no comparable trips is a gap in the line.">
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={months} margin={{ top: 10, right: 20, left: 12, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                <YAxis tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false}
                  label={axisLabel('Saved %', 'y', colors.muted)} />
                {/* Zero is where a saving becomes an overrun — the line
                    crossing it is the event, so the axis says where it is. */}
                <ReferenceLine y={0} stroke={colors.muted} strokeDasharray="3 3" />
                {/* The trip count rides in the tooltip because the end
                    months are thin — outbound is a single trip in July and
                    in August, and a point drawn from one row does not mean
                    what one drawn from 30 does. */}
                <Tooltip {...tooltipStyle} formatter={(v, _n, p) => {
                  const row = p.payload as { trips: number }
                  return [
                    v === null || v === undefined
                      ? '—'
                      : `${pct(Number(v))} over ${count(row.trips)} trips`,
                    'Saved vs quoted',
                  ]
                }} />
                <Line type="monotone" dataKey="saved_pct" stroke={BRAND}
                  strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
            {/* No legend: one series, and the flow it belongs to is the one
                selected at the top of the page. A two-colour key would name
                a second line that is not drawn. */}
          </div>
        )}
      </ChartCard>

      {/* T07 — the tail, not just the rate */}
      {/* THE SUBJECT IS THE TRIP, as it is everywhere a user reads in this
          module. The bars count TRIPS — one per trip that records both
          dates — and the title said "trucks", which named a different unit
          from the one being counted. */}
      <ChartCard title="How long trips waited for a truck"
        footnote={t07.negative > 0
          ? `${count(t07.negative)} trips show execution before their own dispatch note and are not charted — a date-entry fault, not a fast placement.`
          : undefined}
        help={{
          what: 'How long after the dispatch note a trip actually ran. The headline rate says how often placement was quick; this says how bad it gets when it is not.',
          how: 'Execution date minus dispatch note date, bucketed. Trips executed before their own dispatch note are excluded and counted below the chart.',
          basis: `${count(t07.measured)} of ${count(t07.basis.population)} trips record both dates.`,
        }}>
        {t07.measured === 0 ? <Empty /> : (
          <div role="img" aria-label="Bar chart of trips by how many days passed between the dispatch note and execution.">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={buckets} margin={{ top: 10, right: 20, left: 12, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                {/* WHOLE TRIPS ONLY. Left to itself Recharts divides a
                    small range into fractional ticks — 0, 0.5, 1 — and
                    half a trip is not a thing that happened. */}
                <YAxis allowDecimals={false}
                  tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false}
                  label={axisLabel('Trips', 'y', colors.muted)} />
                <Tooltip {...tooltipStyle} formatter={(v, _n, p) => {
                  const row = p.payload as (typeof buckets)[number]
                  return [`${count(Number(v))} trips (${pct(row.pct)})`, row.label]
                }} />
                <Bar dataKey="trips" fill={GOLD} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* T12 — the decline, which is the whole narrative */}
      {(t12.by_month?.length ?? 0) > 0 && (
        <ChartCard title="Bilty / bill compliance by month"
          help={{
            what: 'Whether the billing paperwork was completed, month by month. The annual figure reports a healthy year over a deteriorating one.',
            how: 'Bilty marked done over delivered, IRS-paid trips, by month of execution. A blank counts as not done.',
            differs: 'A recent month reads low partly because its billing cycle is still running — that is lag, not necessarily failure. The dashed line is the 98% target.',
            basis: `${count(t12.measured)} eligible trips across ${count(t12.by_month?.length ?? 0)} months.`,
          }}>
          <div role="img" aria-label="Line chart of bilty compliance percentage by month, against the 98% target.">
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={(t12.by_month ?? []).map((m) => ({ ...m, label: monthLabel(m.month) }))}
                margin={{ top: 10, right: 20, left: 12, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false}
                  label={axisLabel('Compliance %', 'y', colors.muted)} />
                <ReferenceLine y={98} stroke={colors.muted} strokeDasharray="3 3" />
                <Tooltip {...tooltipStyle} formatter={(v, _n, p) => {
                  const row = p.payload as { done: number; trips: number }
                  return [`${pct(Number(v))} — ${count(row.done)} of ${count(row.trips)}`, 'Compliance']
                }} />
                <Line type="monotone" dataKey="done_pct" stroke={BRAND} strokeWidth={2}
                  dot={{ r: 3 }} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      )}

      {/* T14 - the shape the rate and the median both hide. Slide 18's own
          chart, same five buckets, so the two read side by side. */}
      {payBuckets.length > 0 && (
        <ChartCard title="Days from bill submission to payment"
          help={{
            what: 'How long the business took to pay each haulage bill once it was asked. The headline says how often payment was inside 30 days; this says how late it gets when it is not.',
            how: 'Payment date minus bill submission, bucketed over the bills carrying both dates. A bill with no submission date has no clock to start and is not charted.',
            differs: 'The tile reads 66.7% and a median of 18.5 days, which both sound like a near miss. The bars show the largest single group is 31-60 days - the failures are not bills drifting a few days over.',
            basis: `${count(t14.measured)} of ${count(t14.bills ?? 0)} bills record both dates.`,
          }}>
          <div role="img" aria-label="Bar chart of haulage bills by how many days passed between bill submission and payment.">
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={payBuckets} margin={{ top: 10, right: 20, left: 12, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
                <YAxis tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false}
                  label={axisLabel('Bills', 'y', colors.muted)} />
                {/* The VALUE rides in the tooltip, not a second axis: "Rs 22m
                    settled 31-60 days late" is the sentence that lands, and a
                    second series would make the bar heights ambiguous. */}
                <Tooltip {...tooltipStyle} formatter={(v, _n, p) => {
                  const row = p.payload as (typeof payBuckets)[number]
                  return [`${count(Number(v))} bills (${pct(row.pct)}) - ${money(row.value)}`,
                          `${row.label} days`]
                }} />
                <Bar dataKey="bills" fill={GOLD} radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      )}
    </section>
  )
}
