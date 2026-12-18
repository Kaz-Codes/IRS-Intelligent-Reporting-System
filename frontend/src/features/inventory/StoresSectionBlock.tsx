import { Loader2 } from 'lucide-react'

import { ChartCard } from '@/components/ChartCard'
import { KpiCard } from '@/components/KpiCard'
import { Card, CardContent } from '@/components/ui/card'
import { Donut } from '@/components/charts/Donut'
import { MetricInfo } from '@/components/MetricInfo'
import { ReferenceList } from '@/components/ReferenceList'
import { LiveDataState } from '@/components/LiveDataState'
import { useTheme } from '@/theme/ThemeContext'
import { money } from '@/lib/format'
import { inventoryRefPager } from '@/lib/api/dashboardReferences'
import { INVENTORY_HELP, withBasis } from '@/lib/metricHelp'
import { useInventoryDashboard } from '@/lib/api/useInventoryDashboard'
import {
  usePurchaseIssuanceTrend, useTopCategories,
} from '@/lib/api/inventoryCharts'
import type { Period } from '@/components/PeriodFilter'
import type { ReferencePager } from '@/components/ReferenceList'
import type { StoresSection } from './sections'
import { PurchaseIssuanceChart, trendSubtitle } from './PurchaseIssuanceChart'
import { TopCategoriesChart, categoryHover } from './TopCategoriesChart'


const MOVEMENT_KEYS: Record<string, string> = {
  'Fast moving': 'fast',
  'Slow moving': 'slow',
  Dead: 'dead',
}


