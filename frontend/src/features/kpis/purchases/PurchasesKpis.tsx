import {
  Building2, CalendarClock, Coins, CreditCard, Receipt, Scale, ShieldAlert,
  Timer, UserRound, Wallet,
} from 'lucide-react'
import { KpiCard } from '@/components/KpiCard'
import { KpiGrid } from '@/components/KpiGrid'
import { count, money, pct } from '@/lib/kpiFormat'
import type { KpisPurchasesResponse } from '@/lib/api/kpisPurchases'
import { basisLine, TileWithBands } from '../shared'
import { DeliveryCharts } from './DeliveryCharts'
import { CostCharts } from './CostCharts'
import { SupplierCharts } from './SupplierCharts'
import { ProcessCharts } from './ProcessCharts'


export function PurchasesKpis({ data }: { data: KpisPurchasesResponse }) {
  const { delivery, cost, supplier_base: base, process } = data
  const { p01_on_time: p01, p02_on_time_value: p02, p04_cycle_time: p04 } = delivery
  const { p05_price_variance: p05, p06_supplier_spread: p06 } = cost
  const { p08_concentration: p08, p09_single_source: p09 } = base
  const { p11_buyer_load: p11, p12_payment_mode: p12 } = process

  return (
    <div className="flex min-w-0 flex-col gap-6">
      {/* SAID ONCE, FOR THE WHOLE PAGE. Both notes applied to every tile
          below even when there were two tabs; with one page, printing them
          per pillar would have said "targets are proposed" twice. */}
      <div className="rounded-xl border border-line bg-canvas-alt/70 p-4 text-xs leading-relaxed text-muted">
        {data.notes.population && <p className="mb-2">{data.notes.population}</p>}
        <p>{data.notes.units}</p>
        <p className="mt-2">
          <span className="font-semibold text-ink">Targets are proposed.</span>{' '}
          {data.notes.targets.replace(/^Every target here is PROPOSED and none has been set by the business\.\s*/, '')}
        </p>
      </div>

      {/* TEN TILES, THREE TO A ROW — so three full rows and ONE LEFT OVER,
          which `KpiGrid` gives the whole width rather than leaving beside
          two empty thirds. That lone tile is P12's companion, the modes
          other than advance, and the extra width suits it: its figure is a
          list of shares rather than a single number. `KpiGrid` counts its
          own children, so nothing here has to say so. */}
      <KpiGrid>
        <TileWithBands bands={p01.bands}>
          <KpiCard icon={CalendarClock} label="On-time delivery rate"
            value={pct(p01.on_time_pct)}
            target={{ label: p01.target_kind, value: pct(p01.target_pct) }}
            health={p01.health}
            valueAside={
              <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                <span className="text-[var(--color-healthy)]">{count(p01.on_time)} purchase orders on time</span>
                <span className="text-[var(--color-risk)]">{count(p01.delayed)} late</span>
              </span>
            }
            sub={basisLine(p01.basis)}
            help={{
              what: 'The share of purchase orders that arrived on or before the date the store was told they would.',
              how: 'Counted over ORDERS, not lines. An order is late if ANY of its lines was purchased after that line’s required date — worst case wins, because an order is not finished while part of it is outstanding. This is the purchases dashboard’s own rule, called rather than restated, so the two screens cannot disagree.',
              differs: 'The denominator is orders actually PURCHASED, not every order in the window. An order nobody has bought yet is not late, it is outstanding — counting it here would make a growing backlog read as a delivery failure. It is listed in the breakdown below instead, with no verdict against it.',
              basis: basisLine(p01.basis),
            }} />
        </TileWithBands>

        <TileWithBands bands={p02.bands}>
          <KpiCard icon={Coins} label="On-time delivery by value"
            value={pct(p02.on_time_pct)}
            target={{ label: p02.target_kind, value: pct(p02.target_pct) }}
            health={p02.health}
            valueAside={
              <span className="text-sm font-semibold text-[var(--color-risk)]">
                {money(p02.delayed_value)} late
              </span>
            }
            sub={basisLine(p02.basis)}
            help={{
              what: 'The same test as the tile beside it, weighted by rupees instead of counted by order.',
              how: 'Each order contributes its own value to whichever side its status puts it on. The status is the one the rate beside it reads — this is not a second definition of lateness, only a different weighting of the same orders.',
              differs: 'An order is an order; a rupee is the exposure. The two diverge sharply on this book because large orders slip more often than small ones, and only the rupee reading shows it.',
              basis: basisLine(p02.basis),
            }} />
        </TileWithBands>

        <TileWithBands bands={p04.bands}>
          <KpiCard icon={Timer} label={`Demand to PO within ${p04.target_days} days`}
            value={pct(p04.within_pct)}
            target={{ label: p04.target_kind, value: pct(p04.target_pct) }}
            health={p04.health}
            valueAside={
              <span className="flex flex-wrap gap-x-3 text-sm font-semibold">
                <span className="text-ink">{p04.internal.median_days ?? '—'}d internal</span>
                <span className="text-muted">{p04.supplier.median_days ?? '—'}d supplier</span>
              </span>
            }
            sub={basisLine(p04.basis)}
            help={{
              what: 'How often the internal half of the procurement cycle — store demand to purchase order — clears its day ceiling.',
              how: 'Measured per order: the earliest demand date on its lines to the earliest PO date. An order where either is missing, or where the PO predates the demand that raised it, is excluded rather than counted as instant — a negative leg is a keying fault, not a fast one.',
              differs: 'JUDGED AS A RATE, NOT AN AVERAGE, because an average cannot fail by much — half the book sits under a median by construction, which is how four tiles on the Shipments tab once read green while a large tail missed their ceiling. The SUPPLIER leg is reported and not judged: how long a vendor takes is negotiated per item, and nobody has set a bar for it.',
              basis: `${basisLine(p04.basis)}. Supplier leg over ${count(p04.supplier.measured)} purchase orders and the full cycle over ${count(p04.cycle.measured)}, which is narrower because it needs both legs on one order.`,
            }} />
        </TileWithBands>

        <TileWithBands bands={p05.bands}>
          <KpiCard icon={Receipt} label="Paid above the item's own median"
            value={money(p05.excess)}
            target={{ label: p05.target_kind, value: pct(p05.target_pct) }}
            health={p05.health}
            valueAside={
              <span className="text-sm font-semibold text-[var(--color-risk)]">
                {pct(p05.excess_pct)} of {money(p05.scope_spend)}
              </span>
            }
            sub={basisLine(p05.basis)}
            help={{
              what: 'What was paid above the middle price for the same item in the same year.',
              how: `THE COMPARISON IS PER ITEM, not per order, and it has to be — a price belongs to an item and an order carries several at several prices. Each purchase's unit price is its amount divided by whichever figure the sheet's price multiplies: quantity for a countable item, weight for one priced per kilogram. Purchases are grouped by item and year, groups bought fewer than ${p05.min_lines} times are left out, and the excess is (unit price − that group's median) × the basis, counted only where positive.`,
              differs: 'IT IS NOT A PURCHASE PRICE VARIANCE. A real PPV needs a quoted, budgeted or standard price, and the sheet carries none — so the item’s own median is the reference. Purchases BELOW the median are not netted off: this measures what was paid over the middle, not a net variance. Its basis names ITEM-YEARS, the comparable unit, because this page does not report in lines.',
              basis: `${basisLine(p05.basis)} across ${count(p05.item_years)} item-years. ${p05.top_share ?? 0}% of the excess sits in ${p05.top_category ?? 'one category'} — where that is a traded commodity the price moves on its own.`,
            }} />
        </TileWithBands>

        <TileWithBands bands={p06.bands}>
          <KpiCard icon={Scale} label={`Supplier spread within ${p06.limit}x`}
            value={pct(p06.within_pct)}
            target={{ label: p06.target_kind, value: pct(p06.target_pct) }}
            health={p06.health}
            valueAside={
              /* THE MEDIAN SPREAD USED TO SIT HERE AND WAS REMOVED, by
                 instruction and on its merits. The band strip below already
                 gives the SHAPE of the distribution and gives it better
                 (within 1.5x / 1.5-2x / 2-5x / over 5x); a single median of
                 ratios added nothing to that, was not money-weighted, and
                 widened mechanically with the number of suppliers an item
                 happened to have. Nothing replaces it — an aside is for a
                 figure that earns one. */
              <span className="text-sm font-semibold text-[var(--color-risk)]">
                {count(p06.over)} over
              </span>
            }
            sub={basisLine(p06.basis)}
            help={{
              what: 'How far apart two suppliers’ prices for the same item sit — dearest over cheapest, within one item and year.',
              how: `A ratio, so it does not care what the item costs: 2x is 2x on a bolt and on a casting. Only item-years bought from MORE than one supplier can be compared at all; ${count(p06.single_supplier)} had a single supplier and are excluded rather than scored.`,
              differs: 'JUDGED AS A COMPLIANCE RATE, not as a count of zero. The natural phrasing is "no item above 2x", and a target of nought is one the health bar cannot divide by — the same reason the Packing tab states its two zero-tolerance KPIs as the share sitting inside the limit.',
              basis: basisLine(p06.basis),
            }} />
        </TileWithBands>

        <TileWithBands bands={p08.bands}>
          <KpiCard icon={Building2} label="Largest supplier's share of spend"
            value={pct(p08.top_pct)}
            target={{ label: p08.target_kind, value: pct(p08.target_pct) }}
            health={p08.health}
            valueAside={
              <span className="flex flex-col text-sm font-semibold">
                <span className="text-ink">{p08.top_name ?? '—'}</span>
                <span className="font-normal text-muted">
                  on {count(p08.top_orders)} of {count(p08.total_orders)} purchase orders
                </span>
              </span>
            }
            sub={basisLine(p08.basis)}
            help={{
              what: 'How much of attributed spend the single largest supplier holds.',
              how: 'Spend summed per supplier over purchase LINES, then the largest as a share of the attributed total. EVERY named supplier is ranked, the group companies and Import (HQ1) included — both used to be withheld and are now counted as suppliers by decision, so the largest can legitimately be a Northstar company or the in-house import channel. Spend on a line whose supplier cell is blank is in the page totals but in no bar.',
              differs: 'TWO PERSPECTIVES, AND THEY RANK NOTHING ALIKE. By value the biggest supplier may appear on a handful of orders; by ORDERS the biggest is usually somebody small and frequent. The judged figure is the value one, because exposure is measured in rupees — losing a supplier who takes a fifth of the money is a different event from losing one who takes a twentieth of the paperwork. Both charts are below.',
              basis: `${basisLine(p08.basis)} carrying ${money(p08.total_spend)}.`
                + (p08.shared_orders
                  ? ` ${count(p08.shared_orders)} purchase orders name more than one supplier, so the per-supplier order counts do not add up to the order total.`
                  : ''),
            }} />
        </TileWithBands>

        <TileWithBands bands={p09.bands}>
          <KpiCard icon={ShieldAlert} label="Spend with no second supplier"
            value={pct(p09.exposure_pct)}
            target={{ label: p09.target_kind, value: pct(p09.target_pct) }}
            health={p09.health}
            valueAside={
              <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                <span className="text-[var(--color-risk)]">
                  {count(p09.single_items)} item codes
                </span>
                <span className="font-normal text-muted">
                  from {count(p09.sole_suppliers)} suppliers
                </span>
              </span>
            }
            sub={basisLine(p09.basis)}
            help={{
              what: 'The share of spend sitting on item codes that have only ever been bought from one supplier — a continuity risk with no fallback and no competitive reference price.',
              how: 'An item code with exactly one supplier across the window is single-sourced, and its whole spend counts. The denominator is spend the sheet can attribute to a vendor at all; an item naming none has an unknown depth rather than a narrow one and is in neither band.',
              differs: '“EVER” MEANS WITHIN THE PERIOD. A page narrowed to one month will call an item single-sourced because one supplier delivered it that month, which is a weaker claim than the register this KPI is for. Read it at “All data”; a window narrows what “ever” can see.',
              basis: `${basisLine(p09.basis)}; ${money(p09.single_spend)} of ${money(p09.single_spend + p09.multi_spend)} attributable spend.`,
            }} />
        </TileWithBands>

        <TileWithBands bands={p11.bands}>
          <KpiCard icon={UserRound} label="Largest buyer's share of spend"
            value={pct(p11.top_pct)}
            health={p11.health}
            valueAside={
              <span className="flex flex-col text-sm font-semibold">
                <span className="text-ink">{p11.top_name ?? '—'}</span>
                <span className="font-normal text-muted">
                  {count(p11.top_orders)} purchase orders · {count(p11.officers)} officers
                </span>
              </span>
            }
            sub={basisLine(p11.basis)}
            help={{
              what: 'How much of the book the single largest sourcing officer controls, with the full table below.',
              how: 'Spend summed per officer over ORDERS, so the table’s late rate is the same rule the On-time tile uses and the two reconcile.',
              differs: 'NO TARGET AND NO COLOUR, deliberately. This is the one KPI in the framework whose slide proposes no bar, and there is no level at which a buyer’s share of the book is right or wrong — a single officer handling the imports is a structure, not a failure. The table is the finding.',
              basis: `${basisLine(p11.basis)} across ${count(p11.officers)} sourcing officers.`,
            }} />
        </TileWithBands>
        {/* P12'S TWO TILES ARE LOOSE, NOT GROUPED, and the pair was tried
            in one card first. One tile wide, a card holding two stacked
            tiles plus a band strip is far taller than a tile, and a grid
            row takes the height of its tallest item — so the two tiles
            beside it were stretched to match and the row read as mostly
            empty space. The note above the tiles already says what these
            two units are; a frame around them was not worth that. */}
        <TileWithBands bands={p12.bands}>
          <KpiCard icon={CreditCard} label="Spend paid in advance"
            value={pct(p12.advance_pct)}
            target={{ label: p12.target_kind, value: pct(p12.target_pct) }}
            health={p12.health}
            valueAside={
              <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
                <span className="text-ink">{money(p12.advance_spend)}</span>
                <span className="font-normal text-muted">
                  on {pct(p12.advance_order_pct)} of purchase orders
                </span>
              </span>
            }
            sub={basisLine(p12.basis)}
            help={{
              what: 'The share of spend paid before the goods arrive.',
              how: 'Spend on purchase orders whose payment mode is “On Advance”, over total spend. The mode is recorded per line but is constant on 99% of orders, so the count is an order count like every other on this page; an order naming two modes counts under each.',
              differs: 'IT IS A SHARE OF RUPEES, NOT OF ORDERS, and the two tell opposite stories: advance terms cover a small minority of the orders and a large share of the money, because that is what the biggest purchases are bought on. The order share is printed beside it so neither can be mistaken for the other.',
              basis: `${money(p12.advance_spend)} of ${money(p12.total_spend)} over ${count(p12.advance_orders)} purchase orders.`,
            }} />
        </TileWithBands>

        <KpiCard icon={Wallet} label="Spend on the other modes"
          value={pct(p12.other_pct)}
          valueAside={
            <span className="flex flex-col gap-0.5 text-xs font-semibold">
              {p12.other_rows.slice(0, 3).map((r) => (
                <span key={r.mode} className="flex gap-2">
                  <span className="text-ink">{pct(r.spend_pct)}</span>
                  <span className="font-normal text-muted">{r.mode}</span>
                </span>
              ))}
            </span>
          }
          sub={`${count(p12.other_rows.length)} modes · ${money(p12.total_spend - p12.advance_spend)}`}
          help={{
            what: 'What the rest of the book is bought on, once advance-paid spend is set aside.',
            how: 'The same per-mode spend shares as the Spend-paid-in-advance tile, with the advance row removed. The server builds this list, so the two tiles cannot disagree about which mode is which.',
            differs: 'NO TARGET AND NO COLOUR: there is no level at which a credit or cash share is right or wrong, and the deck proposes a bar only for the advance side. This tile reports; it does not judge.',
            basis: `Shares of ${money(p12.total_spend)} total spend; with the Spend-paid-in-advance tile above, they sum to 100%.`,
          }} />
      </KpiGrid>


      <DeliveryCharts data={delivery} />
      <CostCharts data={cost} />
      <SupplierCharts data={base} />
      <ProcessCharts data={process} />
    </div>
  )
}
