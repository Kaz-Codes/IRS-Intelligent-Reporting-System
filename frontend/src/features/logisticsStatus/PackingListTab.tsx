import { useCallback, useEffect, useRef, useState, Fragment } from 'react'
import { Button } from '@/components/ui/button'
import { FilterBar } from '@/components/FilterBar'
import { Pagination } from '@/components/Pagination'
import { ApiError } from '@/lib/api/client'
import { getPackingList, exportPackingListExcel, downloadBlob } from '@/lib/api/logistics'
import { apiToPackingListGroup, type PackingListGroup, type PackingListPackage } from '@/lib/api/logisticsMap'

const num = (v: number) => v.toLocaleString('en-US')
const money = (v: number) => v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

const PAGE_SIZE = 25


export function PackingListTab() {
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [page, setPage] = useState(1)

  const [groups, setGroups] = useState<PackingListGroup[]>([])
  const [total, setTotal] = useState(0)
  const [pageCount, setPageCount] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [exporting, setExporting] = useState(false)
  const [expandedKey, setExpandedKey] = useState<string | null>(null)

  const [downloadingKey, setDownloadingKey] = useState<string | null>(null)

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search), 300)
    return () => clearTimeout(timer)
  }, [search])

  const firstRender = useRef(true)
  useEffect(() => {
    if (firstRender.current) { firstRender.current = false; return }
    setPage(1)
  }, [debouncedSearch])

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const { rows, pagination } = await getPackingList({ page, pageSize: PAGE_SIZE, search: debouncedSearch })
      setGroups(rows.map(apiToPackingListGroup))
      setTotal(pagination?.total ?? rows.length)
      setPageCount(pagination?.total_pages ?? 1)
    } catch (err) {
      setError(err instanceof ApiError && err.status === 403
        ? "Signed in, but this account doesn't have permission to view logistics."
        : err instanceof Error ? err.message : 'Could not load the packing list')
      setGroups([])
      setTotal(0)
      setPageCount(0)
    } finally {
      setLoading(false)
    }
  }, [page, debouncedSearch])

  useEffect(() => { void load() }, [load])

  async function doExcel() {
    setExporting(true)
    try {
      const blob = await exportPackingListExcel({ search: debouncedSearch })
      downloadBlob(blob, `packing_list_${new Date().toISOString().slice(0, 10)}.xlsx`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not export')
    } finally {
      setExporting(false)
    }
  }


  async function doGroupExcel(group: PackingListGroup) {
    setDownloadingKey(group.key)
    try {
      const blob = await exportPackingListExcel({ groupKey: group.key })
      const label = group.moNo ?? group.noMoLabel ?? group.key
      downloadBlob(blob, `packing_list_${label}.xlsx`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not export')
    } finally {
      setDownloadingKey(null)
    }
  }

  const shown = loading ? 'Loading…' : `${total} batch${total === 1 ? '' : 'es'}${pageCount > 1 ? ` · page ${page} of ${pageCount}` : ''}`

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="text-xs text-muted">{shown}</span>
        <Button variant="outline" onClick={() => void doExcel()} disabled={exporting || total === 0}>
          {exporting ? 'Exporting…' : 'Export Excel'}
        </Button>
      </div>

      <FilterBar search={{ value: search, onChange: setSearch, placeholder: 'MO number…' }}>
        <></>
      </FilterBar>

      {error && (
        <div className="flex items-center gap-3 rounded-lg bg-risk-bg px-3 py-2 text-sm text-risk">
          <span>{error}</span>
          <button type="button" onClick={() => void load()} className="underline">Retry</button>
        </div>
      )}

      <div className="max-h-[65vh] overflow-auto rounded-xl border border-line bg-surface [scrollbar-width:auto]">
        <table className="w-full min-w-[960px] text-sm">
          <thead className="sticky top-0 z-10 bg-canvas-alt text-xs text-muted shadow-[0_1px_0_var(--color-line)]">
            <tr>
              <th className="px-3 py-2 text-left">MO No.</th>
              <th className="px-3 py-2 text-right">Packages</th>
              <th className="px-3 py-2 text-right">Total Gross Wt (kg)</th>
              <th className="px-3 py-2 text-right">Total Quoted Cost</th>
              <th className="px-3 py-2 text-right">Total Actual Cost</th>
              <th className="px-3 py-2 text-right">Total Savings</th>
              <th className="px-3 py-2 text-left"></th>
            </tr>
          </thead>
          <tbody>
            {groups.length === 0 && (
              <tr>
                <td colSpan={7} className="px-3 py-8 text-center text-muted">
                  {loading ? 'Loading packing list…' : debouncedSearch ? 'No MO matches this search.' : 'No packages to report yet.'}
                </td>
              </tr>
            )}
            {groups.map((g) => {
              const isOpen = expandedKey === g.key
              return (
                <Fragment key={g.key}>
                  <tr
                    className={`cursor-pointer border-t border-line hover:bg-canvas-alt ${isOpen ? 'bg-canvas-alt' : ''}`}
                    onClick={() => setExpandedKey(isOpen ? null : g.key)}
                    aria-expanded={isOpen}
                  >
                    <td className="px-3 py-2 font-semibold tabular-nums">
                      <span className={`mr-1.5 inline-block text-[10px] text-muted transition-transform ${isOpen ? 'rotate-90' : ''}`}>▶</span>
                      {g.moNo ?? (
                        <>
                          <span className="italic text-muted">{g.noMoLabel}</span>
                          <span className="ml-1.5 rounded bg-canvas-alt px-1.5 py-0.5 text-[10px] font-normal text-muted">no MO</span>
                        </>
                      )}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">{g.totalPackages}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{num(g.totalWeightKg)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {g.quotedPackingCost == null ? <span className="text-muted">—</span> : money(g.quotedPackingCost)}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {g.actualPackingCost == null ? <span className="text-muted">—</span> : money(g.actualPackingCost)}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {g.savings === null
                        ? <span className="text-muted">—</span>
                        : <span className={g.savings < 0 ? 'text-[var(--color-risk)]' : 'text-[var(--color-healthy)]'}>{money(g.savings)}</span>}
                    </td>
                    <td className="px-3 py-2" onClick={(e) => e.stopPropagation()}>
                      <button
                        type="button"
                        onClick={() => void doGroupExcel(g)}
                        disabled={downloadingKey === g.key}
                        title="Download this batch's own packing list"
                        className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-muted disabled:opacity-40"
                      >
                        {downloadingKey === g.key ? 'Downloading…' : 'Download'}
                      </button>
                    </td>
                  </tr>
                  {isOpen && (
                    <tr className="border-t border-line bg-canvas-alt/60">
                      <td colSpan={7} className="px-3 py-3">
                        <PackingListGroupDetail group={g} />
                      </td>
                    </tr>
                  )}
                </Fragment>
              )
            })}
          </tbody>
        </table>
      </div>

      {/* Groups are SERVER-paged, so this drives the fetch rather than
          slicing an already-loaded array. */}
      <Pagination page={page} pageCount={pageCount} total={total} pageSize={PAGE_SIZE} onPage={setPage} />
    </div>
  )
}


