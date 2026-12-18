import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, ComposedChart, Legend, LabelList, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, CardContent } from '@/components/ui/card'
import { MetricInfo, type MetricHelp } from '@/components/MetricInfo'
import { ReferenceList } from '@/components/ReferenceList'
import { useTheme } from '@/theme/ThemeContext'
import { CHART_SEQUENCE } from '@/theme/tokens'
import { compactNumber, tooltipStyle } from '@/components/charts/utils'
import { Insight } from '../Insight'
import { count, days, kpiValue, money, pct } from '@/lib/kpiFormat'
import type {
  CardClassKey, SegmentCard, SegmentScope, SegmentTab as SegmentTabData,
} from '@/lib/api/kpisStores'
import type { RefPagerFactory } from './StoreKpiCard'
import { Block, Muted, TableWrap, TD, TDR, TH, THR } from './ui'

/* ------------------------------ factory cards ------------------------------ */

const HELP: Record<'available' | 'stock_days' | 'turnover' | 'movement', MetricHelp> = {
  available: {
    what: 'The value of the stock available to issue at this factory today, and the whole stock it holds.',
    how: 'Available value is the sum of the available amount over every stock line at this factory (stock on hold is not in it); it equals the Available value tile for this factory on Dashboards, Stores. The total stock beneath it is the sum of the stock amount, the Stock value tile. Both are positions today and do not follow the period.',
  },
  stock_days: {
    what: 'How many days the available stock would last at the recent rate of issuance.',
    how: 'The same figure as Dashboards, Overview, Stores: available value divided by the daily issuance of items held in stock, over the days of the period that the issuance data covers.',
  },
  turnover: {
    what: 'How many times the stock turns over in a year.',
    how: 'The same figure as Dashboards, Overview, Stores: 365 divided by the stock days.',
  },
  movement: {
    what: 'How the available stock splits by how recently it moved.',
    how: "The system's own classes, as on Dashboards, Stores: Fast moving, Slow moving and Dead, plus New stock, not yet issued, which the system leaves out of all three. Each is valued at available value, and the four add up to this factory's available stock; each percentage is that class's share of it. Positions are one item at one factory.",
  },
}


const CLASSES: { key: CardClassKey; label: string; tone: 'healthy' | 'watch' | 'risk' | 'neutral'; info?: MetricHelp }[] = [
  { key: 'fast', label: 'Fast', tone: 'healthy' },
  { key: 'slow', label: 'Slow', tone: 'watch' },
  { key: 'dead', label: 'Dead', tone: 'risk' },
  {
    key: 'new_stock', label: 'New stock, not yet issued', tone: 'neutral',
    info: {
      what: "Available stock bought in the last 12 months with no issuance in that time. The system doesn't class it as Dead because it is too new to judge.",
      how: "It is the available stock that Fast, Slow and Dead leave out, so the four add up to this factory's available stock. Click the list icon to see its positions.",
    },
  },
]

function Headline({ label, value, info }: { label: string; value: string; info: MetricHelp }) {
  return (
    <div className="min-w-0">
      <div className="flex items-center gap-1">
        <p className="text-xs text-muted">{label}</p>
        <MetricInfo help={info} label={label} />
      </div>
      <p className="whitespace-nowrap text-2xl font-semibold tabular-nums text-ink">{value}</p>
    </div>
  )
}

