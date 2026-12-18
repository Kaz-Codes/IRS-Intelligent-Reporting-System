import { useState } from 'react'
import { FilterBar } from '@/components/FilterBar'
import { MultiSelectFilter } from '@/components/MultiSelectFilter'
import { DateRangeFilter } from '@/components/DateRangeFilter'
import { Disclosure } from '@/components/Disclosure'
import { KpiCard } from '@/components/KpiCard'
import { KpiGrid } from '@/components/KpiGrid'
import { ChartCard } from '@/components/ChartCard'
import { MonthlyLines } from '@/components/charts/MonthlyLines'
import { GroupedBars } from '@/components/charts/GroupedBars'
import { MovementPie } from '@/components/charts/MovementPie'
import { LiveDataState } from '@/components/LiveDataState'
import { Donut } from '@/components/charts/Donut'
import { RankedBar } from '@/components/charts/RankedBar'
import { money, count, monthLabel } from '@/lib/format'
import { BRAND, GOLD, CHART_SEQUENCE } from '@/theme/tokens'
import { useTheme } from '@/theme/ThemeContext'
import { PeriodFilter, PeriodSummary, EMPTY_PERIOD, type Period } from '@/components/PeriodFilter'
import { DataNotes } from '@/components/DataNotes'
import { Label } from '@/components/ui/label'
import { LOGISTICS_HELP } from '@/lib/metricHelp'
import { logisticsRefPager } from '@/lib/api/dashboardReferences'
import { useDebounced } from '@/lib/useDebounced'
import { useTransportDashboard } from '@/lib/api/useLogisticsDashboard'