function days(value: number | null): string {
  if (value == null) return '—'
  return `${value} day${Math.abs(value) === 1 ? '' : 's'}`
}


function PackingListGroupDetail({ group }: { group: PackingListGroup }) {
  const packages = group.packages
  const facts: [string, string][] = [
    ['Packing Works', group.packingWorks.length ? group.packingWorks.join(', ') : '—'],
    ['Colour Code', group.colourCode || '—'],
    ['Packing Status', group.packingStatus || '—'],
    ['First RFD Date', group.firstRfdDate ?? '—'],
    ['Actual RFD Date', group.actualRfdDate ?? '—'],
    ['Target Packing Date', group.targetPackingDate ?? '—'],
    ['Packing Date', group.packingDate ?? '—'],
    ['Packing Delay', days(group.packingDelayDays)],
    ['Target Pkg Material Mfg', group.targetPackingMaterialMfgDate ?? '—'],
    ['Actual Pkg Material Mfg', group.actualPackingMaterialMfgDate ?? '—'],
    ['Pkg Material Mfg Delay', days(group.packingMaterialMfgDelayDays)],
  ]
  return (
    <div className="space-y-3">
      <dl className="grid gap-x-6 gap-y-1.5 text-xs sm:grid-cols-2 lg:grid-cols-4">
        {facts.map(([label, value]) => (
          <div key={label} className="flex flex-col">
            <dt className="text-muted">{label}</dt>
            <dd className="tabular-nums text-ink">{value}</dd>
          </div>
        ))}
      </dl>
      {packages.length === 0 ? (
        <p className="text-xs text-muted">No live packages under this MO.</p>
      ) : (
        <table className="w-full min-w-[640px] text-xs">
          <thead className="text-muted">
            <tr>
              <th className="py-1 pr-3 text-left">Order</th>
              <th className="py-1 pr-3 text-left">Package No.</th>
              <th className="py-1 pr-3 text-right">Box Wt (kg)</th>
              <th className="py-1 pr-3 text-right">L (in)</th>
              <th className="py-1 pr-3 text-right">W (in)</th>
              <th className="py-1 pr-3 text-right">H (in)</th>
              <th className="py-1 pr-3 text-right">Net Wt (kg)</th>
              <th className="py-1 text-right">Gross Wt (kg)</th>
            </tr>
          </thead>
          <tbody className="text-ink">
            {packages.map((p) => <PackingListPackageRow key={p.packageId} p={p} />)}
          </tbody>
        </table>
      )}
    </div>
  )
}


