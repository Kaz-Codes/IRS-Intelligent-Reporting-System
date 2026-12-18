import { useState } from 'react'
import { PageHeader } from '@/components/PageHeader'
import { PeriodFilter, PeriodSummary, EMPTY_PERIOD, type Period } from '@/components/PeriodFilter'
import { SegmentedControl } from '@/components/SegmentedControl'
import { LiveDataState } from '@/components/LiveDataState'
import { useSetPageModule } from '@/components/ActiveModule'
import { useKpisLogistics } from '@/lib/api/useKpisLogistics'
import { count } from '@/lib/kpiFormat'
import { PackingTab } from '@/features/kpis/logistics/PackingTab'
import { ShipmentsTab } from '@/features/kpis/logistics/ShipmentsTab'
import { TransportTab } from '@/features/kpis/logistics/TransportTab'


type Tab = 'shipments' | 'packing' | 'transport'

const FALLBACK_TABS: { value: Tab; label: string }[] = [
  { value: 'shipments', label: 'Shipments' },
  { value: 'packing', label: 'Packing' },
  { value: 'transport', label: 'Transport' },
]


const MOVEMENT_TYPES = ['Inbound', 'Outbound', 'Intrafactory'] as const
type Movement = (typeof MOVEMENT_TYPES)[number]


const SHIPMENT_SCOPES = [
  { value: 'all', label: 'All shipments' },
  { value: 'fob', label: 'FOB' },
  { value: 'other', label: 'Other incoterms' },
] as const
type ShipmentScope = (typeof SHIPMENT_SCOPES)[number]['value']


function scopeNote(counts?: {
  all: number; fob: number; other: number; unstated: number
}) {
  if (!counts) {
    return 'Every figure below is this scope’s.'
  }
  return `Every figure below is this scope’s — ${count(counts.fob)} FOB `
    + `and ${count(counts.other)} other of ${count(counts.all)} shipments. `
    + `“Other” includes ${count(counts.unstated)} that record no incoterm at all, `
    + 'which is not the same as recording a non-FOB one.'
}

export function KpisLogistics() {
  useSetPageModule('logistics')
  const [period, setPeriod] = useState<Period>(EMPTY_PERIOD)
  const [tab, setTab] = useState<Tab>('shipments')
  const [movement, setMovement] = useState<Movement>('Inbound')
  const [scope, setScope] = useState<ShipmentScope>('all')

  const { data, isLoading, isFetching, isError, error } = useKpisLogistics({
    date_from: period.from || undefined,
    date_to: period.to || undefined,
    all_data: period.all || undefined,
    movement_type: [movement],
    shipment_scope: scope,
  })

  const tabs = data?.tabs.map((t) => ({ value: t.key as Tab, label: t.label })) ?? FALLBACK_TABS
  const coverage = tab === 'packing' ? data?.packing_coverage
    : tab === 'shipments' ? data?.shipments_coverage
      : data?.coverage
  const built = new Set((data?.tabs ?? []).filter((t) => t.built).map((t) => t.key))

  const periodLabel = tab === 'packing'
    ? 'Period — packing lines are counted by their packing date'
    : tab === 'shipments'
      ? 'Period — shipments are counted by their own sailing and arrival dates'
      : 'Period — trips and shipments are counted by their own dates'

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <PageHeader title="KPIs — Logistics" module="logistics" />

      {/* COVERAGE FOLLOWS THE TAB — Transport windows trucking trips, Packing
          windows packing lines and Shipments windows shipment batches,
          over three tables that run to three different dates. */}
      <div className="rounded-xl border border-line bg-surface p-4">
        <PeriodFilter period={period} onChange={setPeriod} range={coverage} allData
          label={periodLabel} />
        {data && coverage && (
          <div className="mt-3">
            <PeriodSummary period={data.period} coverage={coverage} onJumpToLatest={setPeriod} />
          </div>
        )}
      </div>

      <SegmentedControl options={tabs} value={tab} onChange={(v) => setTab(v as Tab)} />

      {/* The flow picker sits under the tabs and above the figures, because
          every trip figure below is that flow's. TRANSPORT ONLY, and the test
          is the tab rather than `built.has(tab)` — that gate was right only
          while Transport was the one built tab, and would have put a movement
          picker on Packing the day the second one shipped. Packing lines
          carry no movement type at all. */}
      {tab === 'transport' && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-4">
          <span className="text-sm font-medium text-ink">Movement type</span>
          <SegmentedControl
            options={MOVEMENT_TYPES.map((m) => ({ value: m, label: m }))}
            value={movement} onChange={(v) => setMovement(v as Movement)} />
          <span className="text-xs text-muted">
            Every trip figure below is this flow’s. Port cut-off, detention and the
            payment cycle count shipments and bills rather than trips, so they are
            the same whichever flow is chosen — each says so.
          </span>
        </div>
      )}

      {/* The scope picker is this tab's own, and sits where the flow picker
          sits on Transport. SHIPMENTS ONLY, tested on the tab rather than on
          `built.has(tab)` for exactly the reason the comment above gives.
          Unlike that one it opens on "All", so the tab reads as it always
          has until somebody narrows it. */}
      {tab === 'shipments' && (
        <div className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface p-4">
          <span className="text-sm font-medium text-ink">Shipments</span>
          <SegmentedControl
            options={SHIPMENT_SCOPES.map((s) => ({ ...s }))}
            value={scope} onChange={(v) => setScope(v as ShipmentScope)} />
          <span className="text-xs text-muted">
            {scopeNote(data?.shipments.scope_counts)}
          </span>
        </div>
      )}

      <LiveDataState isLoading={isLoading} isError={isError} error={error} />

      {/* `!isFetching` and not just `!isLoading`: while a new period loads the
          previous period's figures must not sit on screen unmarked. Same rule
          as KPIs -> Imports and KPIs -> Stores. */}
      {data && !isFetching && (
        built.has(tab)
          ? (tab === 'shipments'
              ? <ShipmentsTab data={data.shipments} />
              : tab === 'packing'
                ? <PackingTab data={data.packing} />
                : <TransportTab data={data.transport} />)
          : (
            <div className="rounded-xl border border-line bg-surface p-6">
              <p className="text-sm font-medium text-ink">
                {tabs.find((t) => t.value === tab)?.label} KPIs are not built yet.
              </p>
              <p className="mt-1 text-sm text-muted">
                This area will follow; until then its figures live on the
                Logistics dashboard.
              </p>
            </div>
          )
      )}
    </div>
  )
}
