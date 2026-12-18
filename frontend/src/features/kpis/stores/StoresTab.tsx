import { StoreKpiCard, type RefPagerFactory } from './StoreKpiCard'
import { SegmentTab } from './SegmentTab'
import { FactoryCards } from './FactoryCards'
import { BranchByFactory, First90Days, Headline, Movement, PurchaseVsIssuance, Scorecard } from './Sections'
import type { KpisStoresResponse, TabKey } from '@/lib/api/kpisStores'


export function StoresTab({ data, tab, pager }: { data: KpisStoresResponse; tab: TabKey; pager: RefPagerFactory }) {
  if (tab !== 'executive') return <SegmentTab tab={data.segment_tabs?.[tab]} pager={pager} />
  const primary = 'GROUP'
  const scopeKeys = [primary, ...(data.scopes?.[primary]?.codes ?? [])]
  const ctx = { data, tab, scopeKeys, primary, pager }

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <FactoryCards data={data} tab={tab} pager={pager} />
      <Headline data={data} />
      <Scorecard {...ctx} />

      {(data.pillars ?? []).map((pillar) => (
        <section key={pillar} aria-label={pillar} className="flex flex-col gap-3">
          <h3 className="font-display text-base font-semibold text-ink">{pillar}</h3>
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
            {(data.kpis ?? []).filter((k) => k.pillar === pillar).map((k) => (
              <StoreKpiCard key={k.key} kpi={k} tab={tab} scopeKeys={scopeKeys} primary={primary}
                scopes={data.scopes} pager={pager} />
            ))}
          </div>
        </section>
      ))}

      <Movement {...ctx} />
      <PurchaseVsIssuance {...ctx} />
      <BranchByFactory {...ctx} />

      <First90Days data={data} />
    </div>
  )
}
