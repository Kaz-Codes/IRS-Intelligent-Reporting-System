import { useState } from 'react'
import { FilterBar } from '@/components/FilterBar'
import { MultiSelectFilter } from '@/components/MultiSelectFilter'
import { DateRangeFilter } from '@/components/DateRangeFilter'
import { Disclosure } from '@/components/Disclosure'
import { KpiCard } from '@/components/KpiCard'
import { KpiGrid } from '@/components/KpiGrid'
import { ChartCard } from '@/components/ChartCard'
import { OnTimeTrend, THIN_MONTH_LINES } from '@/components/charts/OnTimeTrend'
import { LiveDataState } from '@/components/LiveDataState'
import { CategoryBar } from '@/components/charts/CategoryBar'
import { Donut } from '@/components/charts/Donut'
import { RankedBar } from '@/components/charts/RankedBar'
import { money, count, monthLabel } from '@/lib/format'
import { PeriodFilter, PeriodSummary, EMPTY_PERIOD, type Period } from '@/components/PeriodFilter'
import { DataNotes } from '@/components/DataNotes'
import { Label } from '@/components/ui/label'
import { LOGISTICS_HELP } from '@/lib/metricHelp'
import { logisticsRefPager } from '@/lib/api/dashboardReferences'
import { useDebounced } from '@/lib/useDebounced'
import { usePackingDashboard } from '@/lib/api/useLogisticsDashboard'

function tonnes(kg: number): string {
  return `${(kg / 1000).toLocaleString(undefined, { maximumFractionDigits: 1 })} t`
}


const THIN_MONTH = THIN_MONTH_LINES


function splitTooltip(row: Record<string, unknown>, noun = 'line'): string {
  const lines = Number(row.value) || 0
  const kg = Number(row.amount) || 0
  const weighed = Number(row.amount_basis) || 0
  const counted = count(lines, noun)
  if (!weighed) return `${counted} · no weight recorded`
  const cover = weighed < lines ? ` (${weighed} of ${lines} weighed)` : ''
  return `${counted} · ${tonnes(kg)}${cover}`
}