function CardView({ card, pager }: { card: SegmentCard; pager: RefPagerFactory }) {
  const { colors } = useTheme()
  const tone = { healthy: colors.healthy, watch: colors.watch, risk: colors.risk, neutral: colors.muted }
  return (
    <Card className="h-full">
      <CardContent className="flex h-full flex-col gap-4 p-4">
        <div className="flex items-start justify-between gap-2">
          <h4 className="min-w-0 text-sm font-semibold text-ink">{card.name}</h4>
          <span className="shrink-0 rounded bg-canvas-alt px-1.5 py-0.5 text-xs font-semibold text-muted">{card.code}</span>
        </div>

        <div className="grid grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)_minmax(0,0.9fr)] items-start gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-1">
              <p className="text-xs text-muted">Available stock value</p>
              <MetricInfo help={HELP.available} label="Available stock value" />
            </div>
            <p className="whitespace-nowrap text-3xl font-semibold tabular-nums text-ink">{money(card.available)}</p>
            <p className="text-xs text-muted">of {money(card.stock_value)} total stock</p>
          </div>
          <Headline label="Stock days" value={days(card.stock_days)} info={HELP.stock_days} />
          <Headline label="Turnover" value={kpiValue('x', card.turnover)} info={HELP.turnover} />
        </div>

        <div className="mt-auto">
          <div className="mb-1.5 flex items-center gap-1">
            <p className="text-xs font-semibold text-ink">Stock by movement</p>
            <MetricInfo help={HELP.movement} label="Stock by movement" />
          </div>
          <div role="img" className="flex h-3 w-full overflow-hidden rounded-full bg-canvas-alt"
            aria-label={`Stock by movement: ${CLASSES.map((c) => `${c.label} ${pct(card[c.key]?.share)}`).join(', ')} of available stock`}>
            {CLASSES.map((c) => (
              <span key={c.key} title={`${c.label}: ${pct(card[c.key]?.share)}`}
                style={{ width: `${Math.max(0, Math.min(100, card[c.key]?.share ?? 0))}%`, background: tone[c.tone] }} />
            ))}
          </div>
          <ul className="mt-2 flex flex-col gap-1">
            {CLASSES.map((c) => {
              const set = card.refs?.[c.key]
              return (
                <li key={c.key} className="grid grid-cols-[0.625rem_minmax(0,1fr)_auto_3.25rem_1.25rem] items-center gap-x-2 text-sm">
                  <span aria-hidden className="h-2.5 w-2.5 rounded-sm" style={{ background: tone[c.tone] }} />
                  <span className="flex min-w-0 items-center gap-1 font-semibold text-ink">
                    <span className="truncate">{c.label}</span>
                    {c.info && <MetricInfo help={c.info} label={c.label} />}
                  </span>
                  <span className="text-right tabular-nums text-ink">{money(card[c.key]?.value)}</span>
                  <span className="text-right tabular-nums text-muted">{pct(card[c.key]?.share)}</span>
                  <span className="flex justify-end">
                    {set ? (
                      <ReferenceList label={`${c.label} stock, ${card.name}`} refs={set}
                        fetchPage={pager(c.key, card.scope)} lazy />
                    ) : null}
                  </span>
                </li>
              )
            })}
          </ul>
        </div>
      </CardContent>
    </Card>
  )
}

/* ------------------------------ chart scaffolding ------------------------------ */


function ScopeSelect({ id, value, onChange, tab }: {
  id: string
  value: string
  onChange: (v: string) => void
  tab: SegmentTabData
}) {
  return (
    <label className="flex items-center gap-2 text-xs text-muted" htmlFor={id}>
      Show
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)}
        className="rounded-md border border-line bg-surface px-2 py-1 text-sm text-ink">
        {[tab.key, ...(tab.codes ?? [])].map((k) => (
          <option key={k} value={k}>{tab.scopes?.[k]?.label ?? k}</option>
        ))}
      </select>
    </label>
  )
}

function useAxis() {
  const { colors } = useTheme()
  return {
    colors,
    tick: { fill: colors.muted, fontSize: 11 },
    axisLine: { stroke: colors.line },
  }
}

const LEGEND = { verticalAlign: 'top' as const, wrapperStyle: { fontSize: 12, paddingBottom: 8 } }

/* -------------------------- chart 1: purchases vs issuance -------------------------- */

