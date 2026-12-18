import {
  Anchor, CalendarClock, Clock, FileCheck2, Gauge,
  Ship, Truck, Warehouse,
} from 'lucide-react'
import type { ReactNode } from 'react'
import { KpiCard } from '@/components/KpiCard'
import { Insight } from '@/features/kpis/Insight'
import { count, days, pct } from '@/lib/kpiFormat'
import type { ShipmentsBlock } from '@/lib/api/kpisLogistics'
import { basisLine, TileWithBands } from '../shared'
import { ShipmentsCharts } from './ShipmentsCharts'

export function ShipmentsTab({ data }: { data: ShipmentsBlock }) {
  const e01 = data.e01_hub_dwell
  const e02 = data.e02_cutoff
  const e03 = data.e03_port_in_to_sail
  const e08 = data.e08_docs_lead
  const e04 = data.e04_transit
  const e05 = data.e05_arrival_adherence
  const e06 = data.e06_cycle
  const e09 = data.e09_throughput


  const rateTarget = (k: { target_pct: number; target_kind: string }) =>
    ({ label: k.target_kind, value: pct(k.target_pct) })


  const spread = (
    k: { measured: number; mean_days: number | null },
    extra?: ReactNode,
  ) => (k.measured ? (
    <span className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold">
      <span className="text-muted">mean {days(k.mean_days)} d</span>
      {extra}
    </span>
  ) : undefined)

  return (
    <div className="flex flex-col gap-6">
      <section aria-label="Export shipment KPIs"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-6">

        {/* 1 — the only leg wholly inside this team's control */}
        <TileWithBands className="xl:col-span-2" bands={e01.bands}>
          <KpiCard icon={Warehouse}
            label={`HUB → port dwell within ${count(e01.target_days)} days`}
            value={pct(e01.within_pct)}
            target={rateTarget(e01)}
            health={e01.health}
            valueAside={spread(e01, (
              <span className={e01.over_long ? 'text-[var(--color-risk)]' : 'text-[var(--color-healthy)]'}>
                {count(e01.over_long)} over {count(e01.long_days)} days
              </span>
            ))}
            sub={basisLine(e01.basis)}
            help={{
              what: 'How long packed goods wait in the works yard before being trucked into the terminal. It is the one leg of the shipping cycle wholly inside this team’s control, and about a fifth of the whole journey.',
              how: `Port-in date minus HUB arrival date, over shipments carrying both. The figure judged is the share sitting at ${count(e01.target_days)} days or under — ${count(e01.within)} of ${count(e01.measured)}. A negative dwell is a keying fault and is counted as a miss, not as a pass. The mean is context, and it runs far above a typical wait because the tail is long — it is what the yard-days actually cost.`,
              differs: e01.note,
              basis: basisLine(e01.basis),
            }} />
        </TileWithBands>

        {/* 2 — the same rule the Transport tab's T08 reads */}
        <TileWithBands className="xl:col-span-2" bands={e02.bands}>
          <KpiCard icon={Clock} label="Port cut-off compliance"
            value={pct(e02.on_time_pct)}
            target={{ label: e02.target_kind, value: pct(e02.target_pct) }}
            health={e02.health}
            valueAside={e02.measured ? (
              <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                <span className="text-[var(--color-healthy)]">{count(e02.on_time)} made it</span>
                <span className="text-[var(--color-risk)]">{count(e02.late)} missed</span>
              </span>
            ) : undefined}
            sub={basisLine(e02.basis)}
            help={{
              what: 'Shipments trucked into the terminal on or before the shipping line’s cut-off date. A missed cut-off rolls the container to the next vessel.',
              how: 'Port-in on or before cut-off, over shipments carrying both dates. The target is 100% with no tolerance, so this tile is amber at perfect compliance and can never be green — that is the standard, not a fault.',
              differs: `${count(e02.same_day)} of the ${count(e02.on_time)} compliant shipments gated in on the cut-off date itself — a pass with no margin at all, which the band strip under this tile breaks out. This is the same figure as T08 on the Transport tab, computed once.`,
              basis: basisLine(e02.basis),
            }} />
        </TileWithBands>

        {/* 3 — shared with the shipping agent */}
        <TileWithBands className="xl:col-span-2" bands={e03.bands}>
          <KpiCard icon={Anchor}
            label={`Port-in to sailing within ${count(e03.target_days)} days`}
            value={pct(e03.within_pct)}
            target={rateTarget(e03)}
            health={e03.health}
            valueAside={spread(e03, (
              <span className={e03.over_15 ? 'text-[var(--color-risk)]' : 'text-[var(--color-healthy)]'}>
                {count(e03.over_15)} over 15 days
              </span>
            ))}
            sub={basisLine(e03.basis)}
            help={{
              what: 'Days a container sits at the terminal before its vessel sails. Long waits mean the shipment was committed to a vessel earlier than it needed to be, and are where port storage and detention start accruing.',
              how: `ETD Karachi minus port-in date, over shipments carrying both. The figure judged is the share sailing within ${count(e03.target_days)} days — ${count(e03.within)} of ${count(e03.measured)}. A sailing before its own port-in is a date fault and counts as a miss.`,
              differs: `${e03.note} The monthly rate has fallen steadily over the period, so read the chart below beside the tile.`,
              basis: basisLine(e03.basis),
            }} />
        </TileWithBands>

        {/* 8 — the one documentation step the plan records reliably */}
        <TileWithBands className="xl:col-span-2" bands={e08.bands}>
          <KpiCard icon={FileCheck2} label={`Customs docs ≥ ${count(e08.lead_days)} days clear`}
            value={pct(e08.within_pct)}
            target={{ label: e08.target_kind, value: pct(e08.target_pct) }}
            health={e08.health}
            valueAside={e08.measured ? (
              <span className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold">
                {e08.after_sailing ? (
                  <span className="text-[var(--color-risk)]">{count(e08.after_sailing)} after sailing</span>
                ) : null}
              </span>
            ) : undefined}
            sub={basisLine(e08.basis)}
            help={{
              what: 'How far ahead of sailing the customs clearance documents were completed. A short lead is what turns a vessel delay into a missed sailing.',
              how: `ETD Karachi minus the C.C. Docs date, counted as a pass at ${count(e08.lead_days)} days or more.`,
              differs: e08.note,
              basis: basisLine(e08.basis),
            }} />
        </TileWithBands>

        {/* 4 — the carrier's leg, and two thirds of the cycle */}
        <TileWithBands className="xl:col-span-2" bands={e04.bands}>
          <KpiCard icon={Ship}
            label={`Ocean transit within ${count(e04.target_days)} days`}
            value={pct(e04.within_pct)}
            target={rateTarget(e04)}
            health={e04.health}
            valueAside={spread(e04)}
            sub={basisLine(e04.basis)}
            help={{
              what: 'Days from the vessel sailing at Karachi to arrival at the port of discharge. This is the shipping line’s leg rather than this team’s, and it is two thirds of the whole shipping cycle — it sits here as the context for every other figure.',
              how: `Actual arrival minus ETD Karachi, over delivered shipments carrying both. The figure judged is the share arriving within ${count(e04.target_days)} days — ${count(e04.within)} of ${count(e04.measured)}. The Shipments dashboard reads the same rule, so the two screens cannot disagree.`,
              differs: e04.note,
              basis: basisLine(e04.basis),
            }} />
        </TileWithBands>

        {/* 5 — the customer-facing promise */}
        <TileWithBands className="xl:col-span-2" bands={e05.bands}>
          <KpiCard icon={CalendarClock} label="Arrival schedule adherence"
            value={pct(e05.on_time_pct)}
            target={{ label: e05.target_kind, value: pct(e05.target_pct) }}
            health={e05.health}
            valueAside={e05.measured ? (
              <span className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold">
                <span className="text-[var(--color-healthy)]">{count(e05.on_time)} on time</span>
                <span className="text-[var(--color-risk)]">{count(e05.late)} late</span>
              </span>
            ) : undefined}
            sub={`${basisLine(e05.basis)}${e05.p90_days === null ? '' : ` · the slowest tenth by ${days(e05.p90_days)} days or more`}`}
            help={{
              what: 'Shipments arriving at the port of discharge on or before the date the carrier gave. This is the promise the customer is given, so it is the KPI this team is asked about even where the cause lies with the line.',
              how: 'Actual arrival on or before CRO arrival, over delivered shipments carrying both. The sheet’s own Days Delayed column reproduces this on every row that carries both dates.',
              differs: e05.note,
              basis: basisLine(e05.basis),
            }} />
        </TileWithBands>

        {/* 6 */}
        <TileWithBands className="xl:col-span-3" bands={e06.bands}>
          <KpiCard icon={Gauge}
            label={`Total shipping cycle within ${count(e06.target_days)} days`}
            value={pct(e06.within_pct)}
            target={rateTarget(e06)}
            health={e06.health}
            valueAside={spread(e06, (
              <span className="text-muted">1 in 10 over {days(e06.p90_days)} d</span>
            ))}
            sub={`${basisLine(e06.basis)}${e06.legs === null ? '' : ` · legs add up over ${count(e06.legs.basis.measurable)} shipments carrying all four dates`}`}
            help={{
              what: 'The whole journey in one figure: HUB yard to arrival at the port of discharge.',
              how: `Actual arrival minus HUB arrival. The figure judged is the share completing within ${count(e06.target_days)} days — ${count(e06.within)} of ${count(e06.measured)}. It is the roll-up of dwell, sailing wait and ocean transit, and the three add to it exactly — so a slipping cycle can be explained by naming the leg that moved.`,
              differs: e06.note,
              basis: basisLine(e06.basis),
            }} />
        </TileWithBands>

        {/* 9 — reports, does not judge */}
        <TileWithBands className="xl:col-span-3" bands={e09.bands}>
          <KpiCard icon={Truck} label="Shipment throughput"
            value={count(e09.sailings)}
            valueAside={(
              <span className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold">
                <span className="text-muted">{count(e09.avg_per_month)} per month</span>
                {e09.tonnes === null ? null : (
                  <span className="text-muted">{count(e09.tonnes)} t</span>
                )}
                {e09.packages === null ? null : (
                  <span className="text-muted">{count(e09.packages)} pkgs</span>
                )}
              </span>
            )}
            sub={`${basisLine(e09.basis)} · tonnage over ${count(e09.weight_basis.measurable)} of them`}
            help={{
              what: 'Shipments sailed, with the tonnage and packages behind them. It judges nobody — it is the denominator that makes every rate on this tab readable, since 34% adherence over 6 sailings is a different statement from the same figure over 29.',
              how: `Counted by month of ETD Karachi over ${count(e09.months)} month(s). Tonnage is summed from package gross weights, which not every shipment carries — hence its own basis.`,
              differs: e09.note,
              basis: basisLine(e09.basis),
            }} />
        </TileWithBands>
      </section>

      <ShipmentsCharts data={data} />

      {data.insights.length > 0 && (
        <section aria-label="Insights" className="rounded-xl border border-line bg-surface p-4">
          <h2 className="text-sm font-semibold text-ink">What the figures say</h2>
          {data.insights.map((text) => <Insight key={text} text={text} />)}
        </section>
      )}
    </div>
  )
}
