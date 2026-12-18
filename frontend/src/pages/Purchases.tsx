import { useState } from 'react'
import { PageHeader } from '@/components/PageHeader'
import { LiveDataState } from '@/components/LiveDataState'
import { FilterBar } from '@/components/FilterBar'
import { MultiSelectFilter } from '@/components/MultiSelectFilter'
import { DateRangeFilter } from '@/components/DateRangeFilter'
import { Disclosure } from '@/components/Disclosure'
import { KpiCard } from '@/components/KpiCard'
import { ChartCard } from '@/components/ChartCard'
import { RankedBar } from '@/components/charts/RankedBar'
import { PeriodFilter, PeriodSummary, EMPTY_PERIOD, type Period } from '@/components/PeriodFilter'
import { Label } from '@/components/ui/label'
import { money } from '@/lib/format'
import { usePurchasesDashboard } from '@/lib/api/usePurchasesDashboard'
import { populationNote } from '@/lib/api/purchasesDashboard'
import { BranchValueTrend } from '@/features/purchases/BranchValueTrend'
import { TopItemMonths, orNotRecorded } from '@/features/purchases/TopItemCharts'
import { CategoryValueTrend } from '@/features/purchases/CategoryValueTrend'

export function Purchases() {
  const [status, setStatus] = useState<string[]>([])
  const [supplier, setSupplier] = useState<string[]>([])
  const [branch, setBranch] = useState<string[]>([])
  const [category, setCategory] = useState<string[]>([])
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [mop, setMop] = useState<string[]>([])
  const [sourcingOfficer, setSourcingOfficer] = useState<string[]>([])
  const [period, setPeriod] = useState<Period>(EMPTY_PERIOD)
  const [dateField, setDateField] = useState('purchase')
  const [search, setSearch] = useState('')

  const filters = {
    status, supplier, branch, item_category: category, mop, sourcing_o: sourcingOfficer,
    po_from_date: dateFrom || undefined, po_to_date: dateTo || undefined,
    date_from: period.from || undefined, date_to: period.to || undefined,
    date_field: dateField,
    search: search || undefined,
  }

  const { data, isLoading, isFetching, isError, error } = usePurchasesDashboard(filters)

  const totals = data?.totals ?? { value: 0, orders: 0 }
  const covers = populationNote(data?.population)
  const withCover = <T extends object>(h: T) => (covers ? { ...h, basis: covers } : h)
  const branchRows = data?.byBranch?.rows ?? []

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Purchases" subtitle="Track purchase orders, suppliers, and delivery status" module="purchases" />

      <div className="rounded-xl border border-line bg-surface p-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <PeriodFilter period={period} onChange={setPeriod} range={data?.coverage}
            label="Reporting period" />
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="purchases-date-field" className="text-xs">Filter on</Label>
            <select
              id="purchases-date-field"
              value={dateField}
              onChange={(e) => setDateField(e.target.value)}
              className="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
            >
              {(data?.dateFieldOptions ?? []).map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </div>
        </div>
        {data && (
          <div className="mt-3">
            <PeriodSummary period={data.period} coverage={data.coverage} onJumpToLatest={setPeriod} />
          </div>
        )}
      </div>

      <FilterBar search={{
        value: search, onChange: setSearch,
        placeholder: 'PO number, item, supplier, bill…',
      }}>
        <DateRangeFilter label="PO Date" from={dateFrom} to={dateTo} onFromChange={setDateFrom} onToChange={setDateTo} />
        <MultiSelectFilter label="Branch" options={data?.branches ?? []} value={branch} onChange={setBranch} />
        <MultiSelectFilter label="Supplier" options={data?.suppliers ?? []} value={supplier} onChange={setSupplier} />
        <MultiSelectFilter label="Item Category" options={data?.itemCategories ?? []} value={category} onChange={setCategory} />
        <MultiSelectFilter label="Status" options={data?.statuses ?? []} value={status} onChange={setStatus} />
      </FilterBar>

      <Disclosure title="More filters — Mode of Purchase, Sourcing Officer">
        <div className="flex flex-wrap gap-4 pb-4">
          <div className="w-56">
            <MultiSelectFilter label="Mode of Purchase" options={data?.mops ?? []} value={mop} onChange={setMop} />
          </div>
          <div className="w-56">
            <MultiSelectFilter label="Sourcing Officer" options={data?.sourcingOfficers ?? []} value={sourcingOfficer} onChange={setSourcingOfficer} />
          </div>
        </div>
      </Disclosure>

      <LiveDataState isLoading={isLoading} isFetching={isFetching} isError={isError} error={error} skeleton="dashboard" />

      {!isFetching && data && (
        <>
          {/* STEP 1: WHAT WAS BOUGHT — what it cost and over how many
              PURCHASE ORDERS.

              NO LINE COUNT, BY INSTRUCTION. A "Purchase Lines" tile sat
              beside this one and was removed along with every other line
              count on the screen: the business reads purchases in orders,
              and a second count three times the size invited exactly the
              confusion the pair was meant to prevent. The lines are still
              what the money and the branch split are summed over; they are
              simply never a reported figure. */}
          <div className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] gap-4">
            <KpiCard label="Total Purchase Value" value={money(totals.value)}
              help={withCover(PURCHASES_STEP1_HELP.value)} />
            <KpiCard label="Purchase Orders" value={totals.orders.toLocaleString()}
              help={withCover(PURCHASES_STEP1_HELP.orders)} />
          </div>

          <ChartCard title="Purchase value by branch"
            help={withCover(PURCHASES_STEP1_HELP.byBranch)}>
            <RankedBar data={branchRows} category="branch" value="value"
              height={300} moneyAxis
              tooltip={(r) => `${money(Number(r.value))} · ${pctText(r.value_pct as number | null)} of spend`
                + ` · ${Number(r.orders).toLocaleString()} purchase orders`} />
          </ChartCard>

          {/* THE TABLE, BECAUSE A BAR CAN ONLY SHOW ONE OF THE THREE. The
              chart ranks the spend; this is where the purchase orders are
              readable beside it without hovering. */}
          <ChartCard title="By branch" help={withCover(PURCHASES_STEP1_HELP.branchTable)}>
            <div className="overflow-x-auto" role="region"
              aria-label="Purchases by branch" tabIndex={0}>
              <table className="w-full min-w-max border-collapse text-sm">
                <thead>
                  <tr>
                    <th className={TH}>Branch</th>
                    <th className={THR}>Value</th>
                    <th className={THR}>Share</th>
                    <th className={THR}>Purchase orders</th>
                  </tr>
                </thead>
                <tbody>
                  {branchRows.map((r) => (
                    <tr key={r.branch ?? 'none'}>
                      <td className={TD}>{r.branch}</td>
                      <td className={TDR}>{money(r.value)}</td>
                      <td className={TDR}>{pctText(r.value_pct)}</td>
                      <td className={TDR}>{r.orders.toLocaleString()}</td>
                    </tr>
                  ))}
                  {/* NAMED, NEVER DROPPED. There are no such purchases in the
                      current book, which is why the row is worth rendering
                      when there are: a workbook arriving without the branch
                      column should show up here rather than as a table that
                      quietly shrinks. */}
                  {data.byBranch.unstated && (
                    <tr>
                      <td className={`${TD} text-muted`}>No branch recorded</td>
                      <td className={TDR}>{money(data.byBranch.unstated.value)}</td>
                      <td className={TDR}>{pctText(data.byBranch.unstated.value_pct)}</td>
                      <td className={TDR}>{data.byBranch.unstated.orders.toLocaleString()}</td>
                    </tr>
                  )}
                  <tr className="font-semibold">
                    <td className={TD}>All branches</td>
                    <td className={TDR}>{money(totals.value)}</td>
                    <td className={TDR}>100%</td>
                    <td className={TDR}>{totals.orders.toLocaleString()}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            {/* THE ORDER COLUMN DOES NOT ADD UP TO THE TOTAL, and the card
                says so rather than leaving a reader to find it. The VALUE
                partitions exactly; an ORDER can name several branches and is
                counted under each. Splitting it would mean inventing a
                share, and picking a "primary" branch would mean inventing a
                rule for which one. */}
            {data.byBranch.shared_orders > 0 && (
              <p className="mt-3 text-xs leading-relaxed text-muted">
                The value adds up to the total exactly. <strong>Purchase
                orders do not</strong>: {data.byBranch.shared_orders.toLocaleString()} of
                the {totals.orders.toLocaleString()} purchase orders cover more
                than one branch, so each is counted under every branch it buys
                for and the column sums to{' '}
                {branchRows.reduce((n, r) => n + r.orders, 0).toLocaleString()}.
              </p>
            )}
          </ChartCard>

          {/* MONTHLY VALUE, ONE PANEL PER BRANCH. A separate card from the
              table above because it answers a different question — the
              table says how much each branch spends, this says WHEN. */}
          <ChartCard title="Monthly purchase value by branch"
            help={PURCHASES_STEP1_HELP.monthly}>
            <BranchValueTrend data={data.byBranchMonth} branchOrder={data.branchOrder} />
            {/* THE PANELS DO NOT SHARE AN AXIS, AND THE CARD SAYS SO RATHER
                THAN LEAVING IT TO BE DISCOVERED. The biggest branch's best
                month is over two thousand times the smallest's; on one
                shared scale four of the five would be near flat lines on the
                floor. Each panel is scaled to its own branch and prints its
                own ceiling, so SHAPES compare across panels and heights do
                not. */}
            <p className="mt-3 text-xs leading-relaxed text-muted">
              Each panel is scaled to its own branch — the spend ranges from
              billions a month to under two million, so one shared axis would
              flatten most of them to nothing. <strong>Compare the shapes, not
              the heights</strong>; every panel prints its own peak, and the
              hover carries the month's value and purchase orders.
              {data.byBranchMonth.undated_records > 0 && (
                <> {data.byBranchMonth.undated_records.toLocaleString()} purchase
                records carry no date and are in no month.</>
              )}
            </p>
          </ChartCard>

          {/* THE MOST-PURCHASED ITEM, AND IT IS A CARD RATHER THAN A TILE.
              A `KpiCard` carries one figure, a label and an aside; this has
              to carry two figures and four descriptive fields, and cramming
              the specification into an aside would make it unreadable at
              tile width. It keeps the tile vocabulary — one big number, the
              rest subordinate — without pretending to be one. */}
          {data.topItem && (
            <ChartCard title="Most purchased item" help={PURCHASES_STEP1_HELP.topItem}>
              <div className="flex flex-wrap items-start justify-between gap-x-8 gap-y-4">
                <div className="min-w-0">
                  <p className="font-display text-2xl font-semibold leading-tight text-ink">
                    {data.topItem.item ?? '—'}
                  </p>
                  <p className="mt-0.5 text-xs text-muted">
                    Item code {data.topItem.item_code ?? '—'} · biggest of{' '}
                    {data.topItem.items_in_period.toLocaleString()} items bought
                    in this period
                  </p>
                </div>
                <div className="flex flex-wrap gap-x-8 gap-y-3">
                  {/* QUANTITY LEADS, because quantity is what "most
                      purchased" is ranked on here. Its UNIT is printed with
                      it — the figure is meaningless without one. */}
                  <Figure label="Quantity"
                    value={`${data.topItem.quantity.toLocaleString(undefined, { maximumFractionDigits: 3 })}`}
                    unit={data.topItem.uom ?? undefined} />
                  <Figure label="Value" value={money(data.topItem.value)}
                    unit={data.topItem.value_pct === null
                      ? undefined : `${data.topItem.value_pct.toFixed(1)}% of spend`} />
                  <Figure label="Purchase orders"
                    value={data.topItem.orders.toLocaleString()} />
                  <Figure label="Suppliers"
                    value={data.topItem.suppliers.toLocaleString()} />
                </div>
              </div>

              {/* THE SHEET'S OWN DESCRIPTION OF THE ITEM. Each says "not
                  recorded" rather than going blank, because these columns
                  are patchy — specification is filled on 89.8% of lines,
                  material 49.7% and standard 27.4% — and a blank would read
                  as "this item has none". */}
              <dl className="mt-4 grid grid-cols-1 gap-x-8 gap-y-2 border-t border-line/60 pt-3 text-sm sm:grid-cols-3">
                <Described term="Specification" value={data.topItem.specification} />
                <Described term="Material" value={data.topItem.material} />
                <Described term="Standard" value={data.topItem.standard} />
              </dl>

              {/* THE OTHER READING, NAMED ON THE CARD. Ranking by spend
                  gives a different item, and a reader who assumed "most
                  purchased" meant money would otherwise carry away the wrong
                  one. */}
                {/* THE CODE IS NOT DECORATION HERE: an item NAME is not an
                   item. 345 different codes are named "Plate" on the live
                   book, worth PKR 796m between them and no two of them the
                   same thing, and even the current spend leader shares its
                   name with a second code — so anyone checking this sentence
                   against the sheet by filtering on the NAME gets a figure
                   that is close to, and not equal to, the one printed here.
                   The code is what makes it checkable. */}
              {data.topItem.top_by_value
                && data.topItem.top_by_value.item_code !== data.topItem.item_code && (
                <p className="mt-3 text-xs leading-relaxed text-muted">
                  Ranked by <strong>spend</strong> instead, the biggest item is{' '}
                  {data.topItem.top_by_value.item}{' '}
                  <span className="tabular-nums">
                    ({data.topItem.top_by_value.item_code})
                  </span>{' '}
                  at {money(data.topItem.top_by_value.value)} on a quantity of{' '}
                  {data.topItem.top_by_value.quantity.toLocaleString(undefined,
                    { maximumFractionDigits: 3 })}. This card ranks by quantity.
                  Item codes are the unit here, not names — several codes can
                  share one name.
                </p>
              )}
            </ChartCard>
          )}

          {/* STEP 4 — THE SAME SPEND, CUT BY CATEGORY. Its OWN card, under
              the most-purchased-item one, by instruction: that card is about a
              single item and this is about the whole book, so sharing a frame
              would have read as one being a breakdown of the other. */}
          <ChartCard title="Purchase value by category, month by month"
            help={PURCHASES_STEP1_HELP.byCategoryMonth}>
            <CategoryValueTrend data={data.byCategoryMonth} query={filters} />
            {/* THE BUCKET FOR UNCATEGORISED PURCHASES IS NAMED ON THE CARD, and
                only while it has anything in it — a conditional sentence tracks
                the data rather than describing today's. */}
            {data.byCategoryMonth.uncategorised_records > 0 && (
              <p className="mt-2 text-xs leading-relaxed text-muted">
                <strong>
                  {data.byCategoryMonth.uncategorised_records.toLocaleString()}
                </strong>{' '}
                purchases sit under <strong>(not recorded)</strong> — their item
                exists in the catalogue but carries no category. They are counted
                rather than dropped, so the panels still sum to the total above.
                A category is fixed in Masters, not by reloading the sheet.
              </p>
            )}
          </ChartCard>

          <ChartCard title="Most purchased item, month by month"
            help={PURCHASES_STEP1_HELP.topItemMonths}>
            <TopItemMonths data={data.topItemByMonth} />
            <p className="mt-3 text-xs leading-relaxed text-muted">
              Each bar is the winning item's quantity that month, coloured by
              item — {data.topItemByMonth.items.toLocaleString()} different
              items take a month across this period.
              {/* THE UNITS WARNING IS CONDITIONAL AND EARNS ITS PLACE: over
                  the whole book the winners span kg, litres and pieces, so
                  two bars can be different units entirely. Where they all
                  share one, the sentence disappears rather than hedging
                  against a problem that is not there. */}
              {data.topItemByMonth.units.length > 1 ? (
                <> <strong>Heights are not comparable across every month</strong> —
                the winners are counted in {data.topItemByMonth.units.join(', ')},
                so only months sharing a unit can be read against each other.
                Every bar names its own unit on hover.</>
              ) : data.topItemByMonth.units.length === 1 ? (
                <> All of them are counted in {data.topItemByMonth.units[0]},
                so the heights compare directly.</>
              ) : null}
            </p>
          </ChartCard>

        </>
      )}
    </div>
  )
}