function Chart1({ tab, scopes }: { tab: SegmentTabData; scopes: Record<string, SegmentScope> }) {
  const { colors, tick, axisLine } = useAxis()
  const [scope, setScope] = useState<string>(tab.key)
  const s = scopes[scope]
  const rows = s?.purchases_vs_issuance?.rows ?? []
  const t = s?.purchases_vs_issuance?.totals
  const title = 'Purchases vs issuance, by category'
  return (
    <Block title={title}
      info={{
        what: 'What was bought and what was issued, by item category, in the period.',
        how: 'Purchases are the purchase amounts dated inside the period, for the factory (or the segment). Issuance is every issuance line dated inside the period. The nine categories shown are those with the largest purchased or issued value; Others holds the rest, Uncategorised included. Stock is not used. The bars add up to the factory cards\' purchases and to the Issued figure.',
      }}
      actions={<ScopeSelect id={`c1-${tab.key}`} value={scope} onChange={setScope} tab={tab} />}>
      <Insight text={s?.insights?.purchases} />
      {rows.length === 0 ? <div className="mt-3"><Muted>No purchases or issuance to show for {s?.label ?? 'this scope'}.</Muted></div> : (
        <>
          <div role="img" aria-label={`${s?.label ?? title}, purchased against issued by category`}
            style={{ width: '100%', height: 340 }} className="mt-3">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={rows} margin={{ top: 8, right: 8, left: 8, bottom: 48 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="category" interval={0} angle={-30} textAnchor="end" height={70} tick={tick} tickLine={false} axisLine={axisLine} />
                <YAxis tick={tick} axisLine={false} tickLine={false} tickFormatter={(v: number) => compactNumber(v)} />
                <Tooltip {...tooltipStyle} formatter={(v, name) => [`${name}: ${money(Number(v))}`, '']} cursor={{ fill: colors.canvasAlt }} />
                <Legend {...LEGEND} />
                <Bar dataKey="purchased" name="Purchased" fill={CHART_SEQUENCE[0]} radius={[3, 3, 0, 0]} />
                <Bar dataKey="issued" name="Issued" fill={CHART_SEQUENCE[1]} radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3">
            <TableWrap label={`${title}, table`}>
              <thead>
                <tr>
                  <th scope="col" className={TH}>Category</th>
                  <th scope="col" className={THR}>Purchased</th>
                  <th scope="col" className={THR}>Issued</th>
                  <th scope="col" className={THR}>Net (purchased − issued)</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.category}>
                    <td className={TD}>{r.category}</td>
                    <td className={TDR}>{money(r.purchased)}</td>
                    <td className={TDR}>{money(r.issued)}</td>
                    <td className={TDR}>{money(r.net)}</td>
                  </tr>
                ))}
                <tr className="font-semibold">
                  <td className={TD}>Total</td>
                  <td className={TDR}>{money(t?.purchased)}</td>
                  <td className={TDR}>{money(t?.issued)}</td>
                  <td className={TDR}>{money(t?.net)}</td>
                </tr>
              </tbody>
            </TableWrap>
          </div>
        </>
      )}
    </Block>
  )
}

/* -------------------------- chart 2: stock days + turnover -------------------------- */


const STOCK_DAYS_AXIS_CAP = 1000

