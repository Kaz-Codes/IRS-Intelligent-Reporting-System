import { useState } from 'react'
import { PageHeader } from '@/components/PageHeader'
import { PeriodFilter, PeriodSummary, EMPTY_PERIOD, type Period } from '@/components/PeriodFilter'
import { LiveDataState } from '@/components/LiveDataState'
import { useSetPageModule } from '@/components/ActiveModule'
import { useKpisPurchases } from '@/lib/api/useKpisPurchases'
import { PurchasesKpis } from '@/features/kpis/purchases/PurchasesKpis'


export function KpisPurchases() {
  useSetPageModule('purchases')
  const [period, setPeriod] = useState<Period>(EMPTY_PERIOD)

  const { data, isLoading, isFetching, isError, error } = useKpisPurchases({
    date_from: period.from || undefined,
    date_to: period.to || undefined,
    all_data: period.all || undefined,
  })

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <PageHeader title="KPIs — Purchases" module="purchases" />

      <div className="rounded-xl border border-line bg-surface p-4">
        <PeriodFilter period={period} onChange={setPeriod} range={data?.coverage} allData
          label="Period — orders are counted by their purchase date" />
        {data && data.coverage && (
          <div className="mt-3">
            <PeriodSummary period={data.period} coverage={data.coverage} onJumpToLatest={setPeriod} />
          </div>
        )}
      </div>

      <LiveDataState isLoading={isLoading} isError={isError} error={error} />

      {/* `!isFetching` and not just `!isLoading`: while a new period loads, the
          previous period's figures must not sit on screen unmarked. The same
          rule as every other KPIs page. */}
      {data && !isFetching && <PurchasesKpis data={data} />}
    </div>
  )
}
