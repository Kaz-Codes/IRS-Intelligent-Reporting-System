import { useState } from 'react'
import {
  CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { ChevronDown, ChevronUp, Search, X } from 'lucide-react'
import { tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { CHART_SEQUENCE } from '@/theme/tokens'
import { compactMoney, money, count, monthLabel } from '@/lib/format'
import type { CategoryMonthlyValue } from '@/lib/api/purchasesDashboard'
import { CategoryMonthDialog, type CategoryCell } from './CategoryMonthDialog'

const PANEL_H = 128

type Query = Record<string, string | number | boolean | string[] | undefined | null>

export function CategoryValueTrend({ data, query }: {
  data: CategoryMonthlyValue

  query: Query
}) {
  const { colors } = useTheme()
  const [expanded, setExpanded] = useState(false)
  const [find, setFind] = useState('')
  const [open, setOpen] = useState<CategoryCell | null>(null)

  if (!data.series.length || !data.rows.length) return null

  const hidden = Math.max(0, data.categories - data.shown)
  const term = find.trim().toLowerCase()
  const matches = term
    ? data.series.filter((s) => !s.overall
      && s.category.toLowerCase().includes(term))
    : []
  const visible = term
    ? matches
    : expanded
      ? data.series
      : data.series.filter((s) => s.overall || s.rank <= data.shown)

  const colour = CHART_SEQUENCE[0]

  return (
    <>
      <div className="mb-2.5 flex items-center gap-2">
        <div className="relative w-full max-w-xs">
          <Search className="pointer-events-none absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
          <input
            type="search"
            value={find}
            onChange={(e) => setFind(e.target.value)}
            placeholder={`Search ${data.categories} categories…`}
            aria-label="Search categories"
            className="w-full rounded-md border border-line bg-surface py-1 pl-7 pr-7 text-xs text-ink placeholder:text-muted focus:border-ink focus:outline-none"
          />
          {find && (
            <button type="button" onClick={() => setFind('')}
              aria-label="Clear the search"
              className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-muted hover:text-ink">
              <X className="h-3 w-3" />
            </button>
          )}
        </div>
        {term && (
          <span className="text-[11px] text-muted">
            {count(matches.length)} of {count(data.categories)} categories
          </span>
        )}
      </div>

      {term && matches.length === 0 && (
        <p className="py-6 text-xs text-muted">
          No category matches “{find.trim()}”.
        </p>
      )}

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 xl:grid-cols-4">
        {visible.map((s) => {
          const stroke = s.overall ? colors.ink : colour
          return (
            <div key={s.key}
              /* THE OPEN PANEL TAKES THE WHOLE ROW. Two measured reasons:
                 supplier names run to 50 characters (median 20, p90 31), so a
                 table in a ~270px panel truncates nearly every row; and a grid
                 row takes the height of its tallest item, so a table inside one
                 panel would leave the three beside it in dead space. Full width
                 fixes both at once. */
              className={`min-w-0 rounded-lg border border-line/60 bg-surface px-2.5 pb-1.5 pt-2 ${
                s.overall ? '' : 'cursor-pointer hover:border-line'}`}>
              <div className="mb-1 flex items-baseline justify-between gap-2">
                <span className="truncate text-xs font-semibold" style={{ color: stroke }}
                  title={s.category}>
                  {s.category}
                </span>
                {/* THE PANEL'S OWN CEILING. The panels do NOT share an axis,
                    so this is what stops two of them being read as comparable
                    heights. It is the server's figure, not one recharts chose
                    for itself. */}
                <span className="shrink-0 text-[10px] tabular-nums text-muted"
                  title={`This panel's tallest month: ${money(s.peak)}`}>
                  peak {compactMoney(s.peak)}
                </span>
              </div>

              <div>
                <div>
                  <ResponsiveContainer width="100%" height={PANEL_H}>
                    <LineChart data={data.rows}
                      margin={{ top: 4, right: 4, left: 0, bottom: 0 }}
                      /* CLICK A MONTH TO OPEN ITS SUPPLIERS. `activeLabel` is
                         the month under the cursor; a click on empty space
                         carries none and is ignored rather than opening the
                         last month hovered. */
                      onClick={(e) => {
                        if (s.overall) return

                        const near = (e as { activeLabel?: string })?.activeLabel
                        const row = near
                          ? data.rows.find((r) => r.month === near)
                          : undefined
                        const bought = row && row[s.key] !== undefined

                        setOpen({
                          category: s.category,
                          value: Number(s.value),
                          orders: Number(s.orders),
                          month: bought ? (near as string) : null,
                          monthValue: bought ? Number(row[s.key]) : null,
                          monthOrders: bought
                            ? Number(row[`${s.key}_orders`] ?? 0) : null,
                          months: data.rows
                            .filter((r) => r[s.key] !== undefined)
                            .map((r) => String(r.month)),
                        })
                      }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={colors.line} vertical={false} />
                      <XAxis dataKey="month" tick={{ fill: colors.muted, fontSize: 9 }}
                        tickLine={false} tickFormatter={monthLabel} minTickGap={44} />
                      <YAxis tick={{ fill: colors.muted, fontSize: 9 }} axisLine={false}
                        tickLine={false} width={44} tickCount={3}
                        tickFormatter={(v: number) => compactMoney(v)} />
                      <Tooltip {...tooltipStyle}
                        labelFormatter={(m) => `${s.category} — ${monthLabel(String(m))}`}
                        formatter={(v, _n, item) => {
                          const row = (item as { payload?: Record<string, number> })?.payload
                          return [
                            `${money(Number(v))} · `
                            + `${count(row?.[`${s.key}_orders`] ?? 0)} purchase orders`
                            + (s.overall ? '' : ' · click to open this category'),
                            'Purchased',
                          ]
                        }} />
                      <Line type="monotone" dataKey={s.key} stroke={stroke}
                        strokeWidth={s.overall ? 2.5 : 1.75}
                        connectNulls={false}
                        dot={false} activeDot={{ r: 3 }} isAnimationActive={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>

              </div>

              <p className="mt-0.5 text-[10px] leading-tight text-muted">
                {count(s.months)} of {data.months.length} months ·{' '}
                {count(s.orders)} purchase orders · {money(s.value)}
              </p>
            </div>
          )
        })}
      </div>

      {/* HOW TO READ IT, AND WHAT IS BEING SHOWN — one visible line, as the
          branch grid carries its own. The counts come from the payload, so the
          sentence cannot drift from the grid beside it. */}
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted">
        <span>
          {term
            ? <>Showing every category matching “{find.trim()}”. Clear the
              search to go back to the biggest {data.shown}.</>
            : <>Showing <strong>All categories</strong> and the{' '}
          <strong>{data.shown} biggest by spend</strong>. Each panel is scaled
          to its own category — compare the shapes, not the heights.{' '}
          <strong>Click a category</strong> to open what it buys, what each
          item has cost over time, and who sold it — the month you click
          starts it off and can be changed or cleared.</>}
        </span>
        {hidden > 0 && !term && (
          <button type="button" onClick={() => setExpanded((v) => !v)}
            aria-expanded={expanded}
            className="inline-flex shrink-0 items-center gap-1 rounded border border-line/70 px-2 py-0.5 font-medium text-ink hover:bg-canvas-alt">
            {expanded
              ? (<><ChevronUp className="h-3 w-3" /> Show {data.shown} biggest only</>)
              : (<><ChevronDown className="h-3 w-3" /> +{hidden} more categories</>)}
          </button>
        )}
      </div>

      {open && (
        <CategoryMonthDialog cell={open} query={query}
          onClose={() => setOpen(null)} />
      )}
    </>
  )
}