function Chart2({ tab, scopes }: { tab: SegmentTabData; scopes: Record<string, SegmentScope> }) {
  const { colors, tick, axisLine } = useAxis()
  const [scope, setScope] = useState<string>(tab.key)
  const s = scopes[scope]
  const rows = s?.categories?.rows ?? []
  const plotted = rows.map((r) => ({
    ...r,
    stock_days_drawn: r.stock_days == null ? null : Math.min(r.stock_days, STOCK_DAYS_AXIS_CAP),
  }))
  const t = s?.categories?.totals
  const title = 'Stock days and turnover, by category'
  return (
    <Block title={title}
      info={{
        what: 'How long the stock of each category lasts, and how fast it turns over.',
        how: 'These categories are ranked by AVAILABLE stock (the nine with the most available value, then Others with Uncategorised), not by purchases, so they are not the categories of the chart above. Stock days = available value ÷ the daily issuance of items held in stock, over the days of the period the issuance data covers; turnover = 365 ÷ stock days. Others is computed from its combined totals. A category with no issuance in the period has neither and reads No issuance. The stock-days axis is capped at 1,000 days: a longer bar is drawn to the top and labelled with its true value, and the tooltip and the table show the true value. Turnover is not capped.',
      }}
      actions={<ScopeSelect id={`c2-${tab.key}`} value={scope} onChange={setScope} tab={tab} />}>
      <Insight text={s?.insights?.days} />
      {rows.length === 0 ? <div className="mt-3"><Muted>No stock to show for {s?.label ?? 'this scope'}.</Muted></div> : (
        <>
          <div role="img" aria-label={`${s?.label ?? title}, stock days and turnover by category`}
            style={{ width: '100%', height: 340 }} className="mt-3">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={plotted} margin={{ top: 22, right: 8, left: 8, bottom: 48 }}>
                <CartesianGrid vertical={false} stroke={colors.line} />
                <XAxis dataKey="category" interval={0} angle={-30} textAnchor="end" height={70} tick={tick} tickLine={false} axisLine={axisLine} />
                <YAxis yAxisId="days" tick={tick} axisLine={false} tickLine={false} domain={[0, 'auto']} />
                <YAxis yAxisId="x" orientation="right" tick={tick} axisLine={false} tickLine={false} />
                <Tooltip {...tooltipStyle} cursor={{ fill: colors.canvasAlt }}
                  formatter={(v, name, item) => [
                    name === 'Stock days'
                      ? days((item?.payload as { stock_days?: number | null } | undefined)?.stock_days ?? Number(v))
                      : `${Number(v).toFixed(1)}x`,
                    String(name),
                  ]} />
                <Legend {...LEGEND} />
                <Bar yAxisId="days" dataKey="stock_days_drawn" name="Stock days" fill={CHART_SEQUENCE[0]} radius={[3, 3, 0, 0]}>
                  <LabelList dataKey="stock_days" position="top" fontSize={11} fill={colors.ink}
                    formatter={(v: unknown) => (typeof v === 'number' && v > STOCK_DAYS_AXIS_CAP ? `${days(v)} days` : '')} />
                </Bar>
                <Line yAxisId="x" dataKey="turnover" name="Turnover (x per year)" stroke={CHART_SEQUENCE[1]}
                  strokeWidth={2} dot={{ r: 3 }} connectNulls={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3">
            <TableWrap label={`${title}, table`}>
              <thead>
                <tr>
                  <th scope="col" className={TH}>Category</th>
                  <th scope="col" className={THR}>Available stock</th>
                  <th scope="col" className={THR}>Stock days</th>
                  <th scope="col" className={THR}>Turnover</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.category}>
                    <td className={TD}>{r.category}</td>
                    <td className={TDR}>{money(r.available)}</td>
                    <td className={TDR}>{r.no_issuance ? 'No issuance' : days(r.stock_days)}</td>
                    <td className={TDR}>{r.no_issuance ? 'No issuance' : kpiValue('x', r.turnover)}</td>
                  </tr>
                ))}
                <tr className="font-semibold">
                  <td className={TD}>All categories</td>
                  <td className={TDR}>{money(t?.available)}</td>
                  <td className={TDR}>{t?.stock_days == null ? 'No issuance' : days(t.stock_days)}</td>
                  <td className={TDR}>{t?.turnover == null ? 'No issuance' : kpiValue('x', t.turnover)}</td>
                </tr>
              </tbody>
            </TableWrap>
          </div>
        </>
      )}
    </Block>
  )
}

/* -------------------------- chart 3: requisition fulfilment -------------------------- */