function Figure({ label, value, unit }: {
  label: string; value: string; unit?: string
}) {
  return (
    <div className="min-w-0">
      <p className="text-[11px] uppercase tracking-wide text-muted">{label}</p>
      <p className="font-display text-lg font-semibold tabular-nums text-ink">{value}</p>
      {unit && <p className="text-[11px] text-muted">{unit}</p>}
    </div>
  )
}


function Described({ term, value }: { term: string; value: string | null }) {
  const shown = orNotRecorded(value)
  return (
    <div className="min-w-0">
      <dt className="text-[11px] uppercase tracking-wide text-muted">{term}</dt>
      <dd className={shown ? 'truncate text-ink' : 'text-muted italic'}
        title={shown ?? undefined}>
        {shown ?? 'not recorded'}
      </dd>
    </div>
  )
}


const TH = 'whitespace-nowrap border-b border-line px-3 py-2 text-left text-xs font-semibold text-muted'
const THR = `${TH} text-right`
const TD = 'whitespace-nowrap border-b border-line/60 px-3 py-2 text-ink'
const TDR = `${TD} text-right tabular-nums`

function pctText(value: number | null) {
  return value === null ? '—' : `${value.toFixed(1)}%`
}


const PURCHASES_STEP1_HELP = {
  value: {
    what: 'What every purchase line in the window cost, added up.',
    how: 'The sum of each line’s own amount. Every line belongs to exactly one branch, so the branch table below adds up to this figure exactly.',
    basis: 'Every purchase line the filters leave in view.',
  },
  orders: {
    what: 'How many purchase orders those lines belong to.',
    how: 'Lines are grouped by PO number first. A line with no PO number cannot be grouped and stands as its own order, keyed on its row so two such lines never merge by accident.',
    differs: 'THIS IS THE ONLY COUNT THIS SCREEN REPORTS. The sheet’s own rows — item lines — are about three times as many, and counting those made procurement look three times busier than it was. The money and the branch split are still summed over lines, because that is where an amount and a branch are recorded; a line is simply never a reported figure here.',
    basis: 'Every purchase order the filters leave in view.',
  },
  byBranch: {
    what: 'Which branch the spend went to, ranked.',
    how: 'Each line’s amount counted under its own branch. The hover carries that branch’s purchase orders too, because spend and workload rank differently.',
    differs: 'VALUE PARTITIONS AND ORDERS DO NOT. A purchase order can buy for more than one branch and is counted under each, so the order figures in the hover sum to more than the total — the note under the table says by how much.',
    basis: 'Every purchase line the filters leave in view, grouped by branch.',
  },
  topItem: {
    what: 'The single item bought in the greatest QUANTITY in the selected period, with everything the sheet records about it.',
    how: 'Quantities are summed per item code. That is safe to do because no item code in this book carries more than one unit of measure — checked, 0 of 11,432 — so an item’s quantity is one coherent number.',
    differs: 'IT RANKS BY QUANTITY, NOT BY SPEND, and the two name different items: the quantity leader is bought by the million-kilogram and the spend leader on a dozen lines of imported refractory. The card names that item too rather than letting one reading stand for both. There is deliberately NO quantity share — the denominator would be kilograms plus pieces plus litres added together, which is the figure this dashboard removed once as meaningless. The share shown is of SPEND.',
    basis: 'Every purchase line the filters leave in view; the item is re-chosen whenever the period changes.',
  },
  byCategoryMonth: {
    what: 'What each product category cost, month by month — one panel per category.',
    how: 'Each purchase line\u2019s amount counted under its item\u2019s category, bucketed by the SAME date the period control is filtering on. "All categories" is every line, so it equals the Total Purchase Value tile above exactly. Click any month in a panel to see which suppliers that category was bought from, with each one\u2019s spend and share.',
    differs: 'THE PANELS DO NOT SHARE AN AXIS, and here that matters more than on the branch grid: the biggest category\u2019s spend is about 85,000\u00d7 the smallest\u2019s, so one shared scale would draw twenty-six flat lines beside Raw Materials & Alloys. Each panel prints its own peak \u2014 compare the shapes, not the heights. The order count in a hover does NOT add up across panels, because an order buying a plate and a bolt is one order in each of two categories. The category comes from the items master, not from the purchase row, so a category corrected in Masters is the one shown here.',
    basis: 'Every purchase line the filters leave in view, grouped by category and month.',
  },
  topItemMonths: {
    what: 'Which item was bought in the greatest quantity in each month of the period.',
    how: 'The same ranking as the card above, applied one month at a time, and bucketed on whichever date the period control is filtering on.',
    differs: 'THE BAR HEIGHTS ARE QUANTITIES, and a quantity only compares within one unit. Where the winning items are counted in different units the note under the chart says so, and every bar names its own unit on hover. The colour is the finding: a month whose bar is a different colour had a different item at the top.',
    basis: 'Every purchase line the filters leave in view that carries an item code and a date.',
  },
  monthly: {
    what: 'What each branch bought each month, as its own small chart.',
    how: 'Every line is bucketed by the SAME date the period control is filtering on — PO date or purchase date — so a line the window let in is a line the chart draws. Bucketing on the other date is how an order once counted on a tile and vanished from the chart beside it.',
    differs: 'THE PANELS DO NOT SHARE AN AXIS, unlike the on-time grid on the KPIs page. That one pins every panel to 0–100 so a small move cannot look like a large one; a rate shares a natural range and a value does not. Here the biggest branch’s best month is about 40× the smallest’s, so a shared scale would draw four of the five branches as near flat lines. Each panel carries its own ceiling in its header.',
    basis: 'Every purchase line the filters leave in view, grouped by branch and month.',
  },
  branchTable: {
    what: 'The same three figures as the tiles, per branch.',
    how: 'Each line’s amount is summed under its own branch; the count is the distinct purchase orders that branch appears on.',
    differs: 'The chart above ranks one of these three. This is where all three are readable together — a branch can hold a large share of the spend on few orders, or the reverse.',
    basis: 'Every purchase line the filters leave in view.',
  },
} as const
