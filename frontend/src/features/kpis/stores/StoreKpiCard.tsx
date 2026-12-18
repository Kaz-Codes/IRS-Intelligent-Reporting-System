import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, CardContent } from '@/components/ui/card'
import { MetricInfo } from '@/components/MetricInfo'
import { ReferenceList, type ReferencePager } from '@/components/ReferenceList'
import { Insight } from '@/features/kpis/Insight'
import { useTheme } from '@/theme/ThemeContext'
import { tooltipStyle } from '@/components/charts/utils'
import { count, kpiValue } from '@/lib/kpiFormat'
import type { Kpi, ScopeDef, TabKey } from '@/lib/api/kpisStores'
import { StatusBadge } from './ui'

export type RefPagerFactory = (key: string, scope: string) => ReferencePager


export const scopeShort = (key: string, scopes: Record<string, ScopeDef>) =>
  key === 'GROUP' || !scopes[key] || scopes[key].codes.length > 1 ? (scopes[key]?.label ?? key) : key

export function StoreKpiCard({ kpi, tab, scopeKeys, primary, scopes, pager }: {
  kpi: Kpi
  tab: TabKey

  scopeKeys: string[]

  primary: string
  scopes: Record<string, ScopeDef>
  pager: RefPagerFactory
}) {
  const { colors } = useTheme()
  const title = kpi.name
  const help = {
    what: kpi.description,
    how: kpi.formula,
    standard: kpi.target,
    notes: [
      { label: 'Window', text: `${kpi.window.text}${kpi.window.detail ? ` (${kpi.window.detail})` : ''}` },
      { label: 'Source', text: kpi.source },
      { label: 'Review', text: `${kpi.cadence}, owned by ${kpi.owner}` },
    ],
  }
  const refs = kpi.refs?.[tab]
  const cur = kpi.values?.[primary]

  const factoryKeys = scopeKeys.filter((k) => (scopes[k]?.codes ?? []).length === 1)
  const data = factoryKeys.map((k) => ({
    name: scopeShort(k, scopes),
    value: kpi.values?.[k]?.value ?? null,
    status: kpi.values?.[k]?.status ?? null,
  }))
  const fill = (s: string | null) => (s === 'on_target' ? colors.healthy : s === 'off_target' ? colors.risk : colors.muted)
  const tallest = Math.max(0, ...data.map((d) => d.value ?? 0))
  const axisWidth = Math.min(120, Math.max(48, Math.ceil(kpiValue(kpi.unit, tallest * 1.25).length * 6.6) + 14))

  return (
    <Card><CardContent className="flex flex-col gap-3 p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted">{kpi.pillar}</p>
          <h4 className="text-sm font-semibold text-ink">{kpi.name}</h4>
        </div>
        <span className="flex shrink-0 items-center gap-1.5">
          {refs && <ReferenceList label={title} refs={refs} fetchPage={pager(kpi.key, primary)} lazy />}
          <MetricInfo help={help} label={title} wide />
        </span>
      </div>

      <div role="img" aria-label={`${title} by ${factoryKeys.map((k) => scopeShort(k, scopes)).join(', ')}`}
        style={{ width: '100%', height: 200 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} margin={{ top: 20, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid vertical={false} stroke={colors.line} />
            <XAxis dataKey="name" interval={0} tick={{ fill: colors.ink, fontSize: 14, fontWeight: 600 }} tickLine={false}
              axisLine={{ stroke: colors.line }} />
            <YAxis width={axisWidth} tick={{ fill: colors.muted, fontSize: 11 }} axisLine={false} tickLine={false}
              tickFormatter={(v: number) => kpiValue(kpi.unit, v)} />
            <Tooltip {...tooltipStyle} formatter={(v) => [kpiValue(kpi.unit, Number(v)), kpi.name]}
              cursor={{ fill: colors.canvasAlt }} />
            <Bar dataKey="value" radius={[3, 3, 0, 0]}>
              {data.map((d) => <Cell key={d.name} fill={fill(d.status)} />)}
              <LabelList dataKey="value" position="top" fontSize={11} fill={colors.ink}
                formatter={(v: unknown) => (typeof v === 'number' ? kpiValue(kpi.unit, v) : '')} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* One factory per row, in the business order the payload gives. Two columns
          would read DCL / BF / BF2 down the left whichever way the grid flows. */}
      <ul className="flex flex-col gap-1">
        {factoryKeys.map((k) => {
          const v = kpi.values?.[k]
          return (
            <li key={k} className="flex items-center justify-between gap-2">
              <span className="text-sm font-semibold text-ink">{scopeShort(k, scopes)}</span>
              <span className="flex items-center gap-1.5">
                <span className="text-sm font-semibold tabular-nums text-ink">{kpiValue(kpi.unit, v?.value)}</span>
                <StatusBadge status={v?.status ?? null} />
              </span>
            </li>
          )
        })}
      </ul>

      <div className="rounded-lg border border-line bg-canvas-alt px-3 py-2">
        <p className="text-xs text-muted">{scopes[primary]?.label ?? primary}</p>
        <p className="text-xl font-semibold tabular-nums text-ink">{kpiValue(kpi.unit, cur?.value)}</p>
        {cur?.support?.length ? (
          <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-0.5 text-xs text-muted">
            {cur.support.map((s) => (
              <li key={s.label}>{s.label}: <span className="font-semibold tabular-nums text-ink">{kpiValue(s.kind, s.value)}</span></li>
            ))}
          </ul>
        ) : null}
        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
          <span className="text-muted">Target: <span className="font-semibold text-ink">{kpi.target}</span></span>
          <StatusBadge status={cur?.status ?? null} />
          {cur?.gap_text && <span className="text-ink">{cur.gap_text}</span>}
        </div>
      </div>

      {cur?.buckets && cur.buckets.length > 0 && (
        <div>
          <p className="mb-1 text-xs font-semibold text-ink">Age of open lines (days)</p>
          <div role="img" aria-label={`${kpi.name} age buckets`} style={{ width: '100%', height: 120 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={cur.buckets} margin={{ top: 14, right: 8, left: 0, bottom: 0 }}>
                <XAxis dataKey="label" interval={0} tick={{ fill: colors.muted, fontSize: 11 }} tickLine={false}
                  axisLine={{ stroke: colors.line }} />
                <Tooltip {...tooltipStyle} formatter={(v) => [count(Number(v)), 'Lines']} cursor={{ fill: colors.canvasAlt }} />
                <Bar dataKey="count" fill={colors.muted} radius={[3, 3, 0, 0]}>
                  <LabelList dataKey="count" position="top" fontSize={10} fill={colors.ink}
                    formatter={(v: unknown) => (typeof v === 'number' ? count(v) : '')} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <Insight text={kpi.insights?.[tab]} />
    </CardContent></Card>
  )
}
