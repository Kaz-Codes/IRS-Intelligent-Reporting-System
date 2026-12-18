import { useState } from 'react'
import { FilterBar } from '@/components/FilterBar'
import { MultiSelectFilter } from '@/components/MultiSelectFilter'
import { DateRangeFilter } from '@/components/DateRangeFilter'
import { KpiCard } from '@/components/KpiCard'
import { KpiGrid } from '@/components/KpiGrid'
import { ChartCard } from '@/components/ChartCard'
import { LiveDataState } from '@/components/LiveDataState'
import { DestinationMap } from '@/components/charts/DestinationMap'
import { RankedBar } from '@/components/charts/RankedBar'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { CHART_SEQUENCE } from '@/theme/tokens'
import { ContainerMixBar } from '@/components/charts/ContainerMixBar'
import type { ContainerMix, Destinations } from '@/lib/api/logisticsDashboard'
import type { MetricHelp } from '@/components/MetricInfo'
import { money, compactMoney } from '@/lib/format'
import { PeriodFilter, PeriodSummary, EMPTY_PERIOD, type Period } from '@/components/PeriodFilter'
import { DataNotes } from '@/components/DataNotes'
import { Label } from '@/components/ui/label'
import { SegmentedControl } from '@/components/SegmentedControl'
import { LOGISTICS_HELP } from '@/lib/metricHelp'
import { useDebounced } from '@/lib/useDebounced'
import { useShipmentsDashboard } from '@/lib/api/useLogisticsDashboard'
import { logisticsRefPager } from '@/lib/api/dashboardReferences'

