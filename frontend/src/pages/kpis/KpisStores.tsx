import { useMemo, useState } from 'react'
import { PageHeader } from '@/components/PageHeader'
import { PeriodFilter, PeriodSummary, EMPTY_PERIOD, type Period } from '@/components/PeriodFilter'
import { SegmentedControl } from '@/components/SegmentedControl'
import { LiveDataState } from '@/components/LiveDataState'
import { useSetPageModule } from '@/components/ActiveModule'
import { useKpisStores } from '@/lib/api/useKpisStores'
import { kpisStoresRefPager, type TabKey } from '@/lib/api/kpisStores'
import { ErrorBoundary, CrashProbe } from '@/components/ErrorBoundary'
import { AboutData } from '@/features/kpis/stores/AboutData'
import { VersionMismatch } from '@/components/VersionMismatch'
import { KPIS_STORES_PAYLOAD_VERSION, isVersionMismatch } from '@/lib/payloadVersion'
import { StoresTab } from '@/features/kpis/stores/StoresTab'

const TABS = [
  { value: 'executive', label: 'Executive Overview' },
  { value: 'foundries', label: 'Foundries' },
  { value: 'machine_shops', label: 'Machine Shops' },
] as const

export function KpisStores() {
  useSetPageModule('inventory')
  const [period, setPeriod] = useState<Period>(EMPTY_PERIOD)
  const [tab, setTab] = useState<TabKey>('executive')
  const filters = useMemo(
    () => ({ date_from: period.from || undefined, date_to: period.to || undefined }),
    [period.from, period.to],
  )
  const { data, isLoading, isFetching, isError, error } = useKpisStores(filters)
  const pager = useMemo(() => kpisStoresRefPager(filters), [filters])

  if (isVersionMismatch(KPIS_STORES_PAYLOAD_VERSION, data)) {
    return (
      <div className="flex min-w-0 flex-col gap-6">
        <PageHeader title="KPIs — Stores" module="inventory" />
        <VersionMismatch />
      </div>
    )
  }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <PageHeader title="KPIs — Stores" module="inventory" />

      <div className="rounded-xl border border-line bg-surface p-4">
        <ErrorBoundary what="The period area" resetKey={`${filters.date_from}|${filters.date_to}|${tab}`}>
        <PeriodFilter period={period} onChange={setPeriod} range={data?.coverage}
          label="Period — stock is today's position; issuance, requisitions and purchases follow the period" />
        {data && (
          <div className="mt-3 flex flex-col gap-2">
            <div className="flex items-start gap-2">
              <div className="min-w-0 flex-1"><PeriodSummary period={data.period} coverage={data.coverage} onJumpToLatest={setPeriod} /></div>
              <AboutData data={data} />
            </div>
            <ErrorBoundary what="The period notes" resetKey={`${filters.date_from}|${filters.date_to}`}>
              <details className="text-xs text-muted">
                <summary className="cursor-pointer font-medium text-ink">Standards</summary>
                <dl className="mt-1 grid grid-cols-1 gap-x-6 gap-y-0.5 sm:grid-cols-2 lg:grid-cols-3">
                  {Object.entries(data.targets ?? {}).map(([key, target]) => (
                    <div key={key} className="flex justify-between gap-3">
                      <dt>{data.kpis?.find((k) => k.key === key)?.name ?? key}</dt>
                      <dd className="text-right font-semibold text-ink">{target}</dd>
                    </div>
                  ))}
                </dl>
              </details>
            </ErrorBoundary>
          </div>
        )}
        </ErrorBoundary>
      </div>

      <div className="max-w-full overflow-x-auto">
        <SegmentedControl options={TABS} value={tab} onChange={setTab} />
      </div>

      <LiveDataState isLoading={isLoading} isFetching={isFetching} isError={isError} error={error} skeleton="dashboard" />

      {/* Hidden while a new period loads, so the previous period's figures are
          never on screen unmarked (same as KPIs -> Imports). */}
      {!isFetching && data && (
        <ErrorBoundary resetKey={`${tab}|${filters.date_from}|${filters.date_to}`}>
          <CrashProbe />
          <div role="region" aria-label={TABS.find((t) => t.value === tab)?.label}>
            <StoresTab data={data} tab={tab} pager={pager} />
          </div>
        </ErrorBoundary>
      )}
    </div>
  )
}
