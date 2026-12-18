import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ReferenceList } from '@/components/ReferenceList'
import { useTheme } from '@/theme/ThemeContext'
import { CHART_SEQUENCE } from '@/theme/tokens'
import { compactNumber, tooltipStyle } from '@/components/charts/utils'
import { count, dateDmy, kpiValue, money, pct } from '@/lib/kpiFormat'
import type { KpisStoresResponse, MovementClassKey, TabKey } from '@/lib/api/kpisStores'
import { scopeShort, type RefPagerFactory } from './StoreKpiCard'
import { Block, StatusBadge, TableWrap, TD, TDR, TH, THR } from './ui'

interface Ctx {
  data: KpisStoresResponse
  tab: TabKey
  scopeKeys: string[]
  primary: string
  pager: RefPagerFactory
}

/* ------------------------------ headline ------------------------------ */

export function Headline({ data }: { data: KpisStoresResponse }) {
  return (
    <Block title="Where the store stands today">
      {/* Stacked on a phone, 2 x 2 on a medium screen, the four in one row when wide. */}
      <ul className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        {data.headline.map((h) => (
          <li key={h.label} className="rounded-lg border border-line bg-canvas-alt px-3 py-2">
            <p className="text-xs text-muted">{h.label}</p>
            <p className="text-xl font-semibold tabular-nums text-ink">{kpiValue(h.main.kind, h.main.value)}</p>
            {h.support.length > 0 && (
              <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-0.5 text-xs text-muted">
                {h.support.map((s) => (
                  <li key={s.label}>{s.label}: <span className="font-semibold tabular-nums text-ink">{kpiValue(s.kind, s.value)}</span></li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </Block>
  )
}

/* ----------------------------- scorecard ----------------------------- */

export function Scorecard({ data, tab, scopeKeys, primary }: Ctx) {
  const label = tab === 'executive' ? 'Scorecard' : `${data.scopes[primary]?.label ?? primary} scorecard`
  return (
    <Block title={label} info={{ what: 'Every KPI for each scope, with its target and status as the server computed them.', how: 'Each figure is the one the KPI card below carries; the status is judged on the published, rounded value.' }}>
      <TableWrap label={`${label}, KPI by scope`}>
        <thead>
          <tr>
            <th scope="col" className={TH}>KPI</th>
            {tab === 'executive' && <th scope="col" className={TH}>Pillar</th>}
            {scopeKeys.map((k) => <th key={k} scope="col" className={THR}>{scopeShort(k, data.scopes)}</th>)}
            <th scope="col" className={TH}>Target</th>
            <th scope="col" className={TH}>Status ({data.scopes[primary]?.label ?? primary})</th>
          </tr>
        </thead>
        <tbody>
          {data.kpis.map((k) => (
            <tr key={k.key}>
              <td className={TD}>{k.name}</td>
              {tab === 'executive' && <td className={TD}>{k.pillar}</td>}
              {scopeKeys.map((s) => (
                <td key={s} className={TDR}>{kpiValue(k.unit, k.values?.[s]?.value)}</td>
              ))}
              <td className={TD}>{k.target}</td>
              <td className={TD}><StatusBadge status={k.values?.[primary]?.status ?? null} /></td>
            </tr>
          ))}
        </tbody>
      </TableWrap>
    </Block>
  )
}

/* ------------------------------ movement ------------------------------ */

const CLASSES: { key: MovementClassKey; label: string }[] = [
  { key: 'fast', label: 'Fast' },
  { key: 'slow', label: 'Slow' },
  { key: 'dead', label: 'Dead' },
]

export function Movement({ data, tab, scopeKeys, primary, pager }: Ctx) {
  const m = data.movement
  const refs = m.refs[tab]
  return (
    <Block title="Fast, slow and dead stock"
      info={{ what: 'How the stock splits by how recently it moved: positions (one item at one branch) and their available value, by movement class.', how: m.windows }}>
      <TableWrap label="Fast, slow and dead stock by scope">
        <thead>
          <tr>
            <th scope="col" className={TH} rowSpan={2}>Scope</th>
            {CLASSES.map((c) => <th key={c.key} scope="colgroup" colSpan={2} className={`${THR} text-center`}>{c.label}</th>)}
          </tr>
          <tr>
            {CLASSES.map((c) => (
              <FragmentHeads key={c.key} />
            ))}
          </tr>
        </thead>
        <tbody>
          {scopeKeys.map((k) => (
            <tr key={k}>
              <th scope="row" className={`${TD} text-left font-semibold`}>{scopeShort(k, data.scopes)}</th>
              {CLASSES.map((c) => (
                <MovementCells key={c.key} count={m.scopes[k]?.[c.key]?.count} value={m.scopes[k]?.[c.key]?.value} />
              ))}
            </tr>
          ))}
        </tbody>
      </TableWrap>
      <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-muted">
        <span>Records behind {data.scopes[primary]?.label ?? primary}:</span>
        {CLASSES.map((c) => {
          const set = refs?.[c.key]
          return set ? (
            <span key={c.key} className="inline-flex items-center gap-1.5">
              {c.label}
              <ReferenceList label={`${c.label} stock, ${data.scopes[primary]?.label ?? primary}`} refs={set}
                fetchPage={pager(c.key, primary)} lazy />
            </span>
          ) : null
        })}
      </div>
    </Block>
  )
}

function FragmentHeads() {
  return (
    <>
      <th scope="col" className={THR}>Positions</th>
      <th scope="col" className={THR}>Available value</th>
    </>
  )
}

function MovementCells({ count: n, value }: { count?: number; value?: number }) {
  return (
    <>
      <td className={TDR}>{count(n)}</td>
      <td className={TDR}>{money(value)}</td>
    </>
  )
}

/* ------------------------- purchase vs issuance ------------------------- */

export function PurchaseVsIssuance({ data, tab }: Ctx) {
  const { colors } = useTheme()
  const pvi = data.purchase_vs_issuance?.[tab]
  const title = 'Purchase vs issuance — top 10 categories'
  return (
    <Block title={title}
      info={{ what: `Purchases follow the purchase date and issuance follows the period. ${count(pvi?.categories_total)} categories in all; purchased ${money(pvi?.purchased_total)}, issued ${money(pvi?.issued_total)}.`, how: 'The ten categories with the largest purchased or issued value.' }}>
      <div role="img" aria-label={`${title}, purchased against issued`} style={{ width: '100%', height: 340 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={pvi?.rows ?? []} margin={{ top: 8, right: 8, left: 8, bottom: 8 }}>
            <CartesianGrid vertical={false} stroke={colors.line} />
            {/* The x-axis is tall enough for the longest category slanted at -30 degrees,
                and the legend sits ABOVE the plot, so the two cannot meet. */}
            <XAxis dataKey="category" interval={0} angle={-30} textAnchor="end" height={96}
              tick={{ fill: colors.muted, fontSize: 11 }} tickLine={false} axisLine={{ stroke: colors.line }} />
            <YAxis tick={{ fill: colors.muted, fontSize: 11 }} axisLine={false} tickLine={false}
              tickFormatter={(v: number) => compactNumber(v)} />
            <Tooltip {...tooltipStyle} formatter={(v, name) => [`${name}: ${money(Number(v))}`, '']}
              cursor={{ fill: colors.canvasAlt }} />
            <Legend verticalAlign="top" height={28} wrapperStyle={{ fontSize: 12 }} />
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
            {(pvi?.rows ?? []).map((r) => (
              <tr key={r.category}>
                <td className={TD}>{r.category}</td>
                <td className={TDR}>{money(r.purchased)}</td>
                <td className={TDR}>{money(r.issued)}</td>
                <td className={TDR}>{money(r.net)}</td>
              </tr>
            ))}
          </tbody>
        </TableWrap>
      </div>
    </Block>
  )
}

/* --------------------------- branch by factory --------------------------- */

export function BranchByFactory({ data, scopeKeys }: Ctx) {
  const b = data.branch_by_factory
  const rows = scopeKeys.map((k) => b.rows.find((r) => r.scope === k)).filter((r): r is NonNullable<typeof r> => !!r)
  return (
    <Block title="Branch by factory"
      info={{ what: b.note, how: `Latest prepare date in the data: ${dateDmy(b.latest_prepare_date)}. Excluded: ${count(b.excluded_unmapped)} lines at other branches, ${count(b.excluded_rejected)} rejected.` }}>
      <TableWrap label="Branch by factory">
        <thead>
          <tr>
            <th scope="col" className={TH}>Scope</th>
            <th scope="col" className={THR}>Total requests</th>
            <th scope="col" className={THR}>Fulfilled</th>
            <th scope="col" className={THR}>Partial</th>
            <th scope="col" className={THR}>Open</th>
            <th scope="col" className={THR}>Fill %</th>
            <th scope="col" className={THR}>{b.aged_label}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.scope}>
              <th scope="row" className={`${TD} text-left font-semibold`}>{r.label}</th>
              <td className={TDR}>{count(r.total_requests)}</td>
              <td className={TDR}>{count(r.fulfilled)}</td>
              <td className={TDR}>{count(r.partial)}</td>
              <td className={TDR}>{count(r.open)}</td>
              <td className={TDR}>{pct(r.fill_pct)}</td>
              <td className={TDR}>{count(r.aged)}</td>
            </tr>
          ))}
        </tbody>
      </TableWrap>
    </Block>
  )
}

/* ------------------------- executive-only blocks ------------------------- */

export function First90Days({ data }: { data: KpisStoresResponse }) {
  return (
    <Block title="First 90 days">
      <ol className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {data.first_90_days.map((s) => (
          <li key={s.step} className="rounded-lg border border-line bg-canvas-alt px-3 py-2">
            <p className="text-sm font-semibold text-ink">Step {s.step} · {s.title}</p>
            <p className="mt-0.5 text-xs text-ink">{s.text}</p>
          </li>
        ))}
      </ol>
    </Block>
  )
}