function Chart3({ tab, scopes, pager }: { tab: SegmentTabData; scopes: Record<string, SegmentScope>; pager: RefPagerFactory }) {
  const { colors, tick, axisLine } = useAxis()
  const [scope, setScope] = useState<string>(tab.key)
  const s = scopes[scope]
  const table = tab.request_table ?? []
  const bars = scope === tab.key ? table : table.filter((r) => r.scope === scope)
  const labels = tab.labels ?? { partial: 'Partially sourced', open: 'Pending' }
  const title = 'Requisition fulfilment'
  const list = (key: 'partially_sourced' | 'pending', label: string) => {
    const set = s?.refs?.[key]
    return set ? (
      <span key={key} className="inline-flex items-center gap-1.5">
        {label}
        <ReferenceList label={`${label} requests, ${s?.label ?? scope}`} refs={set} fetchPage={pager(key, scope)} lazy />
      </span>
    ) : null
  }
  return (
    <Block title={title}
      info={{
        what: 'Every requisition request prepared in the period, by outcome.',
        how: 'A request is still pending while quantity is owed (pending quantity above zero); otherwise it is Fulfilled, whatever its status. Pending requests in the five partial statuses (Partial Issued, PartialInStock, PartialGatePass, VCPartialDelivered, PartialShiftingPlan) are Partially sourced; the rest are Pending. StoreRejected is left out. Fill % is the share of the requested quantity that has been filled, the same figure as the Requisition fill rate KPI. One bar per factory, and the segment.',
      }}
      actions={<ScopeSelect id={`c3-${tab.key}`} value={scope} onChange={setScope} tab={tab} />}>
      <Insight text={s?.insights?.requests} />
      {bars.length === 0 || bars.every((r) => !r.total) ? <div className="mt-3"><Muted>No requests in this period for {s?.label ?? 'this scope'}.</Muted></div> : (
        <div role="img" aria-label={`${title}, fulfilled, partially sourced and pending requests by factory`}
          style={{ width: '100%', height: 300 }} className="mt-3">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={bars} margin={{ top: 8, right: 8, left: 8, bottom: 8 }}>
              <CartesianGrid vertical={false} stroke={colors.line} />
              <XAxis dataKey="label" interval={0} tick={tick} tickLine={false} axisLine={axisLine} />
              <YAxis tick={tick} axisLine={false} tickLine={false} />
              <Tooltip {...tooltipStyle} cursor={{ fill: colors.canvasAlt }} />
              <Legend {...LEGEND} />
              <Bar dataKey="fulfilled" name="Fulfilled" stackId="r" fill={CHART_SEQUENCE[1]} />
              <Bar dataKey="partial" name={labels.partial} stackId="r" fill={CHART_SEQUENCE[0]} />
              <Bar dataKey="open" name={labels.open} stackId="r" fill={CHART_SEQUENCE[3]} radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      <div className="mt-3">
        <TableWrap label={`${title}, by factory`}>
          <thead>
            <tr>
              <th scope="col" className={TH}>Scope</th>
              <th scope="col" className={THR}>Total requests</th>
              <th scope="col" className={THR}>Fulfilled</th>
              <th scope="col" className={THR}>{labels.partial}</th>
              <th scope="col" className={THR}>{labels.open}</th>
              <th scope="col" className={THR}>Fill %</th>
            </tr>
          </thead>
          <tbody>
            {table.map((r) => (
              <tr key={r.scope}>
                <th scope="row" className={`${TD} text-left font-semibold`}>{r.label}</th>
                <td className={TDR}>{count(r.total)}</td>
                <td className={TDR}>{count(r.fulfilled)}</td>
                <td className={TDR}>{count(r.partial)}</td>
                <td className={TDR}>{count(r.open)}</td>
                <td className={TDR}>{pct(r.fill_pct)}</td>
              </tr>
            ))}
          </tbody>
        </TableWrap>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-muted">
        <span>Records behind {s?.label ?? scope}:</span>
        {list('partially_sourced', labels.partial)}
        {list('pending', labels.open)}
      </div>
    </Block>
  )
}


export function SegmentTab({ tab, pager }: { tab: SegmentTabData | undefined; pager: RefPagerFactory }) {
  if (!tab) return <Muted>This tab has no data for the period.</Muted>
  const scopes = tab.scopes ?? {}
  const cards = tab.cards ?? []
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <section aria-label="Factories"
        className={`grid grid-cols-1 items-stretch gap-4 md:grid-cols-2 ${cards.length >= 3 ? 'xl:grid-cols-3' : ''}`}>
        {cards.map((c) => <CardView key={c.scope} card={c} pager={pager} />)}
      </section>
      <Chart1 key={`${tab.key}-c1`} tab={tab} scopes={scopes} />
      <Chart2 key={`${tab.key}-c2`} tab={tab} scopes={scopes} />
      <Chart3 key={`${tab.key}-c3`} tab={tab} scopes={scopes} pager={pager} />
    </div>
  )
}
