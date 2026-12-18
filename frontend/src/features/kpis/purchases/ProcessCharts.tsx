import {
  Bar, BarChart, CartesianGrid, Cell, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { BAND_ICON, BAND_INK, ChartCard, Empty } from '../shared'
import { InsightRow } from './InsightRow'
import { tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { count, money, pct } from '@/lib/kpiFormat'
import type { BuyerRow, ProcessBlock } from '@/lib/api/kpisPurchases'

const CHART_H = 300


const TH = 'whitespace-nowrap border-b border-line px-3 py-2 text-left text-xs font-semibold text-muted'
const THR = `${TH} text-right`
const TD = 'whitespace-nowrap border-b border-line/60 px-3 py-2 text-ink'
const TDR = `${TD} text-right tabular-nums`


const LATE_AMBER = { light: '#946A00', dark: '#EFD37A' }


function lateInk(dark: boolean): Record<string, string> {
  return { ...BAND_INK, normal: dark ? LATE_AMBER.dark : LATE_AMBER.light }
}


function LateRate({ row, ink }: { row: BuyerRow; ink: Record<string, string> }) {
  if (row.late_pct === null || !row.late_health) {
    return <span className="text-muted" title="No purchased orders to judge yet">—</span>
  }
  const status = row.late_health.status
  const Icon = BAND_ICON[status as keyof typeof BAND_ICON]
  return (
    <span className="inline-flex items-center justify-end gap-1 font-semibold"
      style={{ color: ink[status] }}
      title={row.late_health.detail} aria-label={row.late_health.detail}>
      <Icon size={13} aria-hidden />
      {pct(row.late_pct)}
    </span>
  )
}

export function ProcessCharts({ data }: { data: ProcessBlock }) {
  const { colors, dark } = useTheme()
  const ink = lateInk(dark)
  const { p11_buyer_load: p11, p12_payment_mode: p12 } = data
  const tick = { fill: colors.muted, fontSize: 11 }

  return (
    <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">

      <ChartCard title="Buyer load and outcome" wide
        help={{
          what: 'Every sourcing officer in the window, with the orders they raised, what those were worth, how many suppliers they dealt with and how often their orders ran late.',
          how: 'Counted over PURCHASE ORDERS, so the late rate is the same rule the On-time tile uses and can be read across to it. Suppliers are distinct vendors across that buyer’s orders.',
          differs: 'THE KPI ITSELF CARRIES NO TARGET — this is the one of the framework whose slide proposes no bar, and there is no level at which a buyer’s share of the book is right or wrong. THE LATE COLUMN IS THE EXCEPTION: it is tinted against bands the business set on the late figure itself — under 20% good, 20 to 50% watch, 50% and over at risk. Those are not the On-time tile’s 95% target and are not meant to be: they are set where the line is worth drawing across a book that runs at about 75% on time. The deck counts LINES where this counts purchase orders, so its figures will not match row for row.',
          basis: `${count(p11.officers)} sourcing officers over ${count(p11.basis.measurable)} purchase orders worth ${money(p11.total_spend)}.`,
        }}>
        {p11.rows.length ? (
          <div className="overflow-x-auto" role="region"
            aria-label="Buyer load and outcome" tabIndex={0}>
            <table className="w-full min-w-max border-collapse text-sm">
              <thead>
                <tr>
                  <th className={TH}>Sourcing officer</th>
                  <th className={THR}>Purchase orders</th>
                  <th className={THR}>Spend</th>
                  <th className={THR}>Share</th>
                  <th className={THR}>Suppliers</th>
                  <th className={THR}>Late %</th>
                </tr>
              </thead>
              <tbody>
                {p11.rows.map((r) => (
                  <tr key={r.officer}>
                    <td className={TD}>
                      {r.stated ? r.officer : <span className="text-muted">{r.officer}</span>}
                    </td>
                    <td className={TDR}>{count(r.orders)}</td>
                    <td className={TDR}>{money(r.spend)}</td>
                    <td className={TDR}>{pct(r.spend_pct)}</td>
                    <td className={TDR}>{count(r.suppliers)}</td>
                    <td className={TDR}><LateRate row={r} ink={ink} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <Empty />}
      </ChartCard>

      <InsightRow items={data.insights.buyer_load} />

      <ChartCard title="Spend by payment mode"
        help={{
          what: 'How the book divides across the payment modes the sheet records.',
          how: 'Spend summed per MOP value over every purchase line. Every line carries a mode, so nothing falls outside.',
          differs: 'SPEND, NOT ORDER COUNT, AND THE TWO DISAGREE SHARPLY — advance terms cover a small minority of orders and a large share of the money, because that is what the biggest purchases are bought on. The order count rides in the hover so the gap is visible.',
          basis: `${count(p12.basis.measurable)} purchase orders across ${count(p12.modes)} payment modes.`,
        }}>
        {p12.rows.length ? (
          <ResponsiveContainer width="100%" height={CHART_H}>
            <BarChart data={p12.rows} margin={{ top: 8, right: 8, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.line} vertical={false} />
              <XAxis dataKey="mode" tick={tick} tickLine={false} interval={0} />
              <YAxis tick={tick} axisLine={false} tickLine={false}
                tickFormatter={(v: number) => `${(v / 1e6).toFixed(0)}m`} />
              <Tooltip {...tooltipStyle}
                formatter={(v, _n, item) => {
                  const row = item?.payload as {
                    spend_pct: number | null; orders: number; order_pct: number | null
                  } | undefined
                  return [
                    `${money(Number(v))} · ${pct(row?.spend_pct ?? null)} of spend `
                    + `· ${count(row?.orders)} purchase orders (${pct(row?.order_pct ?? null)})`,
                    '',
                  ]
                }} />
              {/* THE ADVANCE BAR IS THE JUDGED ONE and takes the watch ink,
                  so the tile's subject is findable in the chart. The others
                  are neutral: no mode is good or bad, they are terms. */}
              <Bar dataKey="spend" radius={[3, 3, 0, 0]} isAnimationActive={false}>
                {p12.rows.map((r) => (
                  <Cell key={r.mode}
                    fill={r.mode === 'On Advance' ? colors.watch : colors.muted} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </ChartCard>

      <ChartCard title="Late rate by payment mode"
        help={{
          what: 'How often purchase orders bought under each payment mode arrived after the date the store required them.',
          how: 'Per purchase order, using the purchases dashboard’s own status rule. An order nobody has purchased yet is outstanding rather than late and is outside each denominator.',
          differs: 'NOTHING HERE SAYS THE MODE CAUSED THE DELAY. Advance terms are what imports are bought on, and imports carry their own lead times — so the gap is far more likely to be about what is being bought than about how it is paid for. It is published because it is a question worth asking.',
          basis: `Measured over purchased orders only, per mode; each bar states its own count.`,
        }}>
        {p12.rows.length ? (
          <ResponsiveContainer width="100%" height={CHART_H}>
            <BarChart data={p12.rows} margin={{ top: 8, right: 8, left: 0, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={colors.line} vertical={false} />
              <XAxis dataKey="mode" tick={tick} tickLine={false} interval={0} />
              <YAxis tick={tick} axisLine={false} tickLine={false} domain={[0, 'auto']}
                tickFormatter={(v: number) => `${v}%`} />
              <Tooltip {...tooltipStyle}
                formatter={(v, _n, item) => {
                  const row = item?.payload as { judged: number } | undefined
                  return [`${pct(Number(v))} late over ${count(row?.judged)} purchased orders`, '']
                }} />
              {/* The book's own blended late rate would be the honest
                  comparison line, but it is a DELIVERY figure and this block
                  does not hold it — so the chart compares the modes against
                  each other and says nothing about an absolute level. */}
              <ReferenceLine y={0} stroke={colors.line} />
              <Bar dataKey="late_pct" radius={[3, 3, 0, 0]} isAnimationActive={false}>
                {p12.rows.map((r) => (
                  <Cell key={r.mode}
                    fill={r.mode === 'On Advance' ? colors.watch : colors.muted} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        ) : <Empty />}
      </ChartCard>

      <InsightRow items={data.insights.payment_mode} />
    </div>
  )
}