function PackingListPackageRow({ p }: { p: PackingListPackage }) {
  const [itemsOpen, setItemsOpen] = useState(false)
  return (
    <>
      <tr
        className="cursor-pointer border-t border-line/60 hover:bg-canvas-alt/60"
        onClick={() => setItemsOpen((o) => !o)}
        aria-expanded={itemsOpen}
      >
        <td className="py-1.5 pr-3 tabular-nums">
          <span className={`mr-1 inline-block text-[9px] text-muted transition-transform ${itemsOpen ? 'rotate-90' : ''}`}>▶</span>
          {p.orderLabel}
        </td>
        <td className="py-1.5 pr-3 tabular-nums">{p.packageNo ?? '—'}</td>
        <td className="py-1.5 pr-3 text-right tabular-nums">{p.boxWeight == null ? '—' : num(p.boxWeight)}</td>
        <td className="py-1.5 pr-3 text-right tabular-nums">{p.boxLength == null ? '—' : num(p.boxLength)}</td>
        <td className="py-1.5 pr-3 text-right tabular-nums">{p.boxWidth == null ? '—' : num(p.boxWidth)}</td>
        <td className="py-1.5 pr-3 text-right tabular-nums">{p.boxHeight == null ? '—' : num(p.boxHeight)}</td>
        <td className="py-1.5 pr-3 text-right tabular-nums">{p.netWeight == null ? '—' : num(p.netWeight)}</td>
        <td className="py-1.5 text-right tabular-nums">{p.grossWeight == null ? '—' : num(p.grossWeight)}</td>
      </tr>
      {itemsOpen && (
        <tr className="border-t border-line/40 bg-canvas-alt/30">
          <td colSpan={8} className="py-1.5 pl-6 pr-3">
            {p.items.length === 0 ? (
              <span className="text-[11px] text-muted">Nothing allocated to this package yet.</span>
            ) : (
              <table className="w-full max-w-[560px] text-[11px]">
                <thead className="text-muted">
                  <tr>
                    <th className="py-0.5 pr-3 text-left">Job No.</th>
                    <th className="py-0.5 pr-3 text-left">Component</th>
                    <th className="py-0.5 pr-3 text-left">Item Name</th>
                    <th className="py-0.5 text-right">Qty</th>
                  </tr>
                </thead>
                <tbody>
                  {p.items.map((it, i) => (
                    <tr key={i} className="border-t border-line/30">
                      <td className="py-0.5 pr-3 tabular-nums">{it.jobNo || '—'}</td>
                      <td className="py-0.5 pr-3">
                        {it.componentDetail || <span className="italic text-muted">Untitled</span>}
                      </td>
                      <td className="py-0.5 pr-3">{it.itemName || <span className="italic text-muted">Not named</span>}</td>
                      <td className="py-0.5 text-right tabular-nums">{num(it.quantity)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </td>
        </tr>
      )}
    </>
  )
}
