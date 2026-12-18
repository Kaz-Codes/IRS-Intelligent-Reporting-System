import {
  Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { tooltipStyle, compactNumber } from '@/components/charts/utils'
import { useTheme } from '@/theme/ThemeContext'
import { money, count, monthLabel } from '@/lib/format'

export { monthLabel }
import { branchColours } from '@/features/kpis/purchases/branchColour'
import type { TopItemByMonth } from '@/lib/api/purchasesDashboard'

export function orNotRecorded(value: string | null | undefined) {
  return value && String(value).trim() ? String(value) : null
}


export function TopItemMonths({ data }: { data: TopItemByMonth }) {
  const { colors } = useTheme()
  if (!data.rows.length) return null

  const order = [...new Set(data.rows.map((r) => r.item_code ?? ''))]
  const colourOf = branchColours(order)

  return (
    <ResponsiveContainer width="100%" height={300}>
      <BarChart data={data.rows} margin={{ top: 8, right: 8, left: 0, bottom: 4 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={colors.line} vertical={false} />
        <XAxis dataKey="month" tick={{ fill: colors.muted, fontSize: 11 }}
          tickLine={false} tickFormatter={monthLabel} minTickGap={28} />
        <YAxis tick={{ fill: colors.muted, fontSize: 11 }} axisLine={false}
          tickLine={false} width={52} tickFormatter={compactNumber} />
        <Tooltip {...tooltipStyle}
          labelFormatter={(m) => monthLabel(String(m))}
          formatter={(v, _n, item) => {
            const row = item?.payload as {
              item: string; item_code: string; uom: string | null
              value: number; orders: number; items: number
            } | undefined
            return [
              `${count(Number(v))} ${row?.uom ?? ''} · ${money(row?.value ?? 0)}`
              + ` · ${count(row?.orders ?? 0)} purchase orders`
              + ` · biggest of ${count(row?.items ?? 0)} items`,
              `${row?.item ?? ''} (${row?.item_code ?? ''})`,
            ]
          }} />
        <Bar dataKey="quantity" radius={[3, 3, 0, 0]} isAnimationActive={false}>
          {data.rows.map((r) => (
            <Cell key={r.month} fill={colourOf(r.item_code ?? '')} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

/* THE SIX-PANEL PRICE GRID WAS HERE, AND IS GONE.
 *
 * `ItemPriceGrid` drew unit price over time for the six most-purchased
 * items — six of roughly 11,600 item codes, chosen by the server, with no
 * way to reach any of the rest. The question it answered is better asked of
 * an item you pick, so it moved into the dialog that opens off the
 * by-category grid (`CategoryMonthDialog`), where any item in the window can
 * be selected out of a category-month.
 *
 * THE RULE WENT WITH IT UNCHANGED and now lives server-side in
 * `calculations.item_price_series`: weighted (total spent over total bought,
 * never the mean of each line's own rate) and pinned to ONE basis per item,
 * because 777 item codes have lines that reconcile by quantity and lines
 * that reconcile by weight, differing by up to 26x.
 *
 * `PANEL_H` and the `ItemPriceTrend` type went with it; `monthLabel` and
 * `orNotRecorded` stay, because the monthly-winner chart and the
 * most-purchased-item card still use them.
 */
