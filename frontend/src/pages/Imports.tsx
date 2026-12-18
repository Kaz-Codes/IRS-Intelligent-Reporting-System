import { PageHeader } from '@/components/PageHeader'
import { LiveDataState } from '@/components/LiveDataState'
import { KpiCard } from '@/components/KpiCard'
import { HeroStat } from '@/components/HeroStat'
import { ChartCard } from '@/components/ChartCard'
import { RankedBar } from '@/components/charts/RankedBar'
import { PeriodFilter, PeriodSummary, EMPTY_PERIOD, type Period } from '@/components/PeriodFilter'
import { DataNotes } from '@/components/DataNotes'
import { StatusBars } from '@/features/imports/StatusBars'
import { ShaftTable } from '@/features/imports/ShaftTable'
import { ShaftEtaChart } from '@/features/imports/ShaftEtaChart'
import { money, compactMoney } from '@/lib/format'
import { useState } from 'react'
import { useImportsDashboard } from '@/lib/api/useImportsDashboard'
import { importsRefPager } from '@/lib/api/dashboardReferences'
import type { StatusTile } from '@/lib/api/importsDashboard'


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
            active === tab.value ? 'bg-brand-soft text-brand' : 'text-muted hover:text-ink'
          }`}
        >
          {tab.label}
        </button>
      ))}
    </div>
  )
}


function tileSubject(tile: StatusTile, shaftsOnly: boolean): string {
  if (shaftsOnly) {
    const n = Number(tile.quantity ?? 0)
    const noun = `${n.toLocaleString()} shaft${n === 1 ? '' : 's'}`
    return tile.status === null ? `${noun} in process` : `${noun} ${tile.label}`
  }
  const n = tile.count
  return tile.status === null
    ? `${n.toLocaleString()} in process`
    : `${n.toLocaleString()} ${tile.label}`
}


function tileHelp(tile: StatusTile, shaftsOnly: boolean) {
  const measured = shaftsOnly
    ? 'The value is the SHAFT LINES’ own value and the quantity is shaft pieces — not the whole consignment, which would overstate shafts several times over. Counts stay consignments: a shaft arrives inside one.'
    : 'The value is the consignment’s booked PKR total, or a rebuild from its lines where none was booked.'

  if (tile.status === null) {
    return {
      what: 'Everything still moving: every live consignment that has neither arrived at works nor been cancelled.',
      how: `${measured} It INCLUDES Under De-Stuffing, which has no tile of its own — so this is not the sum of the stage tiles beside it.`,
      differs: 'All time, and it ignores the reporting period. Arrived at Works is the only tile that follows the period.',
    }
  }
  if (tile.basis === 'period') {
    return {
      what: `What reached "${tile.label}" inside the reporting period, and what it was worth.`,
      how: `${measured} Dated by each LINE’s own ETA at works, so a consignment that delivered across two months counts in both.`,
      differs: 'THE ONLY TILE THAT FOLLOWS THE PERIOD, and the same figure as the graph above — the two are built from the same rows, so they cannot disagree.',
    }
  }
  return {
    what: `What is sitting at "${tile.label}" right now, and what it is worth.`,
    how: measured,
    differs: 'ALL TIME — it ignores the reporting period. Only Arrived at Works follows it.',
  }
}

export function Imports() {
  const [period, setPeriod] = useState<Period>(EMPTY_PERIOD)
  const [shaftsOnly, setShaftsOnly] = useState(false)

  const { data, isLoading, isFetching, isError, error } = useImportsDashboard({
    date_from: period.from || undefined,
    date_to: period.to || undefined,
    shafts_only: shaftsOnly,
  })

  const refs = (key: string) => importsRefPager(key, {
    date_from: period.from, date_to: period.to, shafts_only: shaftsOnly,
  })

  const c = data?.consignments
  const tone = shaftsOnly ? ('info' as const) : undefined

  const trend =
    c?.hero.trend.points.map((p) => ({ month: p.label, value: Number((p.value / 1_000_000).toFixed(2)) })) ?? []

  const factoryMax = Math.max(
    1,
    ...(c?.works_status?.factories.flatMap((f) => f.rows.map((r) => r.count)) ?? [0]),
  )

  const heroSubject = c
    ? shaftsOnly
      ? `${Number(c.hero.quantity ?? 0).toLocaleString()} shafts imported`
      : `${c.hero.count.toLocaleString()} consignment${c.hero.count === 1 ? '' : 's'} imported`
    : undefined

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Imports" subtitle="Import shipments, values, and customs clearance" module="imports" />

      <div className="rounded-xl border border-line bg-surface p-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <PeriodFilter period={period} onChange={setPeriod} range={data?.coverage}
            label="Reporting period" />
          <ShaftsTab active={shaftsOnly} onChange={setShaftsOnly} />
        </div>
        {data && (
          <div className="mt-3">
            <PeriodSummary period={data.period} coverage={data.coverage} onJumpToLatest={setPeriod} />
          </div>
        )}
      </div>

      <LiveDataState isLoading={isLoading} isFetching={isFetching} isError={isError} error={error} skeleton="dashboard" />

      {!isFetching && data && c && (
        <>
          {c.data_notes?.length > 0 && <DataNotes notes={c.data_notes} />}

          {/* THE HEADLINE IS WHAT ARRIVED, not the whole book. The graph sits
              under a period control, so it answers the question that control
              asks. Equal to the Arrived at Works tile by construction. */}
          <HeroStat
            label="Arrived at works"
            subject={heroSubject}
            tone={tone}
            value={money(c.hero.value)}
            trendData={trend}
            trendX="month"
            trendY="value"
            caption={`Arrived at works, PKR millions per ${
              c.hero.trend.granularity === 'day'
                ? `${c.hero.trend.bucket_days} days` : c.hero.trend.granularity}`}
            trendUnit="PKR (millions)"
            refs={c.status_tiles.rows.find((t) => t.basis === 'period')?.references}
            fetchRefs={refs('arrived')}
          />

          <section aria-label="Status pipeline" className="flex flex-col gap-3">
            {/* Fifteen tiles: five across lays them out 3 x 5 on a wide screen. */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
              {c.status_tiles.rows.map((tile) => (
                <KpiCard
                  key={tile.key}
                  label={tile.label}
                  value={compactMoney(tile.value)}
                  sub={tileSubject(tile, shaftsOnly)}
                  subClassName="text-sm"
                  hideLabel
                  tone={tone}
                  refs={tile.references}
                  fetchRefs={tile.basis === 'period' ? refs('arrived') : undefined}
                  help={tileHelp(tile, shaftsOnly)}
                />
              ))}
            </div>

            <p className="text-xs text-muted">
              Not in the pipeline —{' '}
              <span className="font-medium text-ink">
                {shaftsOnly
                  ? `${Number(c.status_tiles.cancelled_note.quantity ?? 0).toLocaleString()} shafts cancelled`
                  : `${c.status_tiles.cancelled_note.count.toLocaleString()} cancelled`}
              </span>{' '}
              ({compactMoney(c.status_tiles.cancelled_note.value)}), all time. A cancellation is an
              exit rather than a stage goods pass through.
            </p>
          </section>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <ChartCard title="Value by Supplier — arrived at works" tone={tone}>
              {c.supplier_value.rows.length > 0 ? (
                <>
                  {/* The hover figure follows the tab's unit: consignments on
                      all imports, shaft PIECES on the shafts tab — the same
                      measure as the tiles, so a supplier is ranked by the
                      thing the rest of the page is counting. */}
                  <RankedBar data={c.supplier_value.rows} category="label" value="value"
                    valueKey={shaftsOnly ? 'quantity' : 'count'}
                    countNoun={shaftsOnly ? 'shaft' : 'consignment'}
                    moneyAxis height={300} unit="PKR" />
                  <p className="mt-2 text-xs text-muted">
                    What arrived at works in the reporting period, valued per line — so these
                    bars add up to the figure at the top of the page. Top 10 of{' '}
                    {c.supplier_value.suppliers_total} suppliers by{' '}
                    {c.supplier_value.measure === 'shaft_lines' ? 'shaft value' : 'value'}
                    {c.supplier_value.rows.some((r) => r.label === 'Others') && (
                      <> · “Others” combines{' '}
                        {c.supplier_value.rows.find((r) => r.label === 'Others')?.suppliers_combined}{' '}
                        more</>
                    )}
                    {c.supplier_value.rows.some((r) => r.label === 'No supplier') && (
                      <> · “No supplier” is arrivals naming none, shown rather than dropped</>
                    )}
                  </p>
                </>
              ) : (
                <p className="py-12 text-center text-sm text-muted">No supplier data in the current view.</p>
              )}
            </ChartCard>

            {/* SHAFTS: one status chart, all branches combined. ALL IMPORTS:
                value by works. The shafts tab has no per-works view because
                every shaft consignment sits at one factory. */}
            {shaftsOnly ? (
              <ChartCard title="Shaft status" tone={tone}>
                {c.shaft_status && c.shaft_status.length > 0 ? (
                  <>
                    <StatusBars
                      rows={c.shaft_status.map((r) => ({
                        status: r.label, count: Number(r.quantity ?? 0), value: r.value,
                      }))}
                      countNoun="shaft"
                      height={300}
                    />
                    <p className="mt-2 text-xs text-muted">
                      Shaft pieces at each stage, all branches combined — the same twelve rows as the
                      tiles above, in the same order.
                    </p>
                  </>
                ) : (
                  <p className="py-12 text-center text-sm text-muted">No shaft lines in the data.</p>
                )}
              </ChartCard>
            ) : (
              <ChartCard title="Value by Works — arrived at works" tone={tone}>
                {c.works_value && c.works_value.rows.length > 0 ? (
                  <>
                    <RankedBar data={c.works_value.rows} category="label" value="value"
                      valueKey="count" countNoun="consignment" moneyAxis height={300} unit="PKR" />
                    <p className="mt-2 text-xs text-muted">
                      What arrived at works in the reporting period, valued per line — so these
                      bars add up to the figure at the top of the page.
                      {c.works_value.rows.some((r) => r.label === 'No works') && (
                        <> · “No works” is arrivals whose order names none, shown rather than
                          dropped</>
                      )}
                    </p>
                  </>
                ) : (
                  <p className="py-12 text-center text-sm text-muted">
                    Nothing arrived at works inside this period.
                  </p>
                )}
              </ChartCard>
            )}
          </div>

          {/* SHAFTS ONLY: when the open shafts are due at the factory. */}
          {c.shaft_eta_schedule && (
            <ChartCard
              title={`Shafts arriving by ETA works — ${Number(c.shaft_eta_schedule.total_quantity).toLocaleString()} shafts`}
              tone={tone}
            >
              <ShaftEtaChart
                rows={c.shaft_eta_schedule.rows}
                overdueLines={c.shaft_eta_schedule.overdue_lines}
                undatedLines={c.shaft_eta_schedule.undated_lines}
                undatedQuantity={Number(c.shaft_eta_schedule.undated_quantity)}
              />
            </ChartCard>
          )}

          {/* ALL IMPORTS ONLY: the four factory charts and the category split. */}
          {c.works_status && (
            <section aria-label="Status by factory" className="flex flex-col gap-3">
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {c.works_status.factories.map((factory) => (
                  <ChartCard key={factory.code} title={`${factory.code} — status`}>
                    <StatusBars rows={factory.rows} domainMax={factoryMax} />
                    <p className="mt-2 text-xs text-muted">
                      {factory.count.toLocaleString()} consignment{factory.count === 1 ? '' : 's'} ·{' '}
                      {compactMoney(factory.value)}. All time and filter-free, except Arrived at
                      Works, which follows the reporting period.
                    </p>
                  </ChartCard>
                ))}
              </div>

              {c.works_status.branchless.count > 0 && (
                <p className="text-xs text-muted">
                  Not in any factory chart —{' '}
                  <span className="font-medium text-ink">
                    {c.works_status.branchless.count.toLocaleString()} consignment
                    {c.works_status.branchless.count === 1 ? '' : 's'}
                  </span>{' '}
                  ({c.works_status.branchless.unvalued === c.works_status.branchless.count
                    ? 'no PKR value can be computed for any of them'
                    : compactMoney(c.works_status.branchless.value)}) name no works at all. Shown
                  here so the four charts still add up to the tiles above them.
                </p>
              )}
            </section>
          )}

          {c.category_value && (
            <ChartCard title="Value by Item Category — arrived at works">
              {c.category_value.rows.length > 0 ? (
                <>
                  <RankedBar data={c.category_value.rows} category="category" value="value"
                    valueKey="lines" countNoun="line" moneyAxis unit="PKR"
                    height={Math.max(280, 40 + c.category_value.rows.length * 30)} />
                  <p className="mt-2 text-xs text-muted">
                    Lines that arrived at works inside the reporting period, valued per line.{' '}
                    {c.category_value.categories_total} categor
                    {c.category_value.categories_total === 1 ? 'y' : 'ies'}
                    {c.category_value.uncategorised_lines > 0 && (
                      <> · “Uncategorised” is{' '}
                        {c.category_value.uncategorised_lines.toLocaleString()} line
                        {c.category_value.uncategorised_lines === 1 ? '' : 's'} worth{' '}
                        {compactMoney(c.category_value.uncategorised_value)} whose item master names
                        no category — shown as its own bar rather than left out, because how much of
                        the book is uncategorised is the thing this chart most needs to say</>
                    )}
                  </p>
                </>
              ) : (
                <p className="py-12 text-center text-sm text-muted">
                  Nothing arrived at works inside this period, so there is nothing to break down.
                </p>
              )}
            </ChartCard>
          )}

          {/* SHAFTS ONLY: the worklist. */}
          {c.shaft_table && (
            <ChartCard
              title={`Open shaft lines — ${c.shaft_table.total} line${c.shaft_table.total === 1 ? '' : 's'}, ${c.shaft_table.delayed} delayed`}
              tone={tone}
            >
              <p className="-mt-2 mb-3 text-xs text-muted">
                {c.shaft_table.definition} All time and filter-free, and open only — a line whose
                consignment has arrived or been cancelled is not something anybody can still act on.
              </p>
              <ShaftTable rows={c.shaft_table.rows} graceDays={c.shaft_table.grace_days} tone={tone} />
            </ChartCard>
          )}
        </>
      )}
    </div>
  )
}
