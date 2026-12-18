import {
  Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import type { CardTone } from '@/components/cardTone'
import { useTheme } from '@/theme/ThemeContext'
import { BRAND, CHART_SEQUENCE } from '@/theme/tokens'
import { axisLabel, compactNumber, tooltipStyle } from '@/components/charts/utils'
import { count, days, money, pct } from '@/lib/kpiFormat'
import type {
  ImportsRefKey, ImportsTab, KpisImportsResponse, LeadRow, PipelineRow, TransitRow,
} from '@/lib/api/kpisImports'
import { ImportsChartCard } from './ImportsChartCard'
import type { RefBinder } from './refBinding'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
export function monthLabel(m: string): string {
  const [y, mo] = m.split('-')
  const i = Number(mo) - 1
  return MONTHS[i] ? `${MONTHS[i]} ${y.slice(2)}` : m
}

function Empty({ text = 'No data in this window.' }: { text?: string }) {
  return <p className="py-10 text-center text-sm text-muted">{text}</p>
}

interface Common {
  data: KpisImportsResponse
  tab: ImportsTab
  shafts: boolean
  tone: CardTone
  bind: RefBinder
}

function refProps(bind: RefBinder, key: ImportsRefKey) {
  const b = bind(key)
  return { refs: b.refs, fetchPage: b.fetchPage }
}

export function OnTimeByMonth({ data, tab, shafts, tone, bind }: Common) {
  const { colors } = useTheme()
  const rows = tab.monthly.map((r) => ({ ...r, label: monthLabel(r.month) }))
  const noun = shafts ? 'pieces' : 'consignments'
  const title = 'On-time delivery % by month'
  return (
    <ImportsChartCard title={title} tone={tone} {...refProps(bind, 'monthly_on_time')}
      help={{
        what: `The on-time delivery % of ${noun} for each month in which they arrived at works.`,
        how: `Each ${shafts ? 'piece' : 'consignment'} is placed in the month of its ETA Works. Late = ETA Works minus required date is more than ${data.grace_days} days. Only arrivals with a required date are measurable; a month with none is a gap in the line, not zero.`,
        basis: `${count(tab.metrics.measurable)} measurable of ${count(tab.metrics.arrivals)} ${noun} arrived in the period.`,
      }}>
      {rows.length === 0 ? <Empty /> : (
        <div role="img" aria-label="Line chart of on-time delivery percentage by month. Months with no measurable arrivals are gaps.">
          <ResponsiveContainer width="100%" height={260}>
            <LineChart data={rows} margin={{ top: 10, right: 20, left: 12, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke={colors.line} />
              <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
              <YAxis domain={[0, 100]} tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false}
                label={axisLabel('On-time delivery %', 'y', colors.muted)} />
              <Tooltip {...tooltipStyle} formatter={(_v, _n, p) => {
                const r = p.payload as (typeof rows)[number]
                return [`${pct(r.on_time_pct)} on time · ${count(r.measurable)} measurable of ${count(r.arrivals)} arrived`, '']
              }} />
              <Line type="monotone" dataKey="on_time_pct" stroke={BRAND} strokeWidth={3} connectNulls={false}
                dot={{ r: 4, fill: BRAND, strokeWidth: 0 }} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </ImportsChartCard>
  )
}

export function TransitByCountry({ tab, shafts, tone, bind }: Common) {
  const { colors } = useTheme()
  const all = tab.transit_by_country
  const rows = all.filter((r) => r.avg_transit !== null)
  const hidden = all.length - rows.length
  const title = 'Average transit days by country'
  const noun = shafts ? 'pieces' : 'consignments'
  return (
    <ImportsChartCard title={title} tone={tone} {...refProps(bind, 'transit_country')}
      help={{
        what: 'Average days from supplier departure to arrival at works, for each country of origin.',
        how: `ETA Works minus ETD, averaged over the arrivals from that country that have both dates${shafts ? '; piece-weighted, so each shaft piece counts once' : ''}.`,
        basis: `Arrivals in the period; the tooltip gives the arrived and measurable ${noun} per country.`,
      }}>
      {rows.length === 0 ? <Empty text="No transit time can be measured in this window." /> : (
        <div role="img" aria-label={`${title}, horizontal bars in days.`}>
          <ResponsiveContainer width="100%" height={Math.max(180, rows.length * 32 + 40)}>
            <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 24, left: 8, bottom: 16 }}>
              <CartesianGrid horizontal={false} stroke={colors.line} />
              <XAxis type="number" tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false}
                label={axisLabel('Days', 'x', colors.muted)} />
              <YAxis type="category" dataKey="name" width={130} tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
              <Tooltip {...tooltipStyle} cursor={{ fill: 'rgba(0,0,0,0.05)' }} formatter={(_v, _n, p) => {
                const r = p.payload as TransitRow
                return [`${days(r.avg_transit)} days${shafts ? ' (piece-weighted)' : ''} · ${count(r.arrivals)} ${noun} arrived · transit measured on ${count(r.measurable)}`, '']
              }} />
              <Bar dataKey="avg_transit" fill={CHART_SEQUENCE[1]} radius={[0, 3, 3, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      {hidden > 0 && <p className="mt-2 text-xs text-muted">{hidden} not shown: no transit time can be measured for them.</p>}
    </ImportsChartCard>
  )
}

export function LeadBars({ title, rows, refKey, scope, tab, shafts, tone, bind }: Common & {
  title: string; rows: LeadRow[]; refKey: ImportsRefKey; scope: 'country' | 'supplier'
}) {
  const { colors } = useTheme()
  const unit = tab.unit
  const data = rows.filter((r) => r.lead_time !== null)
  const hidden = rows.length - data.length
  return (
    <ImportsChartCard title={title} tone={tone} {...refProps(bind, refKey)}
      help={{
        what: `Total import lead time in days, for each ${scope}.`,
        how: `ETA Works minus the demand date, averaged over the arrivals from that ${scope} that have both. There is no PO date in the data, so this is not PO-to-Works.${scope === 'supplier' ? ' Shows the top 10 suppliers by arrivals.' : ''}${shafts ? ' Piece-weighted.' : ''}`,
        basis: `Arrivals in the period; the tooltip gives arrived and measured counts in ${unit}.`,
      }}>
      {data.length === 0 ? <Empty text="No lead time can be measured in this window." /> : (
        <div role="img" aria-label={`${title}, horizontal bars in days.`}>
          <ResponsiveContainer width="100%" height={Math.max(180, data.length * 32 + 40)}>
            <BarChart data={data} layout="vertical" margin={{ top: 4, right: 24, left: 8, bottom: 16 }}>
              <CartesianGrid horizontal={false} stroke={colors.line} />
              <XAxis type="number" tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false}
                label={axisLabel('Days', 'x', colors.muted)} />
              <YAxis type="category" dataKey="name" width={130} tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
              <Tooltip {...tooltipStyle} cursor={{ fill: 'rgba(0,0,0,0.05)' }} formatter={(_v, _n, p) => {
                const r = p.payload as LeadRow
                return [`${days(r.lead_time)} days · ${count(r.arrivals)} ${unit} arrived · lead time measured on ${count(r.lead_n)}`, '']
              }} />
              <Bar dataKey="lead_time" fill={CHART_SEQUENCE[2]} radius={[0, 3, 3, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
      {hidden > 0 && <p className="mt-2 text-xs text-muted">{hidden} not shown: no lead time can be measured for them.</p>}
    </ImportsChartCard>
  )
}

export function PipelineChart({ data: payload, tab, shafts, tone, bind }: Common) {
  const { colors } = useTheme()
  const rows = tab.pipeline
  const data = rows.map((r) => ({ ...r, millions: Number((r.value / 1_000_000).toFixed(2)) }))
  const noun = shafts ? 'shaft consignments' : 'consignments'
  const stageText = payload.stages.map((s) => `${s.stage}: ${s.statuses.join(', ')}`).join('. ')
  const last = rows.length ? rows[rows.length - 1].stage : ''
  const lastStatuses = payload.stages.find((s) => s.stage === last)?.statuses.join(' / ') ?? ''
  return (
    <ImportsChartCard title="Pipeline value by stage" tone={tone} {...refProps(bind, 'pipeline')}
      help={{
        what: 'The value in PKR millions sitting at each stage of the import pipeline, with the consignment count (and pieces on Shafts).',
        how: `Stages and the statuses they hold. ${stageText}. All stages except ${last} are open consignments, all time; ${last} is ${lastStatuses} in the period (the Imports hero's rule).`,
        basis: `As of ${payload.today}.`,
      }}>
      <div role="img" aria-label="Bar chart of PKR millions by pipeline stage.">
        <ResponsiveContainer width="100%" height={260}>
          <BarChart data={data} margin={{ top: 10, right: 16, left: 12, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke={colors.line} />
            <XAxis dataKey="stage" tick={{ fill: colors.muted, fontSize: 12 }} tickLine={false} />
            <YAxis tick={{ fill: colors.muted, fontSize: 12 }} axisLine={false} tickLine={false}
              tickFormatter={compactNumber} label={axisLabel('PKR (millions)', 'y', colors.muted)} />
            <Tooltip {...tooltipStyle} cursor={{ fill: 'rgba(0,0,0,0.05)' }} formatter={(_v, _n, p) => {
              const r = p.payload as PipelineRow
              const pcs = r.pieces !== null ? ` · ${count(r.pieces)} pieces` : ''
              return [`${money(r.value)} · ${count(r.count)} ${noun}${pcs} · ${r.statuses.join(', ')}`, '']
            }} />
            <Bar dataKey="millions" fill={BRAND} radius={[3, 3, 0, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <ul className="mt-3 grid grid-cols-1 gap-1 text-xs text-muted sm:grid-cols-2">
        {rows.map((r) => (
          <li key={r.stage}>
            <span className="font-semibold text-ink">{r.stage}</span>: {money(r.value)}, {count(r.count)} {noun}
            {r.pieces !== null && <>, {count(r.pieces)} pieces</>} ({r.statuses.join(', ')})
          </li>
        ))}
      </ul>
      <p className="mt-2 text-xs text-muted">
        {last} is {lastStatuses} in the period; the other stages are open consignments, all time.
      </p>
    </ImportsChartCard>
  )
}
