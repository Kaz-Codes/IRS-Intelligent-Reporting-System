import { useEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import {
  Bar, BarChart, CartesianGrid, Cell, Line, LineChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { Loader2, Search, X } from 'lucide-react'
import { tooltipStyle } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { CHART_SEQUENCE } from '@/theme/tokens'
import { compactMoney, money, count, monthLabel } from '@/lib/format'
import { purchasesRefPager } from '@/lib/api/dashboardReferences'
import { getItemPriceSeries } from '@/lib/api/purchasesDashboard'
import type {
  CategoryItemRow, CategorySupplierRow, ItemPriceSeries,
} from '@/lib/api/purchasesDashboard'
import { branchColours } from '@/features/kpis/purchases/branchColour'

const ITEMS_SHOWN = 25


const SUPPLIERS_SHOWN = 8

type Query = Record<string, string | number | boolean | string[] | undefined | null>

export interface CategoryCell {
  category: string

  value: number
  orders: number

  month: string | null
  monthValue: number | null
  monthOrders: number | null

  months: string[]
}

export function CategoryMonthDialog({ cell, query, onClose }: {
  cell: CategoryCell

  query: Query
  onClose: () => void
}) {
  const panelRef = useRef<HTMLDivElement>(null)
  const [items, setItems] = useState<CategoryItemRow[] | null>(null)
  const [suppliers, setSuppliers] = useState<CategorySupplierRow[] | null>(null)
  const [picked, setPicked] = useState<string | null>(null)
  const [showAllItems, setShowAllItems] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [month, setMonth] = useState<string | null>(cell.month)
  const [find, setFind] = useState('')

  const queryKey = JSON.stringify(query)

  useEffect(() => {
    panelRef.current?.focus()
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  useEffect(() => {
    let live = true
    setItems(null); setSuppliers(null); setPicked(null); setError(null)
    setShowAllItems(false); setFind('')

    const selectors = {
      ...query,
      category: cell.category,
      ...(month ? { month } : {}),
      page_size: 500,
    }

    Promise.all([
      purchasesRefPager('category_month_items', selectors)(1, undefined),
      purchasesRefPager('category_month_suppliers', selectors)(1, undefined),
    ])
      .then(([itemSet, supplierSet]) => {
        if (!live) return
        const rows = itemSet.items as unknown as CategoryItemRow[]
        setItems(rows)
        setSuppliers(supplierSet.items as unknown as CategorySupplierRow[])
        setPicked(rows[0]?.item_code ?? null)
      })
      .catch(() => { if (live) setError('Could not load this category.') })

    return () => { live = false }
  }, [cell.category, month, queryKey])  // eslint-disable-line react-hooks/exhaustive-deps

  const term = find.trim().toLowerCase()
  const matched = items && term
    ? items.filter((r) => `${r.item ?? ''} ${r.item_code ?? ''}`
      .toLowerCase().includes(term))
    : items
  const shownItems = matched && !term && !showAllItems
    ? matched.slice(0, ITEMS_SHOWN)
    : matched

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={onClose}>
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="category-month-title"
        tabIndex={-1}
        className="flex max-h-[90vh] w-full max-w-6xl flex-col rounded-xl border border-line bg-surface shadow-lg focus:outline-none"
        onClick={(e) => e.stopPropagation()}>

        <div className="flex items-start justify-between gap-4 border-b border-line px-5 py-4">
          <div className="min-w-0">
            <h2 id="category-month-title"
              className="truncate font-display text-base font-bold text-navy">
              {cell.category}
            </h2>
            {/* THE FIGURES FOLLOW THE CHIP, so everything below is
                checkable against the heading above it: the item list and
                the supplier table each sum to exactly this. */}
            <p className="mt-0.5 text-xs text-muted">
              {money(month ? (cell.monthValue ?? 0) : cell.value)} across{' '}
              {count(month ? (cell.monthOrders ?? 0) : cell.orders)} purchase
              orders
              {items && <> · {count(items.length)} items</>}
              {suppliers && <> · {count(suppliers.length)} suppliers</>}
            </p>
            {/* THE MONTH AS A CLEARABLE CHIP. It is a filter on two of the
                three sections — the price chart below spans the whole
                period either way, and says so. */}
            {/* THE MONTH IS ADJUSTABLE, not merely clearable. The click
                that opened the dialog chose one from a 4-5px target, so the
                reader has to be able to correct it without closing and
                aiming again. The options are the months this category was
                actually bought in — offering an empty one would open onto a
                table with nothing in it. */}
            <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
              <label className="inline-flex items-center gap-1.5">
                <span className="text-muted">Month</span>
                <select
                  value={month ?? ''}
                  onChange={(e) => setMonth(e.target.value || null)}
                  className="rounded-md border border-line bg-surface px-1.5 py-0.5 text-[11px] font-medium text-ink focus:border-ink focus:outline-none">
                  <option value="">The whole period</option>
                  {cell.months.map((m) => (
                    <option key={m} value={m}>{monthLabel(m)}</option>
                  ))}
                </select>
              </label>
              {month && (
                <button type="button" onClick={() => setMonth(null)}
                  className="inline-flex items-center gap-1 font-medium text-ink underline decoration-line underline-offset-2 hover:decoration-ink">
                  <X className="h-3 w-3" /> Clear
                </button>
              )}
              <span className="text-muted">
                {month
                  ? '— what was bought, each purchase of it and who sold it, that month.'
                  : `— all ${count(cell.months.length)} months this category was bought in.`}
              </span>
            </div>
          </div>
          <button type="button" onClick={onClose} aria-label="Close"
            className="shrink-0 rounded p-1 text-muted hover:bg-canvas-alt hover:text-ink">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">
          {error && <p className="text-sm text-risk">{error}</p>}

          {!items && !error && (
            <p className="flex items-center gap-2 py-12 text-sm text-muted">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading this category…
            </p>
          )}

          {items && items.length === 0 && (
            <p className="py-12 text-sm text-muted">
              Nothing is recorded against this category
              {month ? ` in ${monthLabel(month)}` : ' in this period'}.
            </p>
          )}

          {items && items.length > 0 && matched && matched.length === 0 && (
            <p className="py-8 text-sm text-muted">
              None of this category’s {count(items.length)} items matches
              “{find.trim()}”.
            </p>
          )}

          {shownItems && shownItems.length > 0 && (
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
              {/* ------------------------------------------- the items */}
              <div className="min-w-0">
                <h3 className="mb-1.5 text-xs font-semibold text-ink">
                  What was bought{month ? ` in ${monthLabel(month)}` : ''}
                </h3>
                <p className="mb-2 text-[11px] leading-snug text-muted">
                  Ranked by spend. <strong>Pick one</strong> to see what it has
                  cost and who sold it.
                </p>
                <div className="relative mb-1.5">
                  <Search className="pointer-events-none absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted" />
                  <input
                    type="search"
                    value={find}
                    onChange={(e) => setFind(e.target.value)}
                    placeholder="Search by name or code…"
                    aria-label="Search the items"
                    className="w-full rounded-md border border-line bg-surface py-1 pl-7 pr-7 text-[11px] text-ink placeholder:text-muted focus:border-ink focus:outline-none"
                  />
                  {find && (
                    <button type="button" onClick={() => setFind('')}
                      aria-label="Clear the search"
                      className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-muted hover:text-ink">
                      <X className="h-3 w-3" />
                    </button>
                  )}
                </div>
                <div className="max-h-[420px] overflow-y-auto rounded-lg border border-line/60">
                  <table className="w-full text-[11px]">
                    <thead className="sticky top-0 bg-canvas-alt/90">
                      <tr className="text-left text-muted">
                        <th className="px-2 py-1.5 font-medium">Item</th>
                        <th className="px-2 py-1.5 text-right font-medium">Spend</th>
                        <th className="px-2 py-1.5 text-right font-medium">Sup.</th>
                      </tr>
                    </thead>
                    <tbody>
                      {shownItems.map((r) => {
                        const on = r.item_code === picked
                        return (
                          <tr key={r.id}
                            onClick={() => setPicked(r.item_code)}
                            className={`cursor-pointer border-t border-line/60 ${
                              on ? 'bg-brand-soft' : 'hover:bg-canvas-alt'}`}>
                            <td className="max-w-0 px-2 py-1.5"
                              title={`${r.item ?? ''} (${r.item_code ?? ''})`}>
                              <span className={`block truncate ${
                                on ? 'font-semibold text-ink' : 'text-ink'}`}>
                                {r.item ?? r.item_code}
                              </span>
                              <span className="block truncate text-[10px] tabular-nums text-muted">
                                {r.item_code} · {r.spend_pct.toFixed(1)}%
                              </span>
                            </td>
                            <td className="whitespace-nowrap px-2 py-1.5 text-right tabular-nums text-ink">
                              {compactMoney(r.spend)}
                            </td>
                            <td className="px-2 py-1.5 text-right tabular-nums text-muted">
                              {r.suppliers}
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                  </table>
                </div>
                {items && !term && items.length > ITEMS_SHOWN && (
                  <button type="button" onClick={() => setShowAllItems((v) => !v)}
                    aria-expanded={showAllItems}
                    className="mt-1 text-[10px] font-medium text-ink underline decoration-line underline-offset-2 hover:decoration-ink">
                    {showAllItems
                      ? `Show the ${ITEMS_SHOWN} largest only`
                      : `+${count((items?.length ?? 0) - ITEMS_SHOWN)} more items`}
                  </button>
                )}
                {term && (
                  <p className="mt-1 text-[10px] text-muted">
                    {count(matched?.length ?? 0)} of {count(items?.length ?? 0)}{' '}
                    items match “{find.trim()}”.
                  </p>
                )}
              </div>

              {/* --------------------------------- the picked item's price */}
              <div className="min-w-0">
                {picked
                  ? <ItemPrice itemCode={picked} query={query} month={month} />
                  : <p className="py-12 text-sm text-muted">Pick an item.</p>}
              </div>
            </div>
          )}

          {/* ------------------------------- the cell's own suppliers */}
          {suppliers && suppliers.length > 0 && (
            <div className="mt-6 border-t border-line pt-4">
              <h3 className="mb-1.5 text-xs font-semibold text-ink">
                Every supplier of this category
                {month ? `, in ${monthLabel(month)}` : ', over the period'}
              </h3>
              <p className="mb-2 text-[11px] leading-snug text-muted">
                Across all its items — the shares sum to the{' '}
                {money(month ? (cell.monthValue ?? 0) : cell.value)} above.
              </p>
              <div className="max-h-[220px] overflow-y-auto rounded-lg border border-line/60">
                <table className="w-full text-[11px]">
                  <thead className="sticky top-0 bg-canvas-alt/90">
                    <tr className="text-left text-muted">
                      <th className="px-2 py-1.5 font-medium">Supplier</th>
                      <th className="px-2 py-1.5 text-right font-medium">Spend</th>
                      <th className="px-2 py-1.5 text-right font-medium">Share</th>
                      <th className="px-2 py-1.5 text-right font-medium">Orders</th>
                    </tr>
                  </thead>
                  <tbody>
                    {suppliers.map((r) => (
                      <tr key={r.id} className="border-t border-line/60">
                        <td className="max-w-0 truncate px-2 py-1.5 text-ink"
                          title={r.reference}>{r.reference}</td>
                        <td className="whitespace-nowrap px-2 py-1.5 text-right tabular-nums text-ink">
                          {money(r.spend)}
                        </td>
                        <td className="px-2 py-1.5 text-right tabular-nums text-muted">
                          {r.spend_pct.toFixed(1)}%
                        </td>
                        <td className="px-2 py-1.5 text-right tabular-nums text-muted">
                          {count(r.orders)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>,
    document.body,
  )
}


function ItemPrice({ itemCode, query, month }: {
  itemCode: string
  query: Query

  month: string | null
}) {
  const { colors } = useTheme()
  const [series, setSeries] = useState<ItemPriceSeries | null | 'loading'>('loading')
  const [error, setError] = useState(false)
  const queryKey = JSON.stringify(query)

  useEffect(() => {
    let live = true
    setSeries('loading'); setError(false)
    getItemPriceSeries(itemCode, query as never, month)
      .then((s) => { if (live) setSeries(s) })
      .catch(() => { if (live) setError(true) })
    return () => { live = false }
  }, [itemCode, month, queryKey])  // eslint-disable-line react-hooks/exhaustive-deps

  const unit = useMemo(() => {
    if (series === 'loading' || !series) return 'unit'
    return series.basis === 'weight' ? 'kg' : (series.uom ?? 'unit')
  }, [series])

  if (error) return <p className="py-12 text-sm text-risk">Could not load this item.</p>
  if (series === 'loading') {
    return (
      <p className="flex items-center gap-2 py-12 text-sm text-muted">
        <Loader2 className="h-4 w-4 animate-spin" /> Loading the price history…
      </p>
    )
  }
  if (!series) {
    return (
      <p className="py-12 text-sm text-muted">
        This item has no purchases in the selected period.
      </p>
    )
  }

  const colour = CHART_SEQUENCE[0]
  const sellers = series.suppliers.slice(0, SUPPLIERS_SHOWN)
  const restSpend = series.suppliers.slice(SUPPLIERS_SHOWN)
    .reduce((n, s) => n + s.spend, 0)

  return (
    <>
      <h3 className="mb-0.5 truncate text-xs font-semibold text-ink"
        title={`${series.item ?? ''} (${series.item_code ?? ''})`}>
        {series.item ?? series.item_code} — price per {unit}
        {month ? ` in ${monthLabel(month)}` : ', month by month'}
      </h3>
      {/* WHAT THE PRICE IS PER, AND OVER WHAT. A rate with no unit beside
          it is the thing this card most easily gets wrong: the same item
          can be priced per piece on one line and per kilogram on another,
          and the server pinned one of them. */}
      <p className="mb-2 text-[11px] leading-snug text-muted">
        {series.low !== null && series.high !== null
          ? <>{money(series.low)} – {money(series.high)} per {unit}
            {month
              ? <> across {count(series.purchases.length)} purchases</>
              : <> over {count(series.months)} months</>}</>
          : <>No purchase of this item carries a comparable unit price
            {month ? ` in ${monthLabel(month)}` : ''}.</>}
        {' · '}{count(series.orders_used)} purchase orders
        {series.orders_excluded > 0 && (
          <span title="A different price basis, no reconciling price, or a zero amount">
            {' '}· {count(series.orders_excluded)} not comparable
          </span>
        )}
      </p>

      {month ? <PurchaseBars series={series} unit={unit} /> : (
        series.points.length > 1 ? (
        <ResponsiveContainer width="100%" height={200}>
          <LineChart data={series.points} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={colors.line} vertical={false} />
            <XAxis dataKey="month" tick={{ fill: colors.muted, fontSize: 10 }}
              tickLine={false} tickFormatter={monthLabel} minTickGap={32} />
            {/* NOT PINNED TO ZERO. The subject of a price chart is the
                MOVEMENT; a zero baseline squashes a 150-to-200 swing into
                the top quarter of the plot. */}
            <YAxis tick={{ fill: colors.muted, fontSize: 10 }} axisLine={false}
              tickLine={false} width={52} tickCount={4} domain={['auto', 'auto']}
              tickFormatter={(v: number) => compactMoney(v)} />
            <Tooltip {...tooltipStyle}
              labelFormatter={(m) => monthLabel(String(m))}
              formatter={(v, _n, row) => {
                const p = row?.payload as ItemPriceSeries['points'][number] | undefined
                const who = (p?.suppliers ?? [])
                  .map((s) => `${s.supplier}${s.price !== null ? ` @ ${money(s.price)}` : ''}`)
                  .join(' · ')
                return [
                  `${money(Number(v))} per ${unit} · ${count(p?.orders ?? 0)} purchase orders`
                  + (who ? ` — ${who}` : ''),
                  'Weighted avg price',
                ]
              }} />
            <Line type="monotone" dataKey="price" stroke={colour} strokeWidth={1.75}
              connectNulls={false}
              dot={{ r: 2 }} activeDot={{ r: 4 }} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
        ) : (
          <p className="py-8 text-[11px] leading-snug text-muted">
            {series.points.length === 1
              ? `Bought in one month only — ${money(series.points[0].price ?? 0)} per ${unit}. One point is not a trend.`
              : 'No month of this item carries a comparable unit price.'}
          </p>
        )
      )}

      {/* ------------------------------------- the supplier comparison */}
      {sellers.length > 0 && (
        <div className="mt-3">
          <h4 className="mb-1 text-[11px] font-semibold text-ink">
            Who sold it, and at what
            {month ? ` — ${monthLabel(month)}` : ' — over the period'}
          </h4>
          {/* THE COMPARISON SENTENCE IS THE SERVER'S, so it cannot disagree
              with the rows under it — and it appears only where there are
              two sellers to compare, which is the usual case across a
              window and the rare one inside a single month. */}
          {series.spread && series.spread.ratio !== null ? (
            <p className="mb-1.5 text-[11px] leading-snug text-muted">
              <strong>{series.spread.cheapest}</strong> charged{' '}
              {money(series.spread.cheapest_price ?? 0)} and{' '}
              <strong>{series.spread.dearest}</strong>{' '}
              {money(series.spread.dearest_price ?? 0)} per {unit} —{' '}
              <strong>{series.spread.ratio}×</strong> apart
              {month ? ` in ${monthLabel(month)}` : ' over this period'}.
            </p>
          ) : (
            <p className="mb-1.5 text-[11px] leading-snug text-muted">
              Only one supplier of this item carries a comparable price
              {month ? ` in ${monthLabel(month)}` : ' in this period'}, so
              there is nothing to compare it against.
            </p>
          )}
          <div className="max-h-[180px] overflow-y-auto rounded-lg border border-line/60">
            <table className="w-full text-[11px]">
              <thead className="sticky top-0 bg-canvas-alt/90">
                <tr className="text-left text-muted">
                  <th className="px-2 py-1.5 font-medium">Supplier</th>
                  <th className="px-2 py-1.5 text-right font-medium">Per {unit}</th>
                  <th className="px-2 py-1.5 text-right font-medium">Spend</th>
                  {/* ORDERS, NOT MONTHS, by instruction. With a month set
                      "months" is 1 on every row and says nothing; the order
                      count is what the row rests on either way, and it is
                      this screen's unit throughout. */}
                  <th className="px-2 py-1.5 text-right font-medium">Orders</th>
                </tr>
              </thead>
              <tbody>
                {sellers.map((s) => (
                  <tr key={s.supplier} className="border-t border-line/60">
                    <td className="max-w-0 truncate px-2 py-1.5 text-ink"
                      title={s.supplier}>{s.supplier}</td>
                    <td className="whitespace-nowrap px-2 py-1.5 text-right tabular-nums text-ink">
                      {s.price !== null ? money(s.price) : '—'}
                    </td>
                    <td className="whitespace-nowrap px-2 py-1.5 text-right tabular-nums text-muted">
                      {compactMoney(s.spend)}
                    </td>
                    <td className="px-2 py-1.5 text-right tabular-nums text-muted">
                      {count(s.orders)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {series.suppliers.length > SUPPLIERS_SHOWN && (
            <p className="mt-1 text-[10px] text-muted">
              +{count(series.suppliers.length - SUPPLIERS_SHOWN)} more suppliers,{' '}
              {compactMoney(restSpend)} between them.
            </p>
          )}
        </div>
      )}
    </>
  )
}

function PurchaseBars({ series, unit }: { series: ItemPriceSeries; unit: string }) {
  const { colors } = useTheme()
  const rows = series.purchases.filter((r) => r.price !== null)

  if (rows.length === 0) {
    return (
      <p className="py-8 text-[11px] leading-snug text-muted">
        No purchase of this item in this month carries a comparable unit
        price.
      </p>
    )
  }

  if (rows.length === 1) {
    const only = rows[0]
    return (
      <p className="py-8 text-[11px] leading-snug text-muted">
        <strong>One purchase</strong> this month —{' '}
        {money(only.price ?? 0)} per {unit} from{' '}
        <strong>{only.supplier}</strong>
        {only.date ? ` on ${only.date}` : ''}
        {only.order ? ` (${only.order})` : ''}. Nothing to compare it
        against; clear the month to see the item's whole history.
      </p>
    )
  }

  const order = [...new Set(rows.map((r) => r.supplier))]
  const colourOf = branchColours(order)
  const data = rows.map((r, i) => ({
    ...r,
    label: r.date ? String(r.date).slice(5) : `#${i + 1}`,
  }))

  return (
    <>
      <ResponsiveContainer width="100%" height={200}>
        <BarChart data={data} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={colors.line} vertical={false} />
          <XAxis dataKey="label" tick={{ fill: colors.muted, fontSize: 10 }}
            tickLine={false} interval={0} />
          {/* NOT PINNED TO ZERO — the subject is the DIFFERENCE between
              these purchases, and a zero baseline flattens it. */}
          <YAxis tick={{ fill: colors.muted, fontSize: 10 }} axisLine={false}
            tickLine={false} width={52} tickCount={4} domain={['auto', 'auto']}
            tickFormatter={(v: number) => compactMoney(v)} />
          <Tooltip {...tooltipStyle}
            formatter={(v, _n, row) => {
              const r = row?.payload as (typeof data)[number] | undefined
              return [
                `${money(Number(v))} per ${unit} · ${money(r?.spend ?? 0)}`
                + ` · ${count(r?.base ?? 0)} ${unit}`,
                r?.supplier ?? '',
              ]
            }}
            labelFormatter={(l, payload) => {
              const r = payload?.[0]?.payload as (typeof data)[number] | undefined
              return r?.order ? `${r.date} — ${r.order}` : String(l)
            }} />
          <Bar dataKey="price" radius={[3, 3, 0, 0]} isAnimationActive={false}>
            {data.map((r, i) => (
              <Cell key={i} fill={colourOf(r.supplier)} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      {/* THE LEGEND ONLY EARNS ITS PLACE WITH TWO SELLERS. With one, every
          bar is the same colour and naming it twice is noise — the table
          below already says who. */}
      {order.length > 1 && (
        <div className="mt-1 flex flex-wrap gap-x-3 gap-y-0.5 text-[10px] text-muted">
          {order.map((name) => (
            <span key={name} className="inline-flex items-center gap-1">
              <span className="h-2 w-2 rounded-sm"
                style={{ background: colourOf(name) }} />
              {name}
            </span>
          ))}
        </div>
      )}
    </>
  )
}