export function StoresSectionBlock({ section, period }: {
  section?: StoresSection
  period: Period
}) {
  const { colors } = useTheme()

  const branch = section ? [section.branch] : []
  const filterArgs = {
    ...(section ? { branch } : {}),
    date_from: period.from || undefined,
    date_to: period.to || undefined,
  }

  const { data, isLoading, isFetching, isError, error } = useInventoryDashboard(filterArgs)
  const chartFilters = {
    start: period.from || undefined,
    end: period.to || undefined,
    branch: section?.branch,
  }
  const trend = usePurchaseIssuanceTrend(chartFilters)
  const categories = useTopCategories(chartFilters)

  const pager = (key: string) => inventoryRefPager(key, {
    branch, date_from: period.from, date_to: period.to,
  })

  const kpis = data?.kpis
  const refs = data?.references
  const issuance = data?.issuance
  const windowNote = data
    ? `Windows end at the latest issuance in the data (${data.issuanceWindows.latest_issuance}): 12 months from ${data.issuanceWindows.from_12m}, 3 months from ${data.issuanceWindows.from_3m}.`
    : undefined

  const possessive = section ? section.possessive : "IRS's"

  if (isLoading || isError) {
    return <LiveDataState isLoading={isLoading} isError={isError} error={error}
      skeleton="dashboard" />
  }
  if (!data || !kpis || !refs || !issuance) return null

  const settling = isFetching || trend.isFetching || categories.isFetching

  return (
    <div className="flex flex-col gap-4">
      {settling && (
        <span role="status" aria-live="polite"
          className="inline-flex w-fit items-center gap-1.5 rounded-full bg-brand-soft px-2.5 py-1 text-xs font-medium text-brand">
          <Loader2 size={12} className="animate-spin motion-reduce:animate-none" />
          Updating… some figures below are still the previous period's
        </span>
      )}
      {/* ---- ROW 1: stock days · purchases vs issuance · movement donut ---- */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="overflow-hidden">
          <CardContent className="flex h-full flex-col justify-center p-6">
            <p className="font-display text-sm font-bold text-ink">{possessive}</p>
            <p className="flex items-center gap-1.5 text-sm font-medium text-muted">
              Stock Days
              <MetricInfo help={withBasis(INVENTORY_HELP.stockDays, windowNote)} label="Stock Days" />
            </p>
            <p className="font-display mt-1 text-5xl font-extrabold tracking-tight text-navy">
              {data.stockDays.total_days_of_stock != null
                ? `${data.stockDays.total_days_of_stock}`
                : '—'}
              <span className="ml-2 text-2xl font-semibold text-muted">days</span>
            </p>
            {/* "available stock", not "stock on hand": the runway divides
                available value, so the caption has to name the same column the
                server divided. The two differ by whatever is on hold. */}
            <p className="mt-1 text-xs text-muted">
              how long available stock lasts at the last 12 months' usage rate
            </p>
            {/* THE SAME FACT IN ANOTHER UNIT — 365 / stock days, derived
                server-side from the figure above rather than recomputed, so
                the two cannot disagree. No colouring: the standards on this
                card belong to stock days, and a second coloured figure saying
                the same thing would be two verdicts on one number.

                A SECOND DISPLAY FIGURE, DELIBERATELY SMALLER. text-2xl against
                the runway's text-5xl, in the same navy, so it reads as a
                headline in its own right while stock days stays the largest
                thing on the card — the turnover is the same fact restated,
                not a rival to it, and two figures at one size would make the
                reader choose. */}
            <p className="mt-3 text-xs font-medium text-muted">Stock turnover</p>
            <p className="font-display text-2xl font-extrabold tracking-tight text-navy">
              {data.stockDays.total_turnover != null
                ? `${data.stockDays.total_turnover}`
                : '—'}
              {data.stockDays.total_turnover != null && (
                <span className="ml-1.5 text-sm font-semibold text-muted">× a year</span>
              )}
            </p>
            <div className="mt-4 flex flex-wrap gap-3">
              <span className="rounded-full px-2.5 py-1 text-xs font-semibold"
                style={{ backgroundColor: colors.riskBg, color: colors.risk }}>
                {kpis.out_of_stock.toLocaleString()} out of stock
              </span>
              <span className="rounded-full px-2.5 py-1 text-xs font-semibold"
                style={{ backgroundColor: colors.watchBg, color: colors.watch }}>
                {kpis.below_reorder.toLocaleString()} below reorder
              </span>
            </div>
          </CardContent>
        </Card>

        <ChartCard title="Purchases vs issuance">
          {trend.data ? (
            <>
              <p className="-mt-2 mb-2 text-xs text-muted">{trendSubtitle(trend.data)}</p>
              <PurchaseIssuanceChart data={trend.data} height={236} />
            </>
          ) : (
            <p className="py-16 text-center text-sm text-muted">
              {trend.isError ? 'Could not load the trend.' : 'Loading…'}
            </p>
          )}
        </ChartCard>

        <ChartCard title="Stock positions by movement">
          {kpis.items_total > 0 ? (
            <>
              <Donut
                labels={data.movementSplit.map((s) => s.movement)}
                values={data.movementSplit.map((s) => s.items)}
                height={236}
                compact
              />
              <p className="mt-1 text-center text-xs text-muted">stock positions by movement</p>
            </>
          ) : (
            <p className="py-16 text-center text-sm text-muted">No stock here.</p>
          )}
        </ChartCard>
      </div>

      {/* ---- ROW 2: the three tiles ---- */}
      <div className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] gap-4">
        <KpiCard label="Stock Value" value={money(kpis.total_stock_value)}
          sub={`${kpis.items_shown.toLocaleString()} of ${kpis.items_total.toLocaleString()} stock positions`}
          refs={refs.items} fetchRefs={pager('items')} lazyRefs
          help={INVENTORY_HELP.stockValue} />
        <KpiCard label="Available Value" value={money(kpis.available_value)}
          sub={`${kpis.out_of_stock.toLocaleString()} out of stock · ${kpis.below_reorder.toLocaleString()} below reorder`}
          refs={refs.items} fetchRefs={pager('items')} lazyRefs
          help={INVENTORY_HELP.availableValue} />
        <KpiCard label={`Issued · ${data.period.label}`} value={money(issuance.value)}
          sub={`${issuance.items.toLocaleString()} items · ${issuance.lines.toLocaleString()} lines`}
          refs={refs.issuance} fetchRefs={pager('issuance')} lazyRefs
          help={withBasis(INVENTORY_HELP.issued,
            `${issuance.lines.toLocaleString()} issuance lines over ${issuance.items.toLocaleString()} distinct item codes.`)} />
      </div>

      {/* ---- ROW 3: movement ---- */}
      <ChartCard title="Movement — positions against available value">
        <p className="-mt-2 mb-3 text-xs text-muted">
          Counted in STOCK POSITIONS — one item at one factory — that hold
          something AVAILABLE, and valued at their available value. A position
          with nothing issuable is in none of the three: what is on hold is not
          moving fast, slowly or at all. An item issued at DemoCast and untouched
          at Northstar Engineering is fast at the first and dead at the second, and
          is counted once at each.
          Fast = issued in the last 3 months · Slow = issued within 12 months but
          not the last 3 · Dead = no issuance in 12 months. Windows end at the
          latest issuance in the data ({data.issuanceWindows.latest_issuance}).
          Shares are of this section’s AVAILABLE value and do not reach 100%:
          anything bought inside the last 12 months is too new to judge and is
          in none of the three.
        </p>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {data.movementSplit.map((m) => (
            <div key={m.movement} className="rounded-lg border border-line p-3">
              <div className="flex items-center gap-1">
                <p className="text-sm font-semibold text-ink">{m.movement}</p>
                <ReferenceList
                  label={`${m.movement} positions`}
                  refs={refs.movement[m.movement]}
                  fetchPage={pager(MOVEMENT_KEYS[m.movement])}
                  lazy
                />
              </div>
              <p className="font-display mt-1 text-2xl font-bold text-navy">{money(m.value)}</p>
              <p className="text-xs text-muted">
                {m.value_pct ?? 0}% of available value · {m.items.toLocaleString()} positions ({m.items_pct ?? 0}%)
              </p>
            </div>
          ))}
        </div>
      </ChartCard>

      {/* ---- ROW 3b: ABC rank ---- */}
      <ChartCard title="ABC rank — positions against available value">
        <p className="-mt-2 mb-3 text-xs text-muted">
          A and B come from the item ranking list, which ranks per factory —
          the same item can be an A line at one works and a B at another.
          Everything it does not list is C. Counted in STOCK POSITIONS that
          hold something AVAILABLE, and valued at their available value; a
          position with nothing issuable is counted by the “out of stock” chip
          under its box rather than in the box itself.
        </p>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {data.rankSplit.map((r) => (
            <div key={r.rank} className="rounded-lg border border-line p-3">
              <p className="text-sm font-semibold text-ink">Rank {r.rank}</p>
              <p className="font-display mt-1 text-2xl font-bold text-navy">{money(r.value)}</p>
              <p className="text-xs text-muted">
                {r.value_pct ?? 0}% of available value · {r.positions.toLocaleString()} positions
              </p>
              {/* The chips, least to most urgent. A zero still shows, muted:
                  a chip that disappears at 0 reads as "this does not apply
                  here" rather than "there are none". */}
              <div className="mt-2.5 flex flex-wrap gap-1.5">
                <RankChip rank={r.rank} chip="being_imported" count={r.being_imported}
                  label="being imported" tone="slate" refs={refs} pager={pager} />
                <RankChip rank={r.rank} chip="below_reorder" count={r.below_reorder}
                  label="at reorder" tone="watch" refs={refs} pager={pager} />
                <RankChip rank={r.rank} chip="out_of_stock" count={r.out_of_stock}
                  label="out of stock" tone="risk" refs={refs} pager={pager} />
              </div>
            </div>
          ))}
        </div>
      </ChartCard>

      {/* ---- ROW 4: top categories ---- */}
      <ChartCard title="Top categories by available value">
        {categories.data ? (
          <>
            <p className="-mt-2 mb-3 text-xs text-muted">
              Top {categories.data.categories.filter((c) => !c.is_others).length} categories
              by available value
              {categories.data.categories.some((c) => c.is_others)
                ? `, with the remaining ${categories.data.categories.find((c) => c.is_others)?.member_count} combined as “Others”`
                : ''}
              . These bars add up to the Available Value tile above — not the
              Stock Value one beside it, which is the only figure on this page
              that still counts stock on hold. Stock days uses this period's
              issuance.
            </p>
            <TopCategoriesChart data={categories.data} height={300} />
            <p className="sr-only">
              {categories.data.categories.map(categoryHover).join('; ')}
            </p>
          </>
        ) : (
          <p className="py-16 text-center text-sm text-muted">
            {categories.isError ? 'Could not load categories.' : 'Loading…'}
          </p>
        )}
      </ChartCard>
    </div>
  )
}


function RankChip({ rank, chip, count, label, tone, refs, pager }: {
  rank: string
  chip: string
  count: number
  label: string
  tone: 'slate' | 'watch' | 'risk'
  refs: NonNullable<ReturnType<typeof useInventoryDashboard>['data']>['references']
  pager: (key: string) => ReferencePager
}) {
  const { colors } = useTheme()
  const palette = {
    slate: ['var(--chip-import-bg)', 'var(--chip-import-text)'],
    watch: [colors.watchBg, colors.watch],
    risk: [colors.riskBg, colors.risk],
  }[tone]
  const [background, text] = count > 0 ? palette : [colors.canvasAlt, colors.muted]

  return (
    <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold"
      style={{ backgroundColor: background, color: text }}>
      {count.toLocaleString()} {label}
      <ReferenceList
        label={`Rank ${rank} — ${label}`}
        refs={refs.rank?.[rank]?.[chip]}
        fetchPage={pager(`rank_${rank}.${chip}`)}
        lazy
      />
    </span>
  )
}