export function PackingView() {
  const [status, setStatus] = useState<string[]>([])
  const [works, setWorks] = useState<string[]>([])
  const [productCategory, setProductCategory] = useState<string[]>([])
  const [businessType, setBusinessType] = useState<string[]>([])
  const [customer, setCustomer] = useState<string[]>([])
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [search, setSearch] = useState('')
  const [period, setPeriod] = useState<Period>(EMPTY_PERIOD)
  const [dateField, setDateField] = useState('packed')

  const debouncedSearch = useDebounced(search)

  const { data, isLoading, isFetching, isError, error } = usePackingDashboard({
    status, works, product_category: productCategory, business_type: businessType, customer,
    packing_from: dateFrom || undefined, packing_to: dateTo || undefined,
    search: debouncedSearch.trim() || undefined,
    date_from: period.from || undefined,
    date_to: period.to || undefined,
    all_data: period.all || undefined,
    date_field: dateField,
  })

  const refs = data?.references

  const pager = (key: string) => logisticsRefPager(key, {
    tab: 'packing',
    status, works, product_category: productCategory, business_type: businessType,
    customer, packing_from: dateFrom, packing_to: dateTo,
    search: debouncedSearch.trim(),
    date_from: period.from, date_to: period.to, all_data: period.all, date_field: dateField,
  })

  const kpis = data?.kpis


  return (
    <div className="flex flex-col gap-6">
      {/* The window, and which date it means — the same control, wording and
          "jump to the latest month with data" as every other dashboard. */}
      <div className="rounded-xl border border-line bg-surface p-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <PeriodFilter period={period} onChange={setPeriod} range={data?.coverage} allData
            label="Reporting period" />
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="packing-date-field" className="text-xs">Filter on</Label>
            <select
              id="packing-date-field"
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

      <FilterBar search={{ value: search, onChange: setSearch, placeholder: 'Search by customer, job no, or product category…' }}>
        <DateRangeFilter label="Packing Date" from={dateFrom} to={dateTo} onFromChange={setDateFrom} onToChange={setDateTo} />
        <MultiSelectFilter label="Customer" options={data?.customers ?? []} value={customer} onChange={setCustomer} />
        <MultiSelectFilter label="Works" options={data?.works ?? []} value={works} onChange={setWorks} />
        <MultiSelectFilter label="Product Category" options={data?.productCategories ?? []} value={productCategory} onChange={setProductCategory} />
        <MultiSelectFilter label="Overall Status" options={data?.statuses ?? []} value={status} onChange={setStatus} />
      </FilterBar>

      <Disclosure title="More filters — Business Type">
        <div className="flex flex-wrap gap-4 pb-4">
          <div className="w-56">
            <MultiSelectFilter label="Business Type" options={data?.businessTypes ?? []} value={businessType} onChange={setBusinessType} />
          </div>
        </div>
      </Disclosure>

      <LiveDataState isLoading={isLoading} isFetching={isFetching} isError={isError} error={error} skeleton="dashboard" />

      {!isFetching && data && kpis && refs && (
        <>
          {data.dataNotes.length > 0 && <DataNotes notes={data.dataNotes} />}

          <KpiGrid>
            {/* ALWAYS Packed-only, line-level, AND undispatched (current_status
                still Under Production/Under Packing) — matches the Overview's
                "Packed Tonnage" exactly, independent of the Overall Status
                filter above (see app/dashboard/logistics/helpers.py's
                _packed_package_conditions). */}
            <KpiCard label="Undispatched Packed Packages" value={kpis.total_packages.toLocaleString()}
              refs={refs.packed_packages} fetchRefs={pager('packed_packages')}
              help={LOGISTICS_HELP.packages} />
            <KpiCard label="Orders Packed" value={`${kpis.orders_packed} / ${kpis.orders}`}
              direction={kpis.orders_packed ? 'up' : null} goodWhen="up"
              refs={refs.packed} fetchRefs={pager('packed')}
              help={LOGISTICS_HELP.packed} />
            <KpiCard label="Total Packing Cost" value={money(kpis.total_cost)}
              refs={refs.packages} fetchRefs={pager('packages')}
              help={LOGISTICS_HELP.packingCost} />
            <KpiCard label="Product Categories" value={`${kpis.categories}`} />
            {/* Quoted vs actual packing cost — summed only over batches
                carrying both, never a budget total against a differently-
                populated actual total. See helpers.packing_cost_kpis. */}
            <KpiCard label="Cost Savings"
              value={data.packingCostKpis.total_savings != null ? money(data.packingCostKpis.total_savings) : '—'}
              sub={data.packingCostKpis.avg_saving_per_kg != null
                ? `PKR ${data.packingCostKpis.avg_saving_per_kg.toFixed(1)} / kg avg`
                : `${data.packingCostKpis.savings_basis} of ${kpis.orders} comparable`}
              direction={data.packingCostKpis.total_savings != null && data.packingCostKpis.total_savings > 0 ? 'up' : null}
              goodWhen="up"
              refs={refs.cost_savings} fetchRefs={pager('cost_savings')}
              help={LOGISTICS_HELP.costSavings} />
            {/* Same population/denominator as Avg Packing Delay above — a
                percentage reading of the identical measure, not a second
                calculation. */}
            <KpiCard label="On-Time Packing"
              value={kpis.on_time_pct != null ? `${kpis.on_time_pct}%` : '—'}
              sub={`${kpis.on_time_count} of ${kpis.delay_basis} dated`}
              direction={kpis.on_time_pct ? 'up' : null} goodWhen="up"
              refs={refs.on_time_packing} fetchRefs={pager('on_time_packing')}
              help={LOGISTICS_HELP.onTimePacking} />
            <KpiCard label="Delayed Packing"
              value={kpis.delayed_pct != null ? `${kpis.delayed_pct}%` : '—'}
              sub={`${kpis.delayed_count} of ${kpis.delay_basis} dated`}
              direction={kpis.delayed_pct ? 'up' : null} goodWhen="down"
              refs={refs.delayed_packing} fetchRefs={pager('delayed_packing')}
              help={LOGISTICS_HELP.delayedPacking} />
            {/* Whether the RFD COMMITMENT slipped — a different question from
                Avg Packing Delay (packing vs that same commitment). */}
            <KpiCard label="Avg RFD Delay"
              value={kpis.avg_rfd_lateness_days != null ? `${kpis.avg_rfd_lateness_days.toFixed(1)} days` : '—'}
              sub={`${kpis.rfd_lateness_basis} of ${kpis.orders} dated`}
              direction={kpis.avg_rfd_lateness_days != null && kpis.avg_rfd_lateness_days > 0 ? 'up' : null}
              goodWhen="down"
              refs={refs.rfd_lateness} fetchRefs={pager('rfd_lateness')}
              help={LOGISTICS_HELP.avgRfdDelay} />
            <KpiCard label="Missing RFD Dates" value={`${kpis.missing_rfd_dates}`}
              sub={`of ${kpis.orders} orders`}
              direction={kpis.missing_rfd_dates ? 'up' : null} goodWhen="down"
              refs={refs.missing_rfd_dates} fetchRefs={pager('missing_rfd_dates')}
              help={LOGISTICS_HELP.missingRfd} />
            <KpiCard label="Packing Material Delays" value={`${kpis.packing_material_delays}`}
              sub={`${kpis.packing_material_delays} of ${kpis.packing_material_delay_basis} dated`}
              direction={kpis.packing_material_delays ? 'up' : null} goodWhen="down"
              refs={refs.packing_material_delays} fetchRefs={pager('packing_material_delays')}
              help={LOGISTICS_HELP.packingMaterialDelays} />
            {/* The same measure as a rate, so this screen and the Packing
                KPI tab's "Packing material readiness" reconcile instead of
                reporting a count against a percentage. */}
            <KpiCard label="Packing Material Readiness"
              value={kpis.packing_material_readiness_pct != null
                ? `${kpis.packing_material_readiness_pct.toFixed(1)}%` : '—'}
              sub={`${kpis.packing_material_delay_basis} of ${kpis.orders} dated`}
              refs={refs.packing_material_delays}
              fetchRefs={pager('packing_material_delays')}
              help={LOGISTICS_HELP.packingMaterialReadiness} />
          </KpiGrid>

          {/* THREE CARDS, NOT A TABBED ONE. These lived behind a three-way
              switcher in an "Insights" card, so two of the three were always
              hidden and the card's title said nothing about what was in it.
              They are three cuts of the same packing lines and are worth
              reading together.

              THEIR OWN ROW OF THREE, with the two works cards in a row of
              two below, rather than five cards in one grid leaving a gap in
              the last row. It also groups them by what they are about: how
              the work splits, then where it is packed and what it costs. */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <ChartCard title="By Packing Status">
              {kpis.packing_jobs_shown > 0 && data.statusSplit.length > 0 ? (
                <Donut labels={data.statusSplit.map((s) => s.label)}
                  values={data.statusSplit.map((s) => s.value)}
                  height={300} hideSliceLabels />
              ) : (
                <p className="py-12 text-center text-sm text-muted">No packing lines match the current filter.</p>
              )}
            </ChartCard>

            <ChartCard title="By Product Category">
              {kpis.packing_jobs_shown > 0 && data.byCategory.length > 0 ? (
                <RankedBar data={data.byCategory} category="label" value="value"
                  unit="Lines" height={300} tooltip={(row) => splitTooltip(row)} />
              ) : (
                <p className="py-12 text-center text-sm text-muted">No category recorded in the current view.</p>
              )}
            </ChartCard>

            <ChartCard title="By Business Type">
              {kpis.packing_jobs_shown > 0 && data.byBusinessType.length > 0 ? (
                <CategoryBar data={data.byBusinessType} category="label" value="value"
                  unit="Lines" height={300} tooltip={(row) => splitTooltip(row)} />
              ) : (
                <p className="py-12 text-center text-sm text-muted">No business type recorded in the current view.</p>
              )}
            </ChartCard>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {/* WHERE THE WORK IS PACKED - a filter on this tab since it was
                built, and charted nowhere in the app until now. */}
            <ChartCard title="By Works" help={LOGISTICS_HELP.packingByWorks}>
              {data.byWorks.rows.length > 0 ? (
                <>
                  <RankedBar data={data.byWorks.rows} category="label" value="value"
                    unit="Lines" height={280}
                    tooltip={(row) => splitTooltip(row) + ' \u00b7 ' + count(Number(row.batches) || 0, 'batch')} />
                  {/* THE ROWS DO NOT PARTITION THE LINE COUNT, and adding them
                      up is the first thing a reader does. Printed on the card,
                      built from the payload so it tracks the data - when no
                      batch names two works the sentence disappears and the
                      figures genuinely reconcile. */}
                  {data.byWorks.multi_works_batches > 0 && (
                    <p className="mt-3 text-[11px] leading-snug text-muted">
                      The bars add up to more than the {data.byWorks.lines.toLocaleString()} packing
                      lines on this tab: {count(data.byWorks.multi_works_batches, 'batch')} name
                      more than one works and count under each of them. No column splits a
                      batch between the works that packed it.
                    </p>
                  )}
                  {data.byWorks.lines_without_works > 0 && (
                    <p className="mt-2 text-[11px] leading-snug text-muted">
                      {count(data.byWorks.lines_without_works, 'line')} name no works at all and
                      appear in no bar.
                    </p>
                  )}
                </>
              ) : (
                <p className="py-12 text-center text-sm text-muted">No works recorded in the current view.</p>
              )}
            </ChartCard>

            {/* WHAT PACKING COSTS, AND WHERE IT COSTS MORE - weighted, so one
                light batch with an ordinary cost cannot own the chart. */}
            <ChartCard title="Packing cost per kg, by works" help={LOGISTICS_HELP.packingCostPerKg}>
              {data.costPerKgByWorks.rows.length > 0 ? (
                <>
                  <RankedBar data={data.costPerKgByWorks.rows} category="label" value="value"
                    height={280} unit="PKR / kg" invertColor
                    tooltip={(row) =>
                      'PKR ' + Number(row.value).toFixed(2) + ' / kg \u2014 '
                      + money(Number(row.cost)) + ' over ' + tonnes(Number(row.weight_kg))
                      + ', ' + count(Number(row.basis), 'batch')} />
                  <p className="mt-3 text-[11px] leading-snug text-muted">
                    Total cost over total weight, per works &mdash; not the average of each
                    batch&rsquo;s own rate, which a few light batches would dominate.{' '}
                    {data.costPerKgByWorks.overall != null && (
                      <>Blended, these pack at PKR {data.costPerKgByWorks.overall.toFixed(2)} / kg. </>
                    )}
                    Rests on {count(data.costPerKgByWorks.comparable_batches, 'batch')} of{' '}
                    {data.costPerKgByWorks.batches.toLocaleString()} &mdash; the rest record no
                    cost, no weight, or a cost of zero, which is an unfilled cell rather than
                    free packing. Hover a bar for the batches behind it.
                  </p>
                </>
              ) : (
                <p className="py-12 text-center text-sm text-muted">
                  No batch in this view carries both a packing cost and a weight.
                </p>
              )}
            </ChartCard>
          </div>

          {/* THE TWO RATE TILES, READ AS A TREND. Same rule, same
              population, so the chart cannot disagree with the tiles — see
              calculations.packing_on_time_trend. */}
          <ChartCard title="On-time vs delayed packing, by month"
            help={LOGISTICS_HELP.packingOnTimeTrend}>
            {data.onTimeTrend.length > 0 ? (
              <>
                <OnTimeTrend height={300}
                  data={data.onTimeTrend.map(
                    (r) => ({ ...r, label: monthLabel(String(r.label)) }))} />
                <p className="mt-3 text-[11px] leading-snug text-muted">
                  {count(data.onTimeTrend.reduce((n, r) => n + r.measured, 0), 'packing line')}
                  {' '}across {count(data.onTimeTrend.length, 'month')}. The two lines are
                  mirrors &mdash; every measurable line is either on time or late, so the
                  pair sums to 100% in every month; the gap between them is the thing to
                  watch. A line with no target packing date has no verdict and is in no
                  month.
                  {data.onTimeTrend.some((r) => r.measured < THIN_MONTH) && (
                    <> {count(data.onTimeTrend.filter((r) => r.measured < THIN_MONTH).length,
                      'month')} rest on fewer than {THIN_MONTH} lines and are drawn hollow:
                      one late line moves them a long way.</>
                  )}
                </p>
              </>
            ) : (
              <p className="py-12 text-center text-sm text-muted">
                No packing line in this view carries both a packing date and a target.
              </p>
            )}
          </ChartCard>
        </>
      )}
    </div>
  )
}
