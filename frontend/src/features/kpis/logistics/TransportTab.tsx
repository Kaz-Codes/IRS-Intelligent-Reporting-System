import {
  AlertTriangle, Anchor, Boxes, CalendarClock, Coins,
  FileCheck2, Truck, Wallet,
} from 'lucide-react'
import { KpiCard } from '@/components/KpiCard'
import { Insight } from '@/features/kpis/Insight'
import { count, money, pct } from '@/lib/kpiFormat'
import type { TransportBlock } from '@/lib/api/kpisLogistics'
import { basisLine, NotMeasured, TileWithBands } from '../shared'
import { TransportCharts } from './TransportCharts'

const NOT_BY_FLOW = 'Counts shipments and bills rather than trips, so the movement filter does not change it'

export function TransportTab({ data }: { data: TransportBlock }) {
  const {
    t01_cost_per_kg: t01, t02_savings: t02, t03_extra_charges: t03,
    t04_concentration: t04,
    t07_placement: t07, t08_cutoff: t08,
    t12_bill_compliance: t12, t14_payment_cycle: t14,
  } = data


  return (
    <div className="flex flex-col gap-6">
      <section aria-label="Trucking KPIs"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">

        {/* T01 — "actual / standard". The standard comes from the server and
            belongs to the SELECTED FLOW; it is null only when the population
            spans more than one, where no standard exists. */}
        <TileWithBands bands={t01.bands}>
          <KpiCard icon={Coins} label="Freight cost per kg"
            value={t01.overall ? `PKR ${t01.overall.per_kg.toFixed(2)}` : '—'}
            target={t01.overall?.target_per_kg == null ? null : {
              label: t01.overall.target_kind,
              value: t01.overall.target_per_kg.toFixed(2),
            }}
            health={t01.overall?.health}
            sub={basisLine(t01.basis)}
            help={{
              what: 'Freight paid for every kilogram moved, for the selected flow.',
              how: 'Actual freight summed over trips, divided by the gross weight of the same trips. A trip with freight but no weight is excluded from both sides rather than inflating the rate.',
              differs: 'Reads “actual / standard”. The standards are the business’s own — PKR 15 inbound, 7.50 outbound, 2 intra — and are per flow because inbound runs about 2.6× outbound per kilogram, so one blended standard could be met by shifting tonnage between flows rather than by controlling cost. The rates in the breakdown below will not average to this figure: each is its own type’s freight over its own weight, while the headline is weighted by kilograms across them all.',
              basis: `${basisLine(t01.basis)}. ${t01.note ?? ''}`,
            }} />
        </TileWithBands>

        {/* T02 */}
        <TileWithBands bands={t02.bands}>
          <KpiCard icon={Wallet} label="Savings vs quoted freight"
            value={pct(t02.overall?.saved_pct ?? null)}
            target={t02.overall?.target_pct == null ? null : {
              label: t02.overall.target_kind, value: pct(t02.overall.target_pct),
            }}
            health={t02.overall?.health}
            valueAside={t02.overall ? (
              <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                <span className="text-[var(--color-healthy)]">{money(t02.overall.saved)} saved</span>
                <span className="text-[var(--color-risk)]">{count(t02.overall.over_quote)} over quote</span>
              </span>
            ) : undefined}
            sub={basisLine(t02.basis)}
            help={{
              what: 'How far actual freight came in below the freight quoted at booking, for the selected flow.',
              how: 'Quoted minus actual, per trip, over trips whose quote and cost cover the same consignments. Reads the same pair as the Logistics dashboard’s Transport tab, so the two cannot disagree.',
              differs: 'Reads “actual / target”, the target being 5% judged over the whole window rather than the framework’s 10% every month — a single weak month is no longer a failure. The framework measures this on INBOUND alone, because outbound’s quoted column is known-unreliable; intra has no quoted column at all, so it reports nothing here.',
              basis: basisLine(t02.basis),
            }} />
        </TileWithBands>

        {/* T04 — THE TRANSPORTER'S NAME IS A CLAIM ABOUT THIS FIGURE, so it
            stays beside it. Every flow has a different largest one, and the
            per-flow list this replaced once put "Dream Line" directly above
            inbound's 43.9%, which is N. Sulehri Goods. With one flow selected
            the headline and the name are both that flow's. */}
        {/* "of", never "/" — this is a part and its whole, and the dotted-bar
            treatment every other tile uses would teach a reader that 136 is
            something being measured against. */}
        <TileWithBands bands={t04.bands}>
          <KpiCard icon={Truck} label="Top transporter by vehicles"
            value={t04.overall
              ? `${count(t04.overall.top_vehicles)} of ${count(t04.overall.total)}`
              : '—'}
            valueAside={t04.overall ? (
              <span className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold">
                <span className="text-ink">{t04.overall.top_name}</span>
                <span className="text-muted">{pct(t04.overall.top_share)} of vehicles</span>
              </span>
            ) : undefined}
            sub={t04.overall
              ? `${count(t04.overall.transporters)} transporters ran this flow`
              : undefined}
            help={{
              what: 'How many of the selected flow’s vehicles came from its largest transporter. High dependence weakens rate negotiation and leaves no backup capacity.',
              how: 'Vehicles on trips, counted per transporter and ranked. Counted in VEHICLES rather than rupees: freight moves with lane length and vehicle type as much as with dependence, so a transporter running short intra shuttles can dominate the yard while barely registering in a freight share. Spelling variants are merged by the loader, so one transporter is not split in two.',
              differs: 'The figure beside the count is the flow’s TOTAL vehicles, not a target — this tile has none, which is why it carries no colour while the others do. The framework’s 60% concentration ceiling was set against the FREIGHT share this replaced, and is not carried over: 60% of the money and 60% of the trucks are not the same bar. The denominator is deployments, not distinct trucks — on intra those differ sharply, 1,054 runs on 50 registrations.',
              basis: basisLine(t04.basis),
            }} />
        </TileWithBands>

        {/* T07 */}
        <TileWithBands bands={t07.bands}>
          <KpiCard icon={CalendarClock} label={`Vehicle placement ≤ ${t07.target_days} day`}
            value={pct(t07.within_pct)}
            target={t07.target_pct == null ? null : {
              label: t07.target_kind, value: pct(t07.target_pct),
            }}
            health={t07.health}
            valueAside={t07.measured ? (
              <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                <span className="text-[var(--color-healthy)]">{count(t07.within)} on time</span>
                <span className="text-[var(--color-risk)]">{count(t07.late)} late</span>
              </span>
            ) : undefined}
            sub={`${basisLine(t07.basis)}${t07.negative ? ` · ${count(t07.negative)} excluded as date faults` : ''}`}
            help={{
              what: 'How quickly a truck is placed and loaded once the dispatch note is issued.',
              how: `Execution date minus dispatch note date, within ${t07.target_days} day. Trips executed BEFORE their own dispatch note are counted separately as date-entry faults, not as fast placements.`,
              differs: 'The target is 95% within a day, and its second condition — none over 3 days — is kept separate rather than folded in: the distribution chart below is where that tail is read. Effectively outbound-only, too: the sheet records a dispatch note on 392 of 521 outbound rows against 1 of 250 inbound.',
              basis: basisLine(t07.basis),
            }} />
        </TileWithBands>

        {/* T08 */}
        <TileWithBands bands={t08.bands}>
          <KpiCard icon={Anchor} label="Port cut-off compliance"
            value={pct(t08.on_time_pct)}
            target={t08.target_pct == null ? null : {
              label: t08.target_kind, value: pct(t08.target_pct),
            }}
            health={t08.health}
            valueAside={t08.measured ? (
              <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                <span className="text-[var(--color-healthy)]">{count(t08.on_time)} in time</span>
                <span className="text-[var(--color-risk)]">{count(t08.late)} late</span>
              </span>
            ) : undefined}
            sub={`${basisLine(t08.basis)}${t08.same_day ? ` · ${count(t08.same_day)} gated in on the cut-off day itself` : ''} · ${NOT_BY_FLOW}`}
            help={{
              what: 'The share of export shipments trucked into the port on or before the shipping line’s cut-off date. A missed cut-off rolls the vessel.',
              how: 'Port-in date on or before cut-off date, over batches carrying both. Arriving ON the cut-off day complies but leaves no buffer, so it is counted separately.',
              differs: 'The target is 100%, the only bar here with no room above it — so this tile reads amber at perfect compliance and red at anything less, and can never be green. That is the business’s position rather than a fault: a missed cut-off rolls the vessel.',
              basis: basisLine(t08.basis),
            }} />
        </TileWithBands>

        {/* T03 — present but unmeasurable today */}
        {t03.pct === null ? (
          <NotMeasured label="Detention & extra charges" icon={AlertTriangle}
            note={`No detention, port-return or dumping charge is recorded against ${money(t03.haulage)} of haulage. Not zero — not measured. ${NOT_BY_FLOW}.`}
            help={{
              what: 'Avoidable charges on top of normal haulage: detention, port return and dumping freight.',
              how: 'Those three summed, over LHR~KHI plus HUB~Port haulage. The denominator is real; the numerator is empty on every row of every sheet, so the rate is unmeasurable rather than 0%.',
              differs: 'The target is 0.5% or less, and the tile stays colourless until a charge is recorded — a health bar against an unmeasured figure would read as compliance. Its second condition, zero half-bilty intra moves, is not measured either: the intra sheet records that in free-text Delay Reason, which the loader does not parse.',
              basis: basisLine(t03.basis),
            }} />
        ) : (
          <TileWithBands bands={t03.bands}>
            <KpiCard icon={AlertTriangle} label="Detention & extra charges"
              value={pct(t03.pct)}
              target={t03.target_pct == null ? null : {
                label: t03.target_kind, value: pct(t03.target_pct),
              }}
              health={t03.health}
              sub={`${money(t03.extra)} on ${money(t03.haulage)} of haulage · ${NOT_BY_FLOW}`}
              help={{
                what: 'Avoidable charges on top of normal haulage: detention, port return and dumping freight.',
                how: 'Those three summed, over LHR~KHI plus HUB~Port haulage.',
                basis: basisLine(t03.basis),
              }} />
          </TileWithBands>
        )}


        {/* THE LAST TWO FILL THE ROW. Eight tiles in a three-column grid
            leave the final row two-thirds full, with a gap where a third
            tile would be. These two share that row instead: the wrapper
            spans the whole row at every breakpoint and lays them out two
            across, so each is half a row wide rather than a third.

            A nested grid rather than fractional spans on all eight — a
            three-column row cannot be split in two by integer spans, and
            re-basing the outer grid to six columns would mean a span class
            on every tile for the sake of the last two. */}
        <div className="grid grid-cols-1 gap-4 sm:col-span-2 sm:grid-cols-2 xl:col-span-3">
          {/* T12 */}
          {t12.done_pct === null ? (
            <NotMeasured label="Bilty / bill compliance" icon={FileCheck2}
              note={t12.note ?? 'Not recorded yet.'}
              help={{
                what: 'The share of company-paid delivered trips whose bilty, ledger entry and bill clearance are marked done.',
                how: 'The three status columns are present in the movement sheets and read by no loader.',
              }} />
          ) : (
            <TileWithBands bands={t12.bands}>
              <KpiCard icon={FileCheck2} label="Bilty / bill compliance"
                value={pct(t12.done_pct)}
                target={t12.target_pct == null ? null : {
                  label: t12.target_kind, value: pct(t12.target_pct),
                }}
                health={t12.health}
                valueAside={(
                  <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                    <span className="text-[var(--color-healthy)]">{count(t12.done)} done</span>
                    {t12.outstanding ? (
                      <span className="text-[var(--color-risk)]">{count(t12.outstanding)} outstanding</span>
                    ) : null}
                  </span>
                )}
                sub={`${basisLine(t12.basis)}${t12.note ? `. ${t12.note}` : ''}`}
                help={{
                  what: 'The share of delivered trips that IRS pays for whose bilty — the carrier’s consignment note — is marked done.',
                  how: 'Bill/Builty status "Yes", case-insensitive, over trips that are delivered AND IRS-paid. Trips the customer settles direct with the carrier are excluded: there is no bill for IRS to chase.',
                  differs: 'The target is 98% WITHIN 15 DAYS OF THE TRIP, and the 15-day half is not applied: nothing records when a bilty was marked, so this measures “marked done, ever”. The rate can therefore only be higher than true 15-day compliance, and the colour can only flatter. A blank counts as NOT done, so a recent month reads low while its billing cycle is still running; and the loader defaults a blank tracking status to Delivered, so the denominator is wider than the sheet asserts.',
                  basis: basisLine(t12.basis),
                }} />
            </TileWithBands>
          )}

          {/* T14 */}
          {t14.within_pct === null ? (
            <NotMeasured label={`Transporter paid ≤ ${t14.target_days ?? 30} days`} icon={Boxes}
              note={t14.note ?? 'Not recorded yet.'}
              help={{
                what: 'Days from bill submission to payment of the transporter. Late payment raises future quotes.',
                how: 'From the Transporter Ledger sheet, which has no table and no loader yet.',
              }} />
          ) : (
            <TileWithBands bands={t14.bands}>
              <KpiCard icon={Boxes} label={`Transporter paid ≤ ${t14.target_days} days`}
                value={pct(t14.within_pct)}
                target={t14.target_pct == null ? null : {
                  label: t14.target_kind, value: pct(t14.target_pct),
                }}
                health={t14.health}
                valueAside={(
                  <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                    {t14.overdue ? (
                      <span className="text-[var(--color-risk)]">{money(t14.overdue)} overdue</span>
                    ) : null}
                    {t14.outstanding ? (
                      <span className="text-muted">{money(t14.outstanding)} owed</span>
                    ) : null}
                  </span>
                )}
                sub={`${basisLine(t14.basis)} · median ${t14.median_days ?? '—'} days`
                     + (t14.overdue_bills
                        ? ` · ${count(t14.overdue_bills)} bills submitted over ${t14.target_days} days ago and still unpaid`
                        : '')
                     + ` · ${NOT_BY_FLOW}`}
                help={{
                  what: 'Days from bill submission to payment of the transporter. Late payment raises future quotes and costs priority when trucks are short — a KPI about our own conduct, not a carrier’s.',
                  how: 'Payment date minus bill submission, over bills that have been paid. The clock starts at SUBMISSION, not execution: how long the carrier took to ask is a different question. "Owed" is the invoice amount on unpaid bills; "overdue" is the part submitted more than the target ago.',
                  differs: 'Counted in BILLS, not trips — a bill can cover several trucks and most name none, so this figure and the trip counts above are not comparable. The whole ledger is read, not just the period: money owed now may be for a move last quarter. "Direct" bills are settled outside the cycle and are not counted as owed.',
                  basis: basisLine(t14.basis),
                }} />
            </TileWithBands>
          )}
        </div>
      </section>

      <TransportCharts data={data} />

      {data.insights.length > 0 && (
        <section aria-label="Insights" className="rounded-xl border border-line bg-surface p-4">
          <h2 className="text-sm font-semibold text-ink">What the figures say</h2>
          {data.insights.map((text) => <Insight key={text} text={text} />)}
        </section>
      )}
    </div>
  )
}
