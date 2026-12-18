import { useState } from 'react'
import { PageHeader } from '@/components/PageHeader'
import { useSetPageModule } from '@/components/ActiveModule'
import { LiveDataState } from '@/components/LiveDataState'
import { SegmentedControl } from '@/components/SegmentedControl'
import { MultiSelectFilter } from '@/components/MultiSelectFilter'
import { PeriodFilter, PeriodSummary, EMPTY_PERIOD, type Period } from '@/components/PeriodFilter'
import { ErrorBoundary, CrashProbe } from '@/components/ErrorBoundary'
import { Insight } from '@/features/kpis/Insight'
import { ImportsTiles } from '@/features/kpis/imports/ImportsTiles'
import {
  LeadBars, OnTimeByMonth, PipelineChart, TransitByCountry,
} from '@/features/kpis/imports/ImportsCharts'
import type { RefBinder } from '@/features/kpis/imports/refBinding'
import { RecentDelayedTable, SupplierTable } from '@/features/kpis/imports/ImportsTables'
import { useKpisImports } from '@/lib/api/useKpisImports'
import { kpisImportsRefPager, type ImportsTabKey } from '@/lib/api/kpisImports'
import type { CardTone } from '@/components/cardTone'
import { VersionMismatch } from '@/components/VersionMismatch'
import { KPIS_IMPORTS_PAYLOAD_VERSION, isVersionMismatch } from '@/lib/payloadVersion'

const TABS = [
  { value: 'all', label: 'All imports' },
  { value: 'shafts', label: 'Shafts' },
] as const

export function KpisImports() {
  useSetPageModule('imports')
  const [period, setPeriod] = useState<Period>(EMPTY_PERIOD)
  const [tabKey, setTabKey] = useState<ImportsTabKey>('all')
  const [country, setCountry] = useState<string[]>([])
  const [supplier, setSupplier] = useState<string[]>([])

  const query = {
    date_from: period.from || undefined,
    date_to: period.to || undefined,
    country,
    supplier,
  }
  const { data, isLoading, isFetching, isError, error } = useKpisImports(query)

  const shafts = tabKey === 'shafts'
  const tone: CardTone = shafts ? 'info' : undefined
  const tab = data?.tabs?.[tabKey]
  const bind: RefBinder = (key) => ({
    refs: tab!.refs[key],
    fetchPage: kpisImportsRefPager(tabKey, key, query),
  })

  const common = data && tab ? { data, tab, shafts, tone, bind } : null

  if (isVersionMismatch(KPIS_IMPORTS_PAYLOAD_VERSION, data)) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="KPIs — Imports" subtitle="On-time delivery, delay, lead time and pipeline" module="imports" />
        <VersionMismatch />
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="KPIs — Imports" subtitle="On-time delivery, delay, lead time and pipeline" module="imports" />

      <div className="rounded-xl border border-line bg-surface p-4">
        <ErrorBoundary what="The period area" resetKey={`${query.date_from}|${query.date_to}|${tabKey}`}>
        <div className="flex flex-wrap items-end gap-3">
          <PeriodFilter period={period} onChange={setPeriod} range={data?.coverage} label="Reporting period" />
          <MultiSelectFilter label="Country" options={data?.countries ?? []} value={country} onChange={setCountry} />
          <MultiSelectFilter label="Supplier" options={data?.suppliers ?? []} value={supplier} onChange={setSupplier} />
        </div>
        {data && (
          <div className="mt-3">
            <PeriodSummary period={data.period} coverage={data.coverage} onJumpToLatest={setPeriod} />
          </div>
        )}
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <SegmentedControl options={TABS} value={tabKey} onChange={setTabKey} />
          <p className="text-xs text-muted">
            {shafts
              ? 'Unit: pieces. Counts are shaft pieces and averages are piece-weighted.'
              : 'Unit: consignments. Each consignment counts once.'}
          </p>
        </div>
        <p className="mt-2 text-xs text-muted">
          Arrived in the period = Arrived at Works with line ETA Works in the period (the Imports hero’s rule).
        </p>
        </ErrorBoundary>
      </div>

      <LiveDataState isLoading={isLoading} isFetching={isFetching} isError={isError} error={error} skeleton="dashboard" />

      {!isFetching && data && tab && common && (
        <ErrorBoundary resetKey={`${tabKey}|${query.date_from}|${query.date_to}|${country.join(',')}|${supplier.join(',')}`}>
          <CrashProbe />
          <ImportsTiles data={data} tab={tab} shafts={shafts} bind={bind} />

          <section aria-label="Delivery trends" className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <OnTimeByMonth {...common} />
            <TransitByCountry {...common} />
            <LeadBars {...common} title="Lead time by country (days)" rows={tab.lead_by_country ?? []}
              refKey="lead_country" scope="country" />
            <LeadBars {...common} title="Lead time by supplier, top 10 by arrivals (days)"
              rows={(tab.lead_by_supplier ?? []).slice(0, 10)} refKey="lead_supplier" scope="supplier" />
          </section>

          <section aria-label="Pipeline and suppliers" className="flex flex-col gap-4">
            <PipelineChart {...common} />
            <SupplierTable data={data} rows={tab.suppliers ?? []} unit={tab.unit} shafts={shafts} tone={tone} />
          </section>

          <section aria-label="Insights and delayed shipments" className="flex flex-col gap-4">
            {tab.insights.length > 0 && (
              <div>{tab.insights.map((t, i) => <Insight key={i} text={t} />)}</div>
            )}
            <RecentDelayedTable data={data} rows={tab.recent_delayed ?? []} shaftOnly={tab.delayed_shaft_only} shafts={shafts} tone={tone} />
          </section>
        </ErrorBoundary>
      )}
    </div>
  )
}
