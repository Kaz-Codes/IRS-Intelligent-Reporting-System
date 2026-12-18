import { useEffect, useState } from 'react'
import { Loader2, Search, X } from 'lucide-react'
import { ChartCard } from '@/components/ChartCard'
import { SegmentedControl } from '@/components/SegmentedControl'
import { Pagination } from '@/components/Pagination'
import { MetricInfo } from '@/components/MetricInfo'
import { useDebounced } from '@/lib/useDebounced'
import { money } from '@/lib/format'
import { INVENTORY_HELP } from '@/lib/metricHelp'
import {
  useInventoryItems, ITEM_CLASSES, type ItemClass,
} from '@/lib/api/inventoryItems'
import { ColumnFilter } from './ColumnFilter'
import { STORES_SECTIONS } from './sections'

function qty(value: number | null): string {
  if (value === null || value === undefined) return '—'
  const n = Number(value)
  return Number.isInteger(n) ? n.toLocaleString()
    : n.toLocaleString(undefined, { maximumFractionDigits: 3 })
}

export function ItemTable({ periodLabel, categories = [], period }: {
  periodLabel: string

  categories?: string[]
  period: { from?: string; to?: string }
}) {
  const [itemClass, setItemClass] = useState<ItemClass>('dead')
  const [page, setPage] = useState(1)
  const [listSearch, setListSearch] = useState('')

  const [branches, setBranches] = useState<string[]>([])
  const [cats, setCats] = useState<string[]>([])
  const [itemTerm, setItemTerm] = useState('')

  const debounced = useDebounced(listSearch)
  const debouncedItem = useDebounced(itemTerm)

  const anyFilter = branches.length > 0 || cats.length > 0 || Boolean(itemTerm)

  const filterKey = `${branches.join('|')}~${cats.join('|')}~${debouncedItem}~${period.from ?? ''}~${period.to ?? ''}`
  useEffect(() => { setPage(1) }, [itemClass, debounced, filterKey])

  const { data, isLoading, isFetching } = useInventoryItems({
    class: itemClass,
    page,
    page_size: 25,
    branch: branches.length ? branches.join(',') : undefined,
    category: cats.length ? cats.join(',') : undefined,
    list_search: [debounced.trim(), debouncedItem.trim()].filter(Boolean).join(' ') || undefined,
    date_from: period.from || undefined,
    date_to: period.to || undefined,
  })

  const rows = data?.items ?? []

  const clearAll = () => { setBranches([]); setCats([]); setItemTerm('') }

  return (
    <ChartCard title="Items">
      <div className="-mt-2 mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-1.5">
          <SegmentedControl options={ITEM_CLASSES} value={itemClass} onChange={setItemClass} />
          <MetricInfo help={INVENTORY_HELP.itemClasses} label="Item classes" />
          {isFetching && !isLoading && (
            <Loader2 size={13} className="animate-spin text-muted motion-reduce:animate-none" />
          )}
        </div>

        <label className="relative">
          <Search size={13} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted" />
          <input
            value={listSearch}
            onChange={(e) => setListSearch(e.target.value)}
            placeholder="Search this table…"
            aria-label="Search the item table"
            className="h-8 w-56 rounded-lg border border-line bg-surface pl-7 pr-2 text-xs text-ink placeholder:text-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20"
          />
        </label>
      </div>

      {/* ABOVE the table, not inside it: a reader who has narrowed the set and
          scrolled down needs the way out to be where they can find it. */}
      {anyFilter && (
        <div className="mb-2 flex flex-wrap items-center gap-2 text-xs text-muted">
          <span>
            Filtered
            {branches.length > 0 && ` · ${branches.length} branch${branches.length === 1 ? '' : 'es'}`}
            {cats.length > 0 && ` · ${cats.length} categor${cats.length === 1 ? 'y' : 'ies'}`}
            {itemTerm && ` · item “${itemTerm}”`}
          </span>
          <button type="button" onClick={clearAll}
            className="inline-flex items-center gap-1 text-brand hover:underline">
            <X size={11} /> Clear filters
          </button>
        </div>
      )}

      {/* Ten columns of item names and rupee figures is wider than the card on
          a laptop, so it scrolls in ITS OWN container. The page body must
          never scroll sideways. */}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[64rem] border-collapse text-sm">
          <thead>
            <tr className="border-b border-line text-xs uppercase tracking-wide text-muted">
              <th className="px-2 py-2 text-left font-semibold">Item Code</th>
              <th className="px-2 py-2 text-left font-semibold">
                <span className="inline-flex items-center">
                  Item Name
                  <ColumnFilter label="Item" textValue={itemTerm} onTextChange={setItemTerm} />
                </span>
              </th>
              <th className="px-2 py-2 text-left font-semibold">Specification</th>
              {/* The two new columns sit right after the description, so the
                  reader has identified the item before being told where it is
                  and what kind of thing it is. */}
              <th className="px-2 py-2 text-left font-semibold">
                <span className="inline-flex items-center">
                  Branch
                  <ColumnFilter label="Branch" options={STORES_SECTIONS.map((s) => s.branch)}
                    selected={branches} onChange={setBranches} />
                </span>
              </th>
              <th className="px-2 py-2 text-left font-semibold">
                <span className="inline-flex items-center">
                  Category
                  <ColumnFilter label="Category" options={categories} searchable
                    selected={cats} onChange={setCats} />
                </span>
              </th>
              {/* ONE quantity column and ONE value column, both the AVAILABLE
                  figure. There used to be a Quantity column (stock, held
                  included) beside Available, and a Value column that was
                  stock value — two pairs of numbers where the rest of the
                  page shows one, and the reader had to know which of each
                  pair the tiles above were counting. */}
              <th className="px-2 py-2 text-right font-semibold">Available Qty</th>
              <th className="px-2 py-2 text-right font-semibold">Available Value</th>
              <th className="px-2 py-2 text-right font-semibold">
                <span className="inline-flex items-center gap-1">
                  Days of Cover
                  <MetricInfo help={INVENTORY_HELP.daysOfCover} label="Days of Cover" />
                </span>
              </th>
              {/* The period is in the HEADER, not a footnote: this column
                  moves with the page's issuance window and every other
                  column does not. */}
              <th className="px-2 py-2 text-right font-semibold">Issued · {periodLabel}</th>
            </tr>
          </thead>
          <tbody>
            {isLoading && (
              <tr><td colSpan={9} className="px-2 py-10 text-center text-sm text-muted">Loading items…</td></tr>
            )}
            {!isLoading && rows.length === 0 && (
              <tr><td colSpan={9} className="px-2 py-10 text-center text-sm text-muted">
                No stock positions in this class match the current filters.
              </td></tr>
            )}
            {rows.map((r) => (
              <tr key={`${r.item_code}-${r.branch}-${r.name}`} className="border-b border-line/60 tabular-nums">
                <td className="px-2 py-2 text-left font-medium text-ink">{r.item_code ?? '—'}</td>
                <td className="px-2 py-2 text-left text-ink">{r.name ?? '—'}</td>
                <td className="px-2 py-2 text-left text-muted">{r.specification ?? '—'}</td>
                {/* The code with the company name on hover — BF and NEN are
                    different companies and the code alone misreads. */}
                <td className="px-2 py-2 text-left text-ink" title={r.branch_name ?? undefined}>
                  {r.branch ?? '—'}
                </td>
                <td className="px-2 py-2 text-left text-muted">{r.category ?? 'Uncategorised'}</td>
                <td className="px-2 py-2 text-right text-ink">{qty(r.available_qty)}</td>
                <td className="px-2 py-2 text-right text-ink">{money(Number(r.available_value ?? 0))}</td>
                <td className="px-2 py-2 text-right text-ink">
                  {r.days_of_cover === null || r.days_of_cover === undefined
                    ? '—' : r.days_of_cover.toFixed(1)}
                </td>
                <td className="px-2 py-2 text-right text-ink">{money(Number(r.issued_value ?? 0))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {data && (
        <Pagination
          page={data.page}
          pageCount={data.pages}
          total={data.total}
          pageSize={data.page_size}
          onPage={setPage}
        />
      )}
    </ChartCard>
  )
}