function StatusBars({ rows }: {
  rows: { label: string; value: number; amount?: number; amount_basis?: number }[]
}) {
  const { colors } = useTheme()
  const total = rows.reduce((n, r) => n + r.value, 0)
  return (
    <div role="img"
      aria-label={`Shipments by status: ${rows.map((r) => `${r.label}, ${r.value}`).join('; ')}.`}>
      <ResponsiveContainer width="100%" height={Math.max(160, rows.length * 56)}>
        <BarChart data={rows} layout="vertical"
          margin={{ top: 4, right: 56, left: 8, bottom: 4 }}>
          <CartesianGrid horizontal={false} stroke={colors.line} />
          <XAxis type="number" allowDecimals={false}
            tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false} />
          <YAxis type="category" dataKey="label" width={150}
            tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false} />
          <Tooltip {...tooltipStyle}
            formatter={(v: unknown, _n: unknown, p: unknown) => {
              const n = Number(v)
              const row = (p as { payload?: typeof rows[number] })?.payload
              const head = `${n.toLocaleString()} shipment(s)`
                + (total ? ` · ${((100 * n) / total).toFixed(1)}% of ${total}` : '')
              if (!row?.amount) return [head, '']
              const basis = row.amount_basis ?? 0
              return [`${head} · ${compactMoney(row.amount)} logistics cost`
                + (basis < n ? ` (over ${basis} of ${n})` : ''), '']
            }} />
          <Bar dataKey="value" radius={[0, 4, 4, 0]}
            label={{ position: 'right', fill: colors.muted, fontSize: 11 }}>
            {rows.map((r, i) => (
              <Cell key={r.label} fill={CHART_SEQUENCE[i % CHART_SEQUENCE.length]} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}


const DESTINATIONS_HELP = (d: Destinations): MetricHelp => ({
  what: 'Every destination the shipments in this view were sent to, sized by how many '
    + 'went there, with what a kilogram cost getting there.',
  how: 'Cost is TOTAL cost over TOTAL weight for that destination — not the average of '
    + "each shipment's own rate, which one light shipment can dominate. A shipment with "
    + 'no cost recorded at all is left out of the rate rather than counted as free. '
    + 'Country spellings are normalised first, so South Africa is one destination and not '
    + 'the four the sheet holds.',
  differs: 'The column this reads is named origin_country but holds the DESTINATION — '
    + 'these are exports from Pakistan. Where the sheet recorded a port or a US state '
    + 'instead of a country it is rolled up to that country, and the callout says so.',
  basis: `${d.destinations} destination(s) across ${d.shipments_placed} of the `
    + `${d.population} shipments in this view`
    + (d.unstated > 0
      ? `. The other ${d.unstated} name no destination at all, so they are on the `
        + 'Shipments tile and nowhere on this map.'
      : '.'),
})


function containerMixMismatch(mix: ContainerMix): string | null {
  const shown = mix.rows.reduce((n, r) => n + (r.batches ?? 0), 0)
  const covered = mix.batches_with_containers
  const without = mix.population - covered
  const multi = mix.multi_type_batches

  const parts: string[] = []

  if (without > 0) {
    parts.push(
      `Only ${covered} of the ${mix.population} shipments in view `
      + `${covered === 1 ? 'records' : 'record'} a container, so this chart describes `
      + `those ${covered} — the other ${without} `
      + `${without === 1 ? 'appears' : 'appear'} in no segment.`)
  }
  if (multi > 0) {
    parts.push(
      `Adding "Shipments" across the cards gives ${shown} rather than ${covered} because `
      + `${multi === 1
        ? '1 shipment used more than one container type and is'
        : `${multi} shipments used more than one container type and are`} `
      + 'counted under each.')
  }

  return parts.length ? parts.join(' ') : null
}


const CONTAINER_MIX_HELP = (mix: ContainerMix): MetricHelp => ({
  what: 'Which container types the shipments in this view went out in, and what a '
    + 'kilogram of freight cost in each. The bar is one segment per type, sized by its '
    + 'share. Every shipment status counts — the freight column is on all the plan tabs.',
  how: "A segment is that type's share of the containers recorded against these "
    + 'shipments. The rate is TOTAL freight over TOTAL weight for the shipments using '
    + "that type — not the average of each shipment's own rate, which one light shipment "
    + 'can dominate.',
  differs: `THE COST IS ${mix.cost_basis ?? 'Sea/Air Freight (Actual)'} — the actual `
    + 'shipping cost, which is what a per-container rate is asking about. It is NOT the '
    + 'whole logistics cost: that also carries packing, FOB, port and handling charges, '
    + 'which are real money but not what moving the box cost. FREIGHT IS RECORDED ON FAR '
    + 'FEWER SHIPMENTS than those other charges — about a third of the ones carrying a '
    + 'container, and on none of the at-HUB ones — so each card states how many shipments '
    + 'its rate rests on, and a type with none shows no rate rather than a zero. '
    + 'Containers here carry no container NUMBER — the loader counts them off the '
    + 'shipment sheet’s per-type columns — and only types the shipment form offers '
    + 'are shown.',
  basis: `${mix.total} container(s) across `
    + `${mix.batches_with_containers} of the ${mix.population} shipments in this view. `
    + `THE CARDS DO NOT ADD UP TO THE SHIPMENTS TILE: the other `
    + `${mix.population - mix.batches_with_containers} record no container at all, so they `
    + 'count in that tile and in no segment here'
    + (mix.multi_type_batches > 0
      ? `; and ${mix.multi_type_batches} shipment(s) used more than one type and are `
        + 'counted under each, so the shipment counts across the cards add to slightly '
        + `more than ${mix.batches_with_containers}, and the tonnes likewise.`
      : '.'),
})


const SCOPES = [
  { value: 'all', label: 'All shipments' },
  { value: 'fob', label: 'FOB' },
  { value: 'other', label: 'Other incoterms' },
]


const NAMED_COSTS = 8


function CostShares({ rows }: { rows: { field: string; label: string; total: number }[] }) {
  const { colors } = useTheme()
  const grand = rows.reduce((n, r) => n + r.total, 0)
  if (!grand) {
    return (
      <p className="py-8 text-center text-sm text-muted">
        No cost recorded on the shipments in this view.
      </p>
    )
  }
  const sorted = [...rows].filter((r) => r.total > 0).sort((a, b) => b.total - a.total)
  const named = sorted.slice(0, NAMED_COSTS)
  const rest = sorted.slice(NAMED_COSTS)
  const restTotal = rest.reduce((n, r) => n + r.total, 0)
  const bars = [
    ...named.map((r, i) => ({
      key: r.field, label: r.label, total: r.total,
      colour: CHART_SEQUENCE[i % CHART_SEQUENCE.length],
    })),
    ...(rest.length ? [{
      key: '__rest', label: `${rest.length} smaller costs`, total: restTotal,
      colour: colors.muted,
    }] : []),
  ]
  return (
    <div>
      <p className="mb-1 text-xs text-muted">Share of recorded cost</p>
      <p className="mb-4 text-lg font-semibold tabular-nums text-ink">{money(grand)}</p>
      <ul className="flex flex-col gap-2.5">
        {bars.map((b) => {
          const pct = (100 * b.total) / grand
          return (
            <li key={b.key}>
              <div className="flex items-baseline justify-between gap-2 text-xs">
                <span className="truncate text-ink" title={b.label}>{b.label}</span>
                <span className="shrink-0 tabular-nums font-medium text-ink">
                  {pct < 0.1 ? '<0.1' : pct.toFixed(1)}%
                </span>
              </div>
              <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full"
                style={{ background: colors.canvasAlt }}>
                {/* A share under a tenth of a percent still gets a visible
                    sliver — a bar of literally zero width reads as absent
                    rather than as small. */}
                <div className="h-full rounded-full"
                  style={{ width: `${Math.max(pct, 0.6)}%`, background: b.colour }}
                  title={`${b.label} — ${money(b.total)}`} />
              </div>
            </li>
          )
        })}
      </ul>
    </div>
  )
}


const TOP_DESTINATIONS = 12

export function ShipmentsView() {
  const [status, setStatus] = useState<string[]>([])
  const [stage, setStage] = useState<string[]>([])
  const [shippingLine, setShippingLine] = useState<string[]>([])
  const [country, setCountry] = useState<string[]>([])
  const [customer, setCustomer] = useState<string[]>([])
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [search, setSearch] = useState('')
  const [period, setPeriod] = useState<Period>(EMPTY_PERIOD)
  const [dateField, setDateField] = useState('etd')
  const [scope, setScope] = useState<string>('all')

  const debouncedSearch = useDebounced(search)

  const { data, isLoading, isFetching, isError, error } = useShipmentsDashboard({
    scope,
    status, stage, shipping_line: shippingLine, country, customer,
    etd_from: dateFrom || undefined, etd_to: dateTo || undefined,
    search: debouncedSearch.trim() || undefined,
    date_from: period.from || undefined,
    date_to: period.to || undefined,
    all_data: period.all || undefined,
    date_field: dateField,
  })

  const kpis = data?.kpis
  const dispatch = data?.dispatchKpis
  const refs = data?.references

  const pager = (key: string) => logisticsRefPager(key, {
    tab: 'shipments',
    scope,
    status, stage, shipping_line: shippingLine, country, customer,
    etd_from: dateFrom, etd_to: dateTo, search: debouncedSearch.trim(),
    date_from: period.from, date_to: period.to, all_data: period.all, date_field: dateField,
  })

  return (
    <div className="flex flex-col gap-6">
      {/* The window, and which date it means. Same control, same wording and
          same "jump to the latest month with data" as every other dashboard. */}
      <div className="rounded-xl border border-line bg-surface p-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <PeriodFilter period={period} onChange={setPeriod} range={data?.coverage} allData
            label="Reporting period" />
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="shipments-date-field" className="text-xs">Filter on</Label>
            <select
              id="shipments-date-field"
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
        {/* The scope picker sits with the period controls rather than in the
            filter bar below: it is a SegmentedControl like the one on KPIs ->
            Logistics, not a sixth multi-select, so the two screens offer the
            same control for the same cut. */}
        <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-line pt-3">
          <span className="text-sm font-medium text-ink">Shipments</span>
          <SegmentedControl options={SCOPES} value={scope} onChange={setScope} />
          <span className="text-xs text-muted">
            Every figure on this tab is this scope’s. “Other incoterms” means
            “not FOB”, which includes shipments that record no incoterm at
            all — not the same as recording a non-FOB one.
          </span>
        </div>
        {data && (
          <div className="mt-3">
            <PeriodSummary period={data.period} coverage={data.coverage} onJumpToLatest={setPeriod} />
          </div>
        )}
      </div>

      <FilterBar search={{ value: search, onChange: setSearch, placeholder: 'Search by export no, customer, or country…' }}>
        <DateRangeFilter label="ETD" from={dateFrom} to={dateTo} onFromChange={setDateFrom} onToChange={setDateTo} />
        <MultiSelectFilter label="Customer" options={data?.customers ?? []} value={customer} onChange={setCustomer} />
        <MultiSelectFilter label="Shipment Stage" options={data?.stages ?? []} value={stage} onChange={setStage} />
        <MultiSelectFilter label="Shipment Status" options={data?.statuses ?? []} value={status} onChange={setStatus} />
        <MultiSelectFilter label="Shipping Line" options={data?.shippingLines ?? []} value={shippingLine} onChange={setShippingLine} />
        <MultiSelectFilter label="Country" options={data?.countries ?? []} value={country} onChange={setCountry} />
      </FilterBar>

      <LiveDataState isLoading={isLoading} isFetching={isFetching} isError={isError} error={error} skeleton="dashboard" />

      {!isFetching && data && kpis && refs && (
        <>
          {/* Where these figures rest on a partly-filled column, said here
              rather than left to be discovered. */}
          {data.dataNotes.length > 0 && <DataNotes notes={data.dataNotes} />}

          <KpiGrid>
            {/* The Orders tile (order_type_counts) was removed: it headlined a
                BATCH count under the label "Orders", which read confusingly
                alongside the Export/Local split moving to a true distinct-
                order count elsewhere (see CLAUDE.md). Shipments is now the
                page's one count of batches, unchanged. */}
            <KpiCard label="Shipments" value={kpis.shipments_shown.toLocaleString()}
              refs={refs.orders} fetchRefs={pager('orders')}
              help={LOGISTICS_HELP.shipments} />
            <KpiCard label="Delivered" value={`${kpis.delivered}`}
              sub={kpis.shipments_shown ? `${Math.round(kpis.delivered / kpis.shipments_shown * 100)}% of shipments` : undefined}
              direction={kpis.delivered ? 'up' : null} goodWhen="up"
              refs={refs.delivered} fetchRefs={pager('delivered')}
              help={LOGISTICS_HELP.delivered} />
            <KpiCard label="Countries" value={`${kpis.countries}`}
              refs={refs.orders} fetchRefs={pager('orders')}
              help={LOGISTICS_HELP.countries} />
            {/* ON TIME AND DELAYED. Both figures have been computed on every
                request since the KPI document landed and rendered by
                nothing; this is the first time the screen reads them.

                PERCENTAGES AS THE HEADLINE, COUNTS IN THE SUB-LINE, and
                both over the SAME denominator so the pair sums to 100 and
                can be read across — the convention the imports dashboard
                already follows.

                THE DENOMINATOR IS NOT THE SHIPMENTS TILE and the sub-line
                says so: 392 of 573, the ones carrying both an actual
                arrival and a promised one. */}
            {/* ONE EXPRESSION PER TILE, NOT A FRAGMENT AROUND THE PAIR.
                KpiGrid counts its children to decide which of them sit in a
                short last row, and `Children.toArray` flattens no fragments
                — wrapped, these two would arrive as a single child and the
                grid would lay out four tiles when there are five. */}
            {dispatch && dispatch.basis > 0 && (
              <KpiCard label="Arrived on time"
                value={`${(dispatch.on_time_pct ?? 0).toFixed(1)}%`}
                sub={`${dispatch.on_time_dispatches} of ${dispatch.basis} with both dates`}
                direction={(dispatch.on_time_pct ?? 0) >= 50 ? 'up' : 'down'} goodWhen="up"
                help={LOGISTICS_HELP.onTimeArrival} />
            )}
            {dispatch && dispatch.basis > 0 && (
              <KpiCard label="Arrived late"
                value={`${(100 - (dispatch.on_time_pct ?? 0)).toFixed(1)}%`}
                sub={`${dispatch.delayed_dispatches} of ${dispatch.basis}`
                  + (dispatch.avg_days_late === null ? ''
                    : ` · avg ${dispatch.avg_days_late} days late`)}
                direction={dispatch.delayed_dispatches ? 'up' : null} goodWhen="down"
                help={LOGISTICS_HELP.lateArrival} />
            )}
          </KpiGrid>

          {/* The status split keeps its own card; it used to share a row
              with the Avg Cost / kg bar chart, which the destination map
              below replaced. */}
          <ChartCard title="Shipment Status">
            {data.statusSplit.length > 0 ? (
              <StatusBars rows={data.statusSplit} />
            ) : (
              <p className="py-12 text-center text-sm text-muted">No shipments match the current filter.</p>
            )}
          </ChartCard>

          {/* WHERE THE SHIPMENTS WENT. Replaces the "Avg Cost / kg by
              Country" bar chart, and corrects it on the way: that one
              averaged each shipment's OWN rate, so one light shipment
              could own the top bar (it led with "Guaetemala Rs 1,497/kg"
              on a single 2,760 kg shipment). This is weighted — total cost
              over total weight — like every other rate on the tab.

              Full width because the callouts live in left and right
              gutters; see DestinationMap for why they are not floated
              beside their countries. */}
          <ChartCard title="Export destinations, and what a kilogram cost getting there"
            help={DESTINATIONS_HELP(data.destinations)}>
            {data.destinations.rows.length > 0 ? (
              <>
                <DestinationMap rows={data.destinations.rows} />
                {/* THE RANKING THE MAP CANNOT GIVE. A map shows WHERE, but
                    reading an order off shaded countries is guesswork, and
                    only six carry a label — this puts the top destinations
                    in order in the same card.

                    THE BAR IS THE SHIPMENT COUNT AND THE COST RIDES IN THE
                    TOOLTIP, which is `RankedBar`'s default arrangement and
                    the right one here: "how much do we ship there" is the
                    question, and Mexico's 26 shipments carrying Rs 96.9m
                    against Colombia's 36 at Rs 40.8m is exactly the kind of
                    thing the companion figure is for. */}
                <div className="mt-6 border-t border-line pt-5">
                  <p className="mb-3 text-xs font-semibold text-ink">
                    Shipments by destination
                    <span className="ml-2 font-normal text-muted">
                      top {Math.min(TOP_DESTINATIONS, data.destinations.rows.length)} of{' '}
                      {data.destinations.destinations} · hover for the logistics cost
                    </span>
                  </p>
                  <RankedBar
                    data={data.destinations.rows.slice(0, TOP_DESTINATIONS).map((r) => ({
                      ...r, cost: r.cost ?? 0,
                    }))}
                    category="country" value="shipments"
                    unit="Shipments" countNoun="shipment" valueKey="cost"
                    height={Math.max(220, Math.min(TOP_DESTINATIONS,
                      data.destinations.rows.length) * 30)} />
                </div>
              </>
            ) : (
              <p className="py-12 text-center text-sm text-muted">
                No shipment in this view names a destination.
              </p>
            )}
          </ChartCard>

          {/* CONTAINER MIX. One bar, a segment per type sized by its share
              of the container lines, each with its figures on a leader line
              in its own colour. Full width because the callouts need the
              horizontal room — below `lg` the component drops the lines and
              lays the same cards out as a grid.

              ONLY THE TYPES THE DATA-ENTRY WIZARD OFFERS appear, by
              instruction: the column is unconstrained text and the sheet
              put things in it the wizard cannot produce. The server maps
              the exact synonyms ("20' Standard" is "20' Dry") and REPORTS
              the rest under the bar rather than folding or hiding them. */}
          <ChartCard title="Container mix, and what a kilogram costs in each"
            help={CONTAINER_MIX_HELP(data.containerMix)}>
            {/* THE ONE HEADLINE ON THIS CARD, and it earns its place: it is
                the question a reader asks the moment they add the cards up.
                Null — and absent — once the figures reconcile on their own.

                GATED ON THERE BEING SEGMENTS TO EXPLAIN. With no containers
                at all it would read "this chart describes those 0" directly
                above an empty state already saying exactly that. */}
            {data.containerMix.rows.length > 0 && containerMixMismatch(data.containerMix) && (
              <p className="mb-5 -mt-2 text-xs text-muted">
                {containerMixMismatch(data.containerMix)}
              </p>
            )}
            {data.containerMix.rows.length > 0 ? (
              <ContainerMixBar rows={data.containerMix.rows} />
            ) : (
              <p className="py-12 text-center text-sm text-muted">
                No containers recorded on the shipments in this view.
              </p>
            )}
            {/* THE ONLY PROSE LEFT, AND IT IS CONDITIONAL. Everything the
                card used to say above the bar now lives behind the info
                icon. This one line survives because it reports an
                EXCEPTIONAL state — a type stored in the data that the
                shipment form cannot produce, which is currently none, and
                which would otherwise vanish from the chart with nothing on
                screen admitting it. */}
            {data.containerMix.excluded_total > 0 && (
              <p className="mt-5 text-xs text-muted">
                Not shown: {data.containerMix.excluded.map((e) => (
                  `${e.container_type} (${e.containers})`
                )).join(', ')} — stored in the data but not a type the shipment
                form offers, so folding them into a segment would be a guess.
              </p>
            )}
          </ChartCard>

          {/* Each cost column straight from the plan sheet — never summed
              into one "Total Logistics Cost" figure (that tile and Avg
              Cost/kg are gone), so a reader can see which costs actually
              drive a number instead of trusting one combined total. Basis
              is how many of the batches above carry a value for THAT
              column — most don't carry all 19, and a column with few
              entries would otherwise look like a confident total that
              covers everything. */}
          <ChartCard title="Shipping Costs (from the plan sheet)">
            <p className="mb-3 -mt-2 text-xs text-muted">
              Each column straight from the shipping plan, summed once per batch. "Basis" is how
              many of the batches above actually have a value for that cost — a blank cell adds
              nothing to the total but isn't counted as if it were there.
            </p>
            <div className="grid grid-cols-1 gap-x-8 gap-y-6 lg:grid-cols-12">
            <div className="overflow-x-auto lg:col-span-7">
              <table className="w-full min-w-[400px] text-sm">
                <thead className="text-xs text-muted">
                  <tr className="border-b border-line">
                    <th className="px-3 py-2 text-left">Cost</th>
                    <th className="px-3 py-2 text-right">Total</th>
                    <th className="px-3 py-2 text-right">Basis</th>
                  </tr>
                </thead>
                <tbody>
                  {data.costBreakdown.map((row) => (
                    <tr key={row.field} className="border-b border-line last:border-0">
                      <td className="px-3 py-2">{row.label}</td>
                      <td className="px-3 py-2 text-right tabular-nums">{money(row.total)}</td>
                      <td className="px-3 py-2 text-right tabular-nums text-muted">
                        {row.basis.toLocaleString()} of {kpis.shipments_shown.toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="lg:col-span-5">
              <CostShares rows={data.costBreakdown} />
            </div>
            </div>
          </ChartCard>
        </>
      )}
    </div>
  )
}
