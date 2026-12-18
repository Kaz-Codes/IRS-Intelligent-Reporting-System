import {
  Boxes, CalendarClock, ClipboardList, Coins,
  Hammer, PackageCheck, Scale, Warehouse,
} from 'lucide-react'
import { KpiCard } from '@/components/KpiCard'
import { Insight } from '@/features/kpis/Insight'
import { count, money, pct } from '@/lib/kpiFormat'
import type { PackingBlock } from '@/lib/api/kpisLogistics'
import { basisLine, TileWithBands } from '../shared'
import { PackingCharts } from './PackingCharts'

const UNIT_NOTE =
  'Every figure on this tab counts packing lines, which carry no movement type — '
  + 'the flow picker belongs to Transport and is not shown here.'

export function PackingTab({ data }: { data: PackingBlock }) {
  const p01 = data.p01_rfd_adherence
  const p02 = data.p02_material_readiness
  const p04 = data.p04_on_time_packing
  const p05 = data.p05_backlog
  const p06 = data.p06_throughput
  const p07 = data.p07_tare_ratio
  const p08 = data.p08_pack_to_gate
  const p09 = data.p09_cost_per_package

  return (
    <div className="flex flex-col gap-6">
      <p className="text-xs text-muted">{UNIT_NOTE}</p>

      <section aria-label="Packing KPIs"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">

        {/* 1 — the trigger for everything downstream */}
        <TileWithBands bands={p01.bands}>
          <KpiCard icon={CalendarClock} label="RFD schedule adherence"
            value={pct(p01.on_time_pct)}
            target={{ label: p01.target_kind, value: pct(p01.target_pct) }}
            health={p01.health}
            valueAside={p01.measured ? (
              <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                <span className="text-[var(--color-healthy)]">{count(p01.on_time)} on time</span>
                <span className="text-[var(--color-risk)]">{count(p01.late)} slipped</span>
              </span>
            ) : undefined}
            sub={basisLine(p01.basis)}
            help={{
              what: 'Lines that reached Ready-for-Dispatch on or before the first date promised. It is the trigger for every packing KPI that follows, which is why the framework numbers it first.',
              how: 'Actual RFD on or before First RFD, over lines carrying both dates.',
              differs: `This asks whether the RFD COMMITMENT was kept. On-Time Packing asks whether PACKING then kept up with it — a line can pass one and fail the other.${p01.median_overrun_days === null ? '' : ` A slipped line slips by ${count(p01.median_overrun_days)} days at the median.`}`,
              basis: basisLine(p01.basis),
            }} />
        </TileWithBands>

        {/* 2 */}
        <TileWithBands bands={p02.bands}>
          <KpiCard icon={Hammer} label="Packing material readiness"
            value={pct(p02.on_time_pct)}
            target={{ label: p02.target_kind, value: pct(p02.target_pct) }}
            health={p02.health}
            sub={basisLine(p02.basis)}
            help={{
              what: 'Crates, skids and blocks manufactured by their target date — the sheet sets that target at Actual RFD minus five days.',
              how: 'Actual packing-material date on or before its target, over lines carrying both.',
              differs: p02.note,
              basis: basisLine(p02.basis),
            }} />
        </TileWithBands>

        {/* 4 — the one the dashboard used to measure the other way */}
        <TileWithBands bands={p04.bands}>
          <KpiCard icon={PackageCheck} label="On-time packing"
            value={pct(p04.on_time_pct)}
            target={{ label: p04.target_kind, value: pct(p04.target_pct) }}
            health={p04.health}
            valueAside={p04.measured ? (
              <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                <span className="text-[var(--color-healthy)]">{count(p04.on_time)} on time</span>
                <span className="text-[var(--color-risk)]">{count(p04.late)} delayed</span>
              </span>
            ) : undefined}
            sub={basisLine(p04.basis)}
            help={{
              what: 'Lines packed on or before their target packing date, which the sheet sets at Actual RFD plus one day.',
              how: 'Packing date on or before target packing date, over lines carrying both. The Packing dashboard reads this same rule, so the two screens cannot disagree.',
              differs: `Measured against the TARGET packing date, not the first RFD. ${count(p04.packed_on_rfd_day)} line(s) record a packing date equal to their Actual RFD date, which suggests RFD is sometimes keyed as the packing date — where that happens this KPI measures itself.`,
              basis: basisLine(p04.basis),
            }} />
        </TileWithBands>

        {/* 5 — judged against zero */}
        <TileWithBands bands={p05.bands}>
          <KpiCard icon={ClipboardList} label="Packing backlog"
            value={pct(p05.within_pct)}
            target={{ label: p05.target_kind, value: pct(p05.target_pct) }}
            health={p05.health}
            valueAside={(
              <span className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold">
                <span className="text-ink">{count(p05.open)} open</span>
                <span className={p05.overdue ? 'text-[var(--color-risk)]' : 'text-[var(--color-healthy)]'}>
                  {count(p05.overdue)} more than {p05.grace_days} days late
                </span>
              </span>
            )}
            sub={`${count(p05.scheduled)} of the open lines carry a target date · ${count(p05.without_rfd)} carry no Actual RFD`}
            help={{
              what: `The share of open lines that are NOT more than ${p05.grace_days} days past their target packing date. ${p05.open} lines are open in total.`,
              how: `Open lines within the ${p05.grace_days}-day grace period, over all open lines. Counted NOW rather than over the period — an unpacked line has no packing date to window on, so a window would hide every line this exists to show. The standard is none-at-all late, which is a floor of 100%.`,
              differs: p05.note,
              basis: basisLine(p05.basis),
            }} />
        </TileWithBands>

        {/* 6 — no target, deliberately */}
        <TileWithBands bands={p06.bands}>
          <KpiCard icon={Boxes} label="Packing throughput (monthly avg)"
            value={p06.avg_packages === null ? '—' : `${count(p06.avg_packages)} pkgs`}
            sub={basisLine(p06.basis)}
            valueAside={p06.months ? (
              <span className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold text-muted">
                <span>{count(p06.avg_tonnes)} t</span>
                <span>{count(p06.avg_lines)} lines</span>
                <span className="text-xs font-normal">per month</span>
              </span>
            ) : undefined}
            help={{
              what: 'What the packing section puts out in a month — packages, tonnes and lines.',
              how: `Averaged over the ${count(p06.months)} month(s) in this window that carry a packed line.`,
              differs: p06.note,
              basis: basisLine(p06.basis),
            }} />
        </TileWithBands>

        {/* 7 — judged against zero, and counted per LINE */}
        <TileWithBands bands={p07.bands}>
          <KpiCard icon={Scale} label="Packaging tare ratio"
            value={pct(p07.within_pct)}
            target={{ label: p07.target_kind, value: pct(p07.target_pct) }}
            health={p07.health}
            valueAside={p07.measured ? (
              <span className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold">
                <span className="text-ink">{pct(p07.tare_pct)} overall tare</span>
                <span className={p07.over_threshold ? 'text-[var(--color-risk)]' : 'text-[var(--color-healthy)]'}>
                  {count(p07.over_threshold)} over {pct(p07.threshold_pct)}
                </span>
                <span className="text-muted">median line {pct(p07.median_line_pct)}</span>
              </span>
            ) : undefined}
            sub={basisLine(p07.basis)}
            help={{
              what: `The share of packing lines whose tare sits inside the ${pct(p07.threshold_pct)} threshold. Packing material as a share of shipped weight drives freight cost on every export shipment and timber usage per package; the overall ratio is ${pct(p07.tare_pct)}.`,
              how: 'Gross minus net over gross, summed across packing lines carrying both weights. Counted per LINE, not per batch — one batch can hold boxed and bare items together, and averaging them first hides the line that needs a design review.',
              differs: p07.note,
              basis: basisLine(p07.basis),
            }} />
        </TileWithBands>

        {/* The last two share the final row */}
        <div className="grid grid-cols-1 gap-4 sm:col-span-2 sm:grid-cols-2 xl:col-span-3">
          {/* 8 */}
          <TileWithBands bands={p08.bands}>
            <KpiCard icon={Warehouse} label={`Pack-to-gate-out ≤ ${p08.target_days} days`}
              value={pct(p08.within_pct)}
              target={{ label: p08.target_kind, value: pct(p08.target_pct) }}
              health={p08.health}
              valueAside={p08.measured ? (
                <span className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold">
                  <span className="text-[var(--color-healthy)]">{count(p08.within)} within</span>
                  <span className="text-[var(--color-risk)]">{count(p08.late)} waited longer</span>
                  <span className="text-muted">median {count(p08.median_days)} d</span>
                </span>
              ) : undefined}
              sub={`${basisLine(p08.basis)}${p08.p90_days === null ? '' : ` · 1 in 10 waited ${count(p08.p90_days)} days or more`}`}
              help={{
                what: 'How long a packed consignment sits in the yard before it leaves. It separates packing performance from dispatch and shipping-line delays.',
                how: `Gate-out minus packing date, counted as on time at ${p08.target_days} days or fewer.`,
                differs: p08.note ?? 'A negative dwell would mean goods left before they were packed; such lines are excluded rather than counted as fast dispatches.',
                basis: basisLine(p08.basis),
              }} />
          </TileWithBands>

          {/* 9 — the one that knowingly disagrees with the deck */}
          <TileWithBands bands={p09.bands}>
            <KpiCard icon={Coins} label="Packing cost coverage"
              value={pct(p09.costed_pct)}
              target={{ label: p09.target_kind, value: pct(p09.target_pct) }}
              health={p09.health}
              valueAside={(
                <span className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold">
                  {p09.cost_per_package === null ? null : (
                    <span className="text-ink">{money(p09.cost_per_package)} / package</span>
                  )}
                  {p09.variance_pct === null ? null : (
                    <span className="text-muted">
                      {p09.variance_pct > 0 ? '+' : ''}{pct(p09.variance_pct)} vs budget
                    </span>
                  )}
                </span>
              )}
              sub={`${basisLine(p09.basis)} · variance over ${count(p09.variance_basis.measurable)} batch(es) carrying both figures`}
              help={{
                what: 'How much of the book carries an actual packing cost, what a package costs to pack, and how far that lands from the budgeted figure.',
                how: `Cost per package is total actual cost over the packages on costed batches. Variance is actual against budget, over the ${count(p09.variance_basis.measurable)} batch(es) carrying both — too few to read as a figure about packing spend as a whole.`,
                differs: p09.note,
                basis: basisLine(p09.basis),
              }} />
          </TileWithBands>
        </div>
      </section>

      <PackingCharts data={data} />

      {data.insights.length > 0 && (
        <section aria-label="Insights" className="rounded-xl border border-line bg-surface p-4">
          <h2 className="text-sm font-semibold text-ink">What the figures say</h2>
          {data.insights.map((text) => <Insight key={text} text={text} />)}
        </section>
      )}
    </div>
  )
}
