import { useEffect, useState, type ReactNode } from 'react'
import { Sparkles, Ship, Wallet, Truck, Warehouse, Boxes, Timer, Loader2, type LucideIcon } from 'lucide-react'
import { Card } from '@/components/ui/card'
import { KpiCard } from '@/components/KpiCard'
import { ChartCard } from '@/components/ChartCard'
import { LiveDataState } from '@/components/LiveDataState'
import { RankedBar } from '@/components/charts/RankedBar'
import { StatusBars } from '@/features/imports/StatusBars'
import { PeriodFilter, PeriodSummary, EMPTY_PERIOD, type Period, type ResolvedPeriod, type Coverage } from '@/components/PeriodFilter'
import { DataNotes, type DataNote } from '@/components/DataNotes'
import { Label } from '@/components/ui/label'
import type { DateFieldOption } from '@/lib/api/overviewDashboard'
import { useAuth } from '@/features/auth/AuthContext'
import { money, compactMoney } from '@/lib/format'
import { OVERVIEW_HELP, withBasis } from '@/lib/metricHelp'
import { useOverviewDashboard } from '@/lib/api/useOverviewDashboard'
import { overviewRefPager } from '@/lib/api/dashboardReferences'
import { FactoryTable } from '@/features/overview/FactoryTable'

function countLine(count: number, noun: string, pct?: number | null): string {
  const base = `${count.toLocaleString()} ${noun}${count === 1 ? '' : 's'}`
  return pct != null ? `${base} · ${pct}% of value` : base
}

function ShaftsTab({ active, onChange }: { active: boolean; onChange: (v: boolean) => void }) {
  return (
    <div className="inline-flex rounded-lg border border-line p-0.5" role="tablist">
      {[
        { label: 'All imports', value: false },
        { label: 'Shafts only', value: true },
      ].map((tab) => (
        <button
          key={tab.label}
          type="button"
          role="tab"
          aria-selected={active === tab.value}
          onClick={() => onChange(tab.value)}
          className={`rounded-md px-3 py-1 text-xs font-medium transition-colors ${
            active === tab.value
              ? 'bg-brand-soft text-brand'
              : 'text-muted hover:text-ink'
          }`}
        >
          {tab.label}
        </button>
      ))}
    </div>
  )
}


function greeting(): string {
  const h = new Date().getHours()
  if (h < 12) return 'Good morning'
  if (h < 18) return 'Good afternoon'
  return 'Good evening'
}