export function TransportView() {
  const [status, setStatus] = useState<string[]>([])
  const [movementType, setMovementType] = useState<string[]>([])
  const [paymentStatus, setPaymentStatus] = useState<string[]>([])
  const [customer, setCustomer] = useState<string[]>([])
  const [province, setProvince] = useState<string[]>([])
  const [transporter, setTransporter] = useState<string[]>([])
  const [source, setSource] = useState<string[]>([])
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [search, setSearch] = useState('')
  const [period, setPeriod] = useState<Period>(EMPTY_PERIOD)
  const [dateField, setDateField] = useState('etd')

  const debouncedSearch = useDebounced(search)

  const { data, isLoading, isFetching, isError, error } = useTransportDashboard({
    status, movement_type: movementType, payment_status: paymentStatus,
    customer, province, transporter, source,
    exec_from: dateFrom || undefined, exec_to: dateTo || undefined,
    search: debouncedSearch.trim() || undefined,
    date_from: period.from || undefined,
    date_to: period.to || undefined,
    all_data: period.all || undefined,
    date_field: dateField,
  })

  const refs = data?.references

  const pager = (key: string) => logisticsRefPager(key, {
    tab: 'transport',
    status, movement_type: movementType, source, payment_status: paymentStatus,
    transporter, exec_from: dateFrom, exec_to: dateTo,
    search: debouncedSearch.trim(),
    date_from: period.from, date_to: period.to, all_data: period.all, date_field: dateField,
  })

  const kpis = data?.kpis
  const { colors } = useTheme()

  const monthly = (data?.byMonth.rows ?? []).map(
    (r) => ({ ...r, label: monthLabel(String(r.label)) }))
  const freightBasis = monthly.reduce((n, r) => n + (Number(r.freight_basis) || 0), 0)
  const movementSeries = (which: 'trips_key' | 'freight_key') =>
    (data?.byMonth.movements ?? []).map((m) => ({
      key: m[which],
      name: m.name,
      colour: movementColour(m.name),
    }))

  function movementColour(name: string): string {
    const order = (data?.byMonth.movements ?? []).map((m) => m.name)
    const extras = (data?.freightByMovement ?? [])
      .map((f) => f.movement_type)
      .filter((n) => !order.includes(n))
    const i = [...order, ...extras].indexOf(name)
    return CHART_SEQUENCE[(i < 0 ? 0 : i) % CHART_SEQUENCE.length]
  }

  const BILTY_COLOURS: Record<string, string> = {
    Cleared: colors.healthy,
    'Not cleared (IRS pays)': colors.risk,
  }
  const biltySeries = (data?.biltyStatus.states ?? []).map((st, i) => ({
    key: st.key,
    name: st.name,
    colour: BILTY_COLOURS[st.name] ?? CHART_SEQUENCE[(i + 2) % CHART_SEQUENCE.length],
  }))

  const savings = (data?.savingsByMonth.rows ?? []).map(
    (r) => ({ ...r, label: monthLabel(String(r.label)) }))
  const savingsSeries = (data?.savingsByMonth.movements ?? []).map((m) => ({
    key: m.savings_key,
    name: m.name,
    colour: movementColour(m.name),
  }))

  const movementSlices = (data?.freightByMovement ?? []).map((f) => ({
    name: f.movement_type,
    trips: f.jobs,
    freight: f.actual_freight,
    colour: movementColour(f.movement_type),
  }))

  const freightFor = (kind: string) =>
    data?.freightByMovement.find((m) => m.movement_type === kind)?.actual_freight ?? 0
  const jobsFor = (kind: string) =>
    data?.freightByMovement.find((m) => m.movement_type === kind)?.jobs ?? 0

  return (
    <div className="flex flex-col gap-6">
      {/* The window, and which date it means — the same control, wording and
          "jump to the latest month with data" as every other dashboard. */}
      <div className="rounded-xl border border-line bg-surface p-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <PeriodFilter period={period} onChange={setPeriod} range={data?.coverage} allData
            label="Reporting period" />
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="transport-date-field" className="text-xs">Filter on</Label>
            <select
              id="transport-date-field"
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

      <FilterBar search={{ value: search, onChange: setSearch, placeholder: 'Search by customer, transporter, or destination…' }}>
        <DateRangeFilter label="Execution Date" from={dateFrom} to={dateTo} onFromChange={setDateFrom} onToChange={setDateTo} />
        <MultiSelectFilter label="Movement Type" options={data?.movementTypes ?? []} value={movementType} onChange={setMovementType} />
        {(data?.customers.length ?? 0) > 0 && (
          <MultiSelectFilter label="Customer" options={data?.customers ?? []} value={customer} onChange={setCustomer} />
        )}
        {(data?.provinces.length ?? 0) > 0 && (
          <MultiSelectFilter label="Province" options={data?.provinces ?? []} value={province} onChange={setProvince} />
        )}
        <MultiSelectFilter label="Transporter" options={data?.transporters ?? []} value={transporter} onChange={setTransporter} />
        <MultiSelectFilter label="Operational Status" options={data?.statuses ?? []} value={status} onChange={setStatus} />
      </FilterBar>

      <Disclosure title="More filters — Payment Terms, Source">
        <div className="flex flex-wrap gap-4 pb-4">
          <div className="w-56">
            <MultiSelectFilter label="Payment Terms" options={data?.paymentStatuses ?? []} value={paymentStatus} onChange={setPaymentStatus} />
          </div>
          <div className="w-56">
            <MultiSelectFilter label="Source" options={data?.sources ?? []} value={source} onChange={setSource} />
          </div>
        </div>
      </Disclosure>

      <LiveDataState isLoading={isLoading} isFetching={isFetching} isError={isError} error={error} skeleton="dashboard" />

      {!isFetching && data && kpis && refs && (
        <>
          {data.dataNotes.length > 0 && <DataNotes notes={data.dataNotes} />}

          <KpiGrid>
            <KpiCard label="Trucking Trips" value={kpis.jobs_shown.toLocaleString()}
              refs={refs.jobs} fetchRefs={pager('jobs')}
              help={LOGISTICS_HELP.jobs} />
            <KpiCard label="Delivered" value={`${kpis.delivered}`}
              direction={kpis.delivered ? 'up' : null} goodWhen="up"
              refs={refs.delivered} fetchRefs={pager('delivered')}
              help={LOGISTICS_HELP.jobsDelivered} />
            <KpiCard label="In Progress" value={`${kpis.in_progress}`}
              refs={refs.in_progress} fetchRefs={pager('in_progress')}
              help={LOGISTICS_HELP.jobsDelivered} />
            <KpiCard label="Total Savings" value={kpis.total_savings ? money(kpis.total_savings) : '—'}
              refs={refs.jobs} fetchRefs={pager('jobs')}
              help={LOGISTICS_HELP.savings} />
            {/* Total Freight Cost lives on the Overview only now ("Trucking
                Cost", all jobs to date) — these three are this tab's own
                figures, windowed on THIS tab's own filters, which is why
                they're a different number from the Overview's by design. */}
            <KpiCard label="Inbound Freight" value={money(freightFor('Inbound'))}
              sub={`${jobsFor('Inbound')} trip${jobsFor('Inbound') === 1 ? '' : 's'}`}
              refs={refs.inbound} fetchRefs={pager('inbound')}
              help={LOGISTICS_HELP.inboundFreight} />
            <KpiCard label="Outbound Freight" value={money(freightFor('Outbound'))}
              sub={`${jobsFor('Outbound')} trip${jobsFor('Outbound') === 1 ? '' : 's'}`}
              refs={refs.outbound} fetchRefs={pager('outbound')}
              help={LOGISTICS_HELP.outboundFreight} />
            <KpiCard label="Intrafactory Freight" value={money(freightFor('Intrafactory'))}
              sub={`${jobsFor('Intrafactory')} trip${jobsFor('Intrafactory') === 1 ? '' : 's'}`}
              refs={refs.intrafactory} fetchRefs={pager('intrafactory')}
              help={LOGISTICS_HELP.intrafactoryFreight} />
          </KpiGrid>

          {/* THE ONLY CUTS ON THIS TAB WITH TIME IN THEM. Everything else
              here is a count with no time, and KPIs -> Transport charts the
              savings PERCENTAGE by month rather than how much ran or what
              it cost.

              LINES FOR THE TOTALS, BECAUSE THE X AXIS IS TIME. They were
              bars; bars invite comparing one month against another as
              separate quantities, where a line says it is the same
              quantity moving.

              GROUPED BARS FOR THE SPLITS — one bar per movement type,
              side by side in each month. Lines left the reader adding
              three series up; a STACK fixed that but put every segment
              bar one on a floating baseline, so comparing inbound against
              outbound meant comparing two segments starting at different
              heights. Side by side they share the axis, which is what the
              question "by movement type" actually asks. The month total
              is no longer a bar height, so it moves to the tooltip — and
              the two total charts above carry it as their whole subject.

              TRIPS AND FREIGHT ARE NEVER IN ONE FRAME. They shipped once as
              a combo chart with two axes; trips run in the hundreds and
              freight in the millions, so the scales have nothing to do with
              each other and a shared frame invites reading a correlation
              into the gap. Four cards, four honest axes. */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {monthly.length > 0 ? (
              <>
                <ChartCard title="Trips by month" help={LOGISTICS_HELP.tripsByMonth}>
                  <MonthlyLines data={monthly} x="label" unit="Trips"
                    series={[{ key: 'trips', name: 'Trips', colour: BRAND }]}
                    format={(n) => count(n, 'trip')} />
                  <p className="mt-3 text-[11px] leading-snug text-muted">
                    {count(data.byMonth.trips, 'trip')} across{' '}
                    {count(monthly.length, 'month')}, by execution date.
                    {data.byMonth.undated > 0 && (
                      <> {count(data.byMonth.undated, 'trip')} carry no execution
                        date and are in no month.</>
                    )}
                  </p>
                </ChartCard>

                <ChartCard title="Freight by month" help={LOGISTICS_HELP.freightByMonth}>
                  <MonthlyLines data={monthly} x="label" unit="PKR"
                    series={[{ key: 'freight', name: 'Freight', colour: GOLD }]}
                    format={(n) => money(n)}
                    note={(row) => {
                      const trips = Number(row.trips) || 0
                      const basis = Number(row.freight_basis) || 0
                      return basis < trips ? `over ${basis} of ${trips} trips` : null
                    }} />
                  <p className="mt-3 text-[11px] leading-snug text-muted">
                    Actual freight on the trips executed in each month.{' '}
                    {freightBasis < data.byMonth.trips
                      ? `Rests on ${freightBasis.toLocaleString()} of ${data.byMonth.trips.toLocaleString()} trips — the rest record no figure, which is not the same as recording zero.`
                      : 'Every trip in view records a figure.'}
                  </p>
                </ChartCard>

                {/* THE SAME TWO FIGURES, SPLIT BY FLOW. Read together they
                    carry the finding neither total shows: intrafactory is
                    most of the TRIPS and the least of the MONEY. */}
                <ChartCard title="Trips by month, by movement type"
                  help={LOGISTICS_HELP.tripsByMovementMonth}>
                  <GroupedBars data={monthly} x="label" unit="Trips" caption="by month"
                    series={movementSeries('trips_key')}
                    format={(n) => count(n, 'trip')} />
                </ChartCard>

                <ChartCard title="Freight by month, by movement type"
                  help={LOGISTICS_HELP.freightByMovementMonth}>
                  <GroupedBars data={monthly} x="label" unit="PKR" caption="by month"
                    series={movementSeries('freight_key')}
                    format={(n) => money(n)} />
                </ChartCard>

                {/* SAVINGS SHARE A ROW OF THEIR OWN, below the four above
                    rather than interleaved with them. They rest on a
                    different population — only the 249 trips with a truck
                    carrying BOTH a quote and a cost — so putting one of
                    them beside a trips or freight card would invite a
                    reader to take the two for one basis. Their own row
                    keeps that boundary visible. */}
                {savings.length > 0 && (
                  <>
                    <ChartCard title="Savings by month"
                      help={LOGISTICS_HELP.savingsByMonth}>
                      <MonthlyLines data={savings} x="label" unit="PKR"
                        series={[{ key: 'savings', name: 'Savings', colour: BRAND }]}
                        format={(n) => money(n)}
                        note={(row) => `over ${count(Number(row.trips) || 0, 'comparable trip')}`} />
                      <p className="mt-3 text-[11px] leading-snug text-muted">
                        Quoted freight minus actual, compared per truck and summed by
                        month. {money(data.savingsByMonth.total)} over{' '}
                        {count(data.savingsByMonth.trips, 'trip')} of{' '}
                        {kpis.jobs_shown.toLocaleString()} — the rest have no truck
                        carrying both a quote and a cost, and a zero on either side is
                        an unfilled cell rather than a figure. A dip below the axis is
                        a month that ran over quote.
                      </p>
                    </ChartCard>

                    <ChartCard title="Savings by month, by movement type"
                      help={LOGISTICS_HELP.savingsByMovementMonth}>
                      <GroupedBars data={savings} x="label" unit="PKR" caption="by month"
                        series={savingsSeries} format={(n) => money(n)} />
                      <p className="mt-3 text-[11px] leading-snug text-muted">
                        Intrafactory is absent by construction, not missing: its sheet
                        carries a single freight column, so an intra trip has no quote
                        to compare against and can never appear here.
                      </p>
                    </ChartCard>
                  </>
                )}
              </>
            ) : (
              <ChartCard title="Trips and freight by month">
                <p className="py-12 text-center text-sm text-muted">
                  No trip in this view carries an execution date.
                </p>
              </ChartCard>
            )}
          </div>

          {/* FOUR CARDS, NOT A TABBED ONE. Three of these lived behind a
              tab switcher in an "Insights" card, which meant two of the
              three were always hidden and the card's title said nothing
              about what was in it. They are four different cuts of the
              same trips and are worth reading together; side by side, a
              reader can see that the biggest transporter and the biggest
              movement type are not the same story. */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <ChartCard title="By Tracking Status">
              {kpis.jobs_shown > 0 && data.statusSplit.length > 0 ? (
                <Donut labels={data.statusSplit.map((s) => s.label)}
                  values={data.statusSplit.map((s) => s.value)}
                  height={300} hideSliceLabels />
              ) : (
                <p className="py-12 text-center text-sm text-muted">No trips match the current filter.</p>
              )}
            </ChartCard>

            <ChartCard title="By Movement Type" help={LOGISTICS_HELP.byMovementType}>
              {movementSlices.length > 0 ? (
                <MovementPie data={movementSlices} height={300} />
              ) : (
                <p className="py-12 text-center text-sm text-muted">No trips match the current filter.</p>
              )}
            </ChartCard>

            <ChartCard title="By Transporter">
              {kpis.jobs_shown > 0 && data.byTransporter.length > 0 ? (
                <RankedBar data={data.byTransporter} category="label" value="value"
                  height={300} unit="Trips" />
              ) : (
                <p className="py-12 text-center text-sm text-muted">No transporter named in the current view.</p>
              )}
            </ChartCard>

            <ChartCard title="By Payment Terms">
              {data.byPaymentStatus.length > 0 ? (
                <Donut
                  labels={data.byPaymentStatus.map((s) => s.label)}
                  values={data.byPaymentStatus.map((s) => s.value)}
                  height={300}
                  hideSliceLabels
                />
              ) : (
                <p className="py-12 text-center text-sm text-muted">No payment data in the current view.</p>
              )}
            </ChartCard>

            {/* BILL / BILTY CLEARANCE, PER TRIP — and per trip is the only
                unit there is: the status column lives on the trip, no
                vehicle table carries an equivalent, and every live trip
                has exactly one vehicle. A per-vehicle chart could only
                restate this one.

                IT SPANS THE ROW because it is the fifth card in a grid of
                two, and a lone half-width card beside a gap reads as
                something failing to load. It also sits next to Payment
                Terms on purpose: that column is what decides whether a
                trip has a IRS bill to chase at all. */}
            <ChartCard title="Bill / Bilty Clearance" className="lg:col-span-2"
              help={LOGISTICS_HELP.biltyStatus}>
              {data.biltyStatus.by_movement.length > 0 ? (
                <>
                  <GroupedBars data={data.biltyStatus.by_movement} x="label"
                    unit="Trips" caption="by movement type" height={300}
                    series={biltySeries} format={(n) => count(n, 'trip')} />
                  <p className="mt-3 text-[11px] leading-snug text-muted">
                    {data.biltyStatus.cleared_pct != null ? (
                      <><strong className="font-semibold text-ink">
                        {data.biltyStatus.cleared_pct}% cleared</strong>{' '}
                      — {count(data.biltyStatus.cleared, 'trip')} of{' '}
                      {count(data.biltyStatus.chased, 'trip')} IRS is billed for. </>
                    ) : null}
                    A trip with nothing recorded counts as not cleared, not as unknown;
                    the other two states have no IRS bill to chase at all. The flows are
                    nothing alike —{' '}
                    {data.biltyStatus.by_movement
                      .filter((r) => r.cleared_pct != null)
                      .map((r) => `${r.label} ${r.cleared_pct}%`)
                      .join(', ')}{' '}
                    of what each is billed for. There is no per-vehicle reading of this
                    — the status is the trip&rsquo;s.
                  </p>
                </>
              ) : (
                <p className="py-12 text-center text-sm text-muted">No trips in the current view.</p>
              )}
            </ChartCard>
          </div>
        </>
      )}
    </div>
  )
}