function SectionHeader({
  title, icon: Icon, period, onPeriodChange, meta,
  allData = false, fieldOptions, field, onFieldChange, snapshotLabel, children, updating,
}: {
  title: string
  icon: LucideIcon
  period?: Period
  onPeriodChange?: (p: Period) => void
  meta?: { period: ResolvedPeriod | null; data_notes: DataNote[]; coverage?: Coverage }
  fieldOptions?: DateFieldOption[]
  field?: string
  onFieldChange?: (v: string) => void

  snapshotLabel?: string

  children?: ReactNode

  allData?: boolean

  updating?: boolean
}) {
  return (
    <div className="flex flex-col gap-2.5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="flex items-center gap-2 text-sm font-semibold text-ink">
          <Icon size={15} className="text-muted" /> {title}
          {snapshotLabel
            ? <span className="text-xs font-normal text-muted">· {snapshotLabel}</span>
            : meta?.period && <span className="text-xs font-normal text-muted">· {meta.period.label}</span>}
          {updating && (
            <span role="status" aria-live="polite"
              className="inline-flex items-center gap-1 rounded-full bg-brand-soft px-2 py-0.5 text-[0.68rem] font-medium text-brand">
              <Loader2 size={11} className="animate-spin motion-reduce:animate-none" />
              Updating…
            </span>
          )}
        </h2>

        {fieldOptions && onFieldChange && (
          <div className="flex flex-col gap-1.5">
            <Label htmlFor={`${title}-date-field`} className="text-xs">Filter on</Label>
            <select
              id={`${title}-date-field`}
              value={field}
              onChange={(e) => onFieldChange(e.target.value)}
              className="h-8 rounded-lg border border-line bg-surface px-2 text-xs text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
            >
              {fieldOptions.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </div>
        )}
      </div>

      {period && onPeriodChange && (
        <PeriodFilter
          period={period} onChange={onPeriodChange} label="Period" allData={allData}
          range={meta?.coverage
            ? { earliest: meta.coverage.earliest, latest: meta.coverage.latest }
            : undefined}
        />
      )}

      {children}

      {/* What the source actually holds against what the window caught, plus
          the jump to the latest month that has data — so an empty section reads
          as "the data stops in January", never as a confident zero. */}
      {meta?.period && meta?.coverage && (
        <PeriodSummary
          period={meta.period} coverage={meta.coverage}
          onJumpToLatest={onPeriodChange}
        />
      )}

      {meta?.data_notes?.length ? <DataNotes notes={meta.data_notes} /> : null}
    </div>
  )
}


function periodRate(label: string | null | undefined): string {
  if (!label) return "at this period's usage rate"
  return label.includes(' to ')
    ? `at the usage rate over ${label}`
    : `at ${label}'s usage rate`
}

export function OverviewTab() {
  const { user } = useAuth()
  const [importsPeriod, setImportsPeriod] = useState<Period>(EMPTY_PERIOD)
  const [importsField, setImportsField] = useState('eta_works')
  const [purchasesPeriod, setPurchasesPeriod] = useState<Period>(EMPTY_PERIOD)
  const [purchasesField, setPurchasesField] = useState('po_date')
  const [logisticsPeriod, setLogisticsPeriod] = useState<Period>(EMPTY_PERIOD)
  const [logisticsField, setLogisticsField] = useState('etd')
  const [storesPeriod, setStoresPeriod] = useState<Period>(EMPTY_PERIOD)
  const [shaftsOnly, setShaftsOnly] = useState(false)

  const { data, isLoading, isFetching, isError, error } = useOverviewDashboard({
    imports_date_from: importsPeriod.from || undefined,
    imports_date_to: importsPeriod.to || undefined,
    imports_date_field: importsField,
    purchases_date_from: purchasesPeriod.from || undefined,
    purchases_date_to: purchasesPeriod.to || undefined,
    purchases_date_field: purchasesField,
    logistics_date_from: logisticsPeriod.from || undefined,
    logistics_date_to: logisticsPeriod.to || undefined,
    logistics_date_field: logisticsField,
    logistics_all_data: logisticsPeriod.all || undefined,
    stores_date_from: storesPeriod.from || undefined,
    stores_date_to: storesPeriod.to || undefined,
    shafts_only: shaftsOnly,
  })

  const [pending, setPending] = useState<string | null>(null)
  useEffect(() => { if (!isFetching) setPending(null) }, [isFetching])

  const on = <T,>(section: string, set: (v: T) => void) => (value: T) => {
    setPending(section)
    set(value)
  }

  const importsRefs = (key: string) => overviewRefPager(key, {
    date_from: importsPeriod.from, date_to: importsPeriod.to,
    date_field: importsField, shafts_only: shaftsOnly,
  })
  const procurementRefs = (key: string) => overviewRefPager(key, {
    date_from: purchasesPeriod.from, date_to: purchasesPeriod.to,
    date_field: purchasesField,
  })
  const logisticsRefs = (key: string, movement?: string) => overviewRefPager(key, {
    date_from: logisticsPeriod.from, date_to: logisticsPeriod.to,
    all_data: logisticsPeriod.all, date_field: logisticsField, movement,
  })
  const storesRefs = (key: string) => overviewRefPager(key, {
    date_from: storesPeriod.from, date_to: storesPeriod.to,
  })

  const firstName = user?.username?.split(/[.\s_]/)[0] ?? ''

  return (
    <div className="flex flex-col gap-5">
      <Card className="p-6 lg:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="mb-2 inline-flex items-center gap-1.5 rounded-full border border-brand/25 bg-brand-soft px-3 py-1 text-xs font-semibold text-brand">
              <Sparkles size={12} />
              Executive Overview
            </span>
            <h1 className="font-display text-3xl font-extrabold leading-tight tracking-tight text-navy lg:text-4xl">
              {greeting()}{firstName ? `, ${firstName}` : ''}
            </h1>
            <p className="mt-1 max-w-lg text-sm text-muted">
              Imports, procurement, logistics and stores. Each section sets its
              own period, because each depends on a different date — and each
              states where its data is incomplete.
            </p>
          </div>
        </div>


      </Card>

      {/*-----------------------------------------------------
          THE SECTIONS STAY MOUNTED WHILE A REFETCH IS IN FLIGHT.
          `isFetching` is deliberately NOT passed to LiveDataState here, and
          the block below is gated on `data` alone rather than
          `!isFetching && data`.

          WHAT THE OLD GATE DID. Changing any section's period unmounted all
          four sections and put a ~900px skeleton in their place. The page is
          scrolled inside AppLayout's overflow-y-auto pane, so collapsing
          ~2,900px of content to ~900px clamps that pane's scrollTop to its
          new maximum — and remounting restores the height but not the
          position. Measured against scratch_views: changing the Stores
          period from 2,050px down the page put the user back at 0;
          Logistics jumped 1,408px and Purchases 757px. Imports looked fine
          only because it already sits at the top.

          LiveDataState's own note argues the opposite — that stale numbers
          are worse than a skeleton. The word doing the work there is
          UNMARKED. They are marked now: the section whose control fired
          carries an "Updating…" badge until the response lands, so the
          figures are labelled as the previous window's instead of being
          taken away. keepPreviousData (queryOptions.ts) already keeps them
          renderable; this is what finally uses it.

          The first load is unaffected: `isLoading` is true with no data yet,
          so the skeleton still reserves the layout exactly as before.
      -----------------------------------------------------*/}
      <LiveDataState isLoading={isLoading} isError={isError} error={error} skeleton="dashboard" />

      {data && (
        <>
          {/* ---------------------------------------------------- imports */}
          <section className="flex flex-col gap-3">
            <SectionHeader
              title="Imports" icon={Ship}
              period={importsPeriod} onPeriodChange={on('imports', setImportsPeriod)}
              updating={pending === 'imports'}
              meta={data.imports}
              fieldOptions={data.date_field_options.imports}
              field={importsField} onFieldChange={on('imports', setImportsField)}
            >
              <ShaftsTab active={shaftsOnly} onChange={on('imports', setShaftsOnly)} />
            </SectionHeader>
            <div className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] gap-4">
              {/* Value first, count underneath — the SAME layout on all five,
                  so the row can be read across. In Process used to show a bare
                  count, which said 30 consignments were moving without saying
                  whether that was Rs 4m or Rs 400m. */}
              {/* THE SUB LINE IS THE TWO HALVES, not one count. "290
                  consignments" over a value that is a pipeline plus a month's
                  arrivals says nothing about either; "86 in process + 204
                  arrived" is the figure's own arithmetic. */}
              <KpiCard label="Import Value" value={money(data.imports.period_value.value)}
                sub={`${data.imports.period_value.in_process.count.toLocaleString()} in process + ${data.imports.period_value.arrived.count.toLocaleString()} arrived`}
                icon={Wallet}
                refs={data.imports.references.period_value}
                fetchRefs={importsRefs('imports.period_value')}
                help={withBasis(OVERVIEW_HELP.importValue,
                  data.imports.period_value.undated.consignments
                    ? `${data.imports.period_value.undated.consignments} consignments worth ${compactMoney(data.imports.period_value.undated.value)} have no date in this column, so they fall in no period at all.`
                    : undefined)} />
              <KpiCard label="In Process" value={money(data.imports.in_process.value)}
                sub={countLine(data.imports.in_process.count, 'consignment', data.imports.in_process.value_pct)}
                icon={Ship}
                refs={data.imports.references.in_process}
                fetchRefs={importsRefs('imports.in_process')}
                help={OVERVIEW_HELP.importsInProcess} />
              <KpiCard label="Arrived" value={money(data.imports.arrived.value)}
                sub={countLine(data.imports.arrived.count, 'consignment', data.imports.arrived.value_pct)}
                refs={data.imports.references.arrived}
                fetchRefs={importsRefs('imports.arrived')}
                help={OVERVIEW_HELP.importsArrived} />
              {/* NO PERCENTAGE. In Process and Arrived state their share of
                  Import Value and sum to 100%; cancelled consignments are in
                  neither half, so they have no share of it. The count alone
                  is the honest sub line - see the serializer. */}
              <KpiCard label="Cancelled" value={money(data.imports.cancelled.value)}
                sub={countLine(data.imports.cancelled.count, 'consignment')}
                refs={data.imports.references.cancelled}
                fetchRefs={importsRefs('imports.cancelled')}
                help={OVERVIEW_HELP.importsCancelled} />
              <KpiCard label="Delayed" value={money(data.imports.delayed.value)}
                sub={countLine(data.imports.delayed.count, 'consignment')}
                direction={data.imports.delayed.count ? 'up' : null} goodWhen="down"
                refs={data.imports.references.delayed}
                fetchRefs={importsRefs('imports.delayed')}
                help={withBasis(OVERVIEW_HELP.importsDelayed,
                  `More than ${data.imports.delayed.grace_days} days past the required date. Measured on the ${data.imports.delayed.basis} consignments carrying both dates${data.imports.delayed.delay_pct != null ? ` — ${data.imports.delayed.delay_pct}% of them` : ''}.`)} />
            </div>

            {/* WHERE EVERYTHING IS, ALL TIME. It replaced a six-stage chart
                of the consignments whose date fell in the selected period —
                which made the shape of the pipeline depend on which month was
                chosen, and a pipeline does not have months. Every status
                except the cancelled exit, in the order goods move, so a stage
                nothing ever reaches prints a zero rather than vanishing.
                Arrived at Works is every arrival ever and is expected to
                dwarf the rest. */}
            {data.imports.by_status.length > 0 && (
              <ChartCard title={shaftsOnly ? 'Shafts by status' : 'Imports by status'}>
                {/* StatusBars, not RankedBar: RankedBar sorts its rows by
                    value, which is right for "which supplier is biggest" and
                    wrong for a pipeline — the stages must stay in the order
                    goods move in. It is the same component the Imports screen
                    draws its own status charts with, so the two cannot end up
                    ordering or labelling the stages differently. */}
                <StatusBars rows={data.imports.by_status} height={320} />
                <p className="mt-2 text-xs text-muted">
                  All time; does not follow the period. Arrived at Works counts every
                  arrival ever, so it is far longer than the stages still in flight.
                </p>
              </ChartCard>
            )}
          </section>

          {/* ----------------------------------------------- procurement */}
          <section className="flex flex-col gap-3">
            <SectionHeader
              title="Purchases" icon={Wallet}
              period={purchasesPeriod} onPeriodChange={on('procurement', setPurchasesPeriod)}
              updating={pending === 'procurement'}
              meta={data.procurement}
              fieldOptions={data.date_field_options.purchases}
              field={purchasesField} onFieldChange={on('procurement', setPurchasesField)}
            />
            {/* Categories is gone: it counted the bars in the chart directly
                below it, which is not a KPI. */}
            <div className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] gap-4">
              <KpiCard label="Procurement Value" value={money(data.procurement.period_value.value)}
                sub={countLine(data.procurement.period_value.orders, 'order')}
                icon={Wallet} refs={data.procurement.references.period_value}
                fetchRefs={procurementRefs('procurement.period_value')}
                help={OVERVIEW_HELP.procurementValue} />
              <KpiCard label="Delay Rate"
                value={data.procurement.delay.delay_pct != null ? `${data.procurement.delay.delay_pct}%` : '—'}
                direction={data.procurement.delay.late_orders ? 'up' : null} goodWhen="down"
                refs={data.procurement.references.delay}
                fetchRefs={procurementRefs('procurement.delay')}
                help={withBasis(OVERVIEW_HELP.procurementDelay,
                  `${data.procurement.delay.late_orders.toLocaleString()} late of ${data.procurement.delay.basis.toLocaleString()} orders with a required date.`)} />
              <KpiCard label="Average Cycle Time"
                value={data.procurement.cycle_time.store_to_purchase_days != null
                  ? `${data.procurement.cycle_time.store_to_purchase_days} days` : '—'}
                sub="store demand to purchase" icon={Timer}
                help={withBasis(OVERVIEW_HELP.cycleTime,
                  `Measured on ${data.procurement.cycle_time.store_to_purchase_basis.toLocaleString()} orders. Order-to-purchase is ${data.procurement.cycle_time.po_to_purchase_days ?? '—'} days.`)} />
            </div>

            {data.procurement.category_split.split.length > 0 && (
              <ChartCard title="Spend by category — top 4 and everything else">
                <RankedBar
                  data={data.procurement.category_split.split.map((c) => ({
                    ...c, label: c.category, count: Math.round(c.share_pct ?? 0),
                  }))}
                  category="label" value="count" valueKey="value"
                  height={220} unit="% of spend" />
                <p className="mt-2 text-xs text-muted">
                  Bars are each category's share of period spend; hover for the rupees.
                  "Other" gathers the remaining {(data.procurement.category_split.split.find((c) => c.category === 'Other')?.categories ?? 0)} categories.
                </p>
              </ChartCard>
            )}
          </section>

          {/* ------------------------------------------------- logistics */}
          <section className="flex flex-col gap-3">
            <SectionHeader
              title="Logistics" icon={Truck}
              period={logisticsPeriod} allData onPeriodChange={on('logistics', setLogisticsPeriod)}
              updating={pending === 'logistics'}
              meta={data.logistics}
              fieldOptions={data.date_field_options.logistics}
              field={logisticsField} onFieldChange={on('logistics', setLogisticsField)}
            />
            <div className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] gap-4">
              {/* The Inbound/Outbound breakdown that used to sit beside this
                  tile moved to the Transport tab itself, windowed on that
                  tab's own filters rather than this section's — see
                  CLAUDE.md's logistics dashboards section. */}
              <KpiCard label="Trucking Cost" value={money(data.logistics.trucking_cost.total)}
                sub="all jobs to date" icon={Truck}
                refs={data.logistics.references.trucking_cost}
                fetchRefs={logisticsRefs('logistics.trucking_cost')}
                help={OVERVIEW_HELP.truckingCost} />
              <KpiCard label="Shipments Handled"
                value={data.logistics.shipments_handled.total.toLocaleString()}
                icon={Ship}
                refs={data.logistics.references.shipments_handled}
                fetchRefs={logisticsRefs('logistics.shipments_handled')}
                help={withBasis(OVERVIEW_HELP.shipmentsHandled,
                  `Only ${data.logistics.shipments_handled.coverage.export_datable.toLocaleString()} of ${data.logistics.shipments_handled.coverage.export_total.toLocaleString()} logistics orders carry this date, so the count covers the dated ones only.`)} />
              {/* Beyond trucking cost, so "logistics" stops reading as a
                  synonym for trucking. */}
              <KpiCard label="Undispatched Packed Tonnage"
                value={`${data.logistics.packed_tonnage.tonnes.toLocaleString()} t`}
                sub={countLine(data.logistics.packed_tonnage.packages, 'package')}
                icon={Boxes}
                help={withBasis(OVERVIEW_HELP.packedTonnage,
                  `Weighed on ${data.logistics.packed_tonnage.basis.toLocaleString()} of ${data.logistics.packed_tonnage.packages.toLocaleString()} packages; the rest record no weight and add nothing.`)} />
              {/* Export is windowed like everything else here. LOCAL IS NOT,
                  and its label says so on its face: not one local order carries
                  a business date, so a windowed local count is zero in every
                  period there has ever been. All-time is the only basis on
                  which it says anything, and two bases shown visibly beat two
                  bases shown silently. */}
              <KpiCard label="Export Orders"
                value={data.logistics.order_types.export.toLocaleString()}
                icon={Ship}
                refs={data.logistics.references.export_orders}
                fetchRefs={logisticsRefs('logistics.export_orders')}
                help={OVERVIEW_HELP.exportOrders} />
              <KpiCard label="Local Orders (all time)"
                value={data.logistics.order_types.all_time.local.toLocaleString()}
                sub="not period-filtered"
                icon={Truck}
                refs={data.logistics.references.local_orders}
                fetchRefs={logisticsRefs('logistics.local_orders')}
                help={OVERVIEW_HELP.localOrders} />
              <KpiCard label="Transit Time"
                value={data.logistics.transit_time.days != null
                  ? `${data.logistics.transit_time.days} days` : '—'}
                sub="sailing to arrival" icon={Timer}
                help={withBasis(OVERVIEW_HELP.transitTime,
                  `Measured on the ${data.logistics.transit_time.basis.toLocaleString()} orders recording both an ETD and an arrival date.`)} />
            </div>
          </section>

          {/* ---------------------------------------------------- stores */}
          <section className="flex flex-col gap-3">
            {/* Stores has no date column at all — it is today's position — so
                it gets no period filter, and says so instead of offering one
                that would do nothing. */}
            <SectionHeader
              title="Stores" icon={Warehouse}
              period={storesPeriod} onPeriodChange={on('stores', setStoresPeriod)}
              updating={pending === 'stores'}
              meta={data.stores}
              snapshotLabel="stock is today's position; the period applies to issuance"
            />
            <div className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] gap-4">
              <KpiCard label="Stock Value" value={money(data.stores.stock_value.stock_value)}
                sub={`${data.stores.stock_value.items.toLocaleString()} stock positions`}
                icon={Warehouse} refs={data.stores.references.stock_value}
                fetchRefs={storesRefs('stores.stock_value')}
                help={OVERVIEW_HELP.stockValue} />
              {/* The sub-line names the PERIOD, because the figure follows it
                  now. It used to read "at the last 12 months' usage" while the
                  Issued tile beside it showed the selected window — the same
                  caption-against-divisor mismatch that put days-of-stock into
                  one shared module to begin with. */}
              <KpiCard label="Stock Days"
                value={data.stores.stock_days.total_days_of_stock != null
                  ? `${data.stores.stock_days.total_days_of_stock}` : '—'}
                sub={data.stores.stock_days.effective_days != null
                  ? periodRate(data.stores.period?.label)
                  : 'no issuance in this period'}
                icon={Timer}
                help={withBasis(OVERVIEW_HELP.stockDays, data.stores.stock_days.basis)} />
              {/* Replaces the old "Stores holding stock" count, which changed
                  about once a year and said nothing about how the stores run.
                  Same layout as Stock Value: money on top, the item count under
                  it, both for the window in the section header. */}
              <KpiCard label="Issued" value={money(data.stores.issuance.value)}
                sub={countLine(data.stores.issuance.items, 'item')}
                icon={Boxes}
                refs={data.stores.references.issuance}
                fetchRefs={storesRefs('stores.issuance')}
                help={withBasis(OVERVIEW_HELP.issued,
                  `${data.stores.issuance.lines.toLocaleString()} issuance lines in ${data.stores.period?.label ?? 'the period'}, over ${data.stores.issuance.items.toLocaleString()} distinct item codes.`)} />
              <KpiCard label="Dead Stock" value={money(data.stores.dead_stock.value)}
                sub={`${data.stores.dead_stock.items.toLocaleString()} stock positions · ${data.stores.dead_stock.value_pct ?? 0}% of value`}
                direction={data.stores.dead_stock.items ? 'up' : null} goodWhen="down"
                refs={data.stores.references.dead_stock}
                fetchRefs={storesRefs('stores.dead_stock')}
                help={withBasis(OVERVIEW_HELP.deadStock,
                  data.stores.dead_stock.exceeds_history
                    ? `The ${data.stores.dead_stock.threshold_days}-day threshold reaches further back than the ${data.stores.dead_stock.history_days} days of issuance history, so this really means "never issued in the data we hold".`
                    : `No issuance in ${data.stores.dead_stock.threshold_days} days, against ${data.stores.dead_stock.history_days} days of history.`)} />
            </div>

            {/* Replaces "Stock value by store" and "Stock days by store".
                Two bar charts plotted one figure each; this shows every
                per-factory figure at once and can be read across a row or
                down a column. */}
            <ChartCard title="By factory">
              <FactoryTable data={data.stores.by_factory}
                periodLabel={data.stores.period?.label ?? null} />
            </ChartCard>
          </section>
        </>
      )}
    </div>
  )
}
