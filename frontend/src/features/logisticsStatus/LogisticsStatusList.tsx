import { useCallback, useEffect, useMemo, useRef, useState, Fragment } from 'react'
import { useNavigate, useSearchParams, Link } from 'react-router-dom'
import { Search, Truck } from 'lucide-react'
import { PageHeader } from '@/components/PageHeader'
import {
  ListColumnFilter, RangeColumnFilter, EMPTY_RANGE, rangeActive, type Range,
} from '@/components/ColumnFilter'
import { TopScrolled, HeaderCell, Clip, plain, withBlanks } from '@/components/ListTable'
import { StatusBadge } from '@/components/StatusBadge'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/features/auth/AuthContext'
import { RowDeleteActions, DELETED_ROW_CLASS } from '@/components/RowDeleteActions'
import { can } from '@/lib/roleAccess'
import {
  orderTypeLabel, jobNumbers, batchDisplayLabel,
  arrivalDelayDays,
} from '@/features/logisticsStatus/schema'
import { Pagination, useSort } from '@/components/Pagination'
import { SegmentedControl } from '@/components/SegmentedControl'
import { ServiceJobsTab } from './ServiceJobsTab'
import { PackingListTab } from './PackingListTab'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { ApiError } from '@/lib/api/client'
import {
  listLogisticsOrders, fetchLogisticsFilterOptions, exportLogisticsExcel, exportLogisticsBatchExcel, downloadBlob,
  reopenLogisticsOrder, deleteLogisticsOrder, undoDeleteLogisticsOrder, createLogisticsBatch,
  type LogisticsQuery,
} from '@/lib/api/logistics'
import {
  apiToRow, totalListPackageNetWeight, totalListPackageGrossWeight, type LogisticsListRow,
} from '@/lib/api/logisticsMap'

const num = (v: number) => v.toLocaleString('en-US')

const PAGE_SIZE = 50


function DelayCell({ days, settled }: { days: number | null; settled: boolean }) {
  if (days === null) return <span className="text-muted" title="No planned arrival date yet">—</span>
  if (days <= 0) {
    return <span className="tabular-nums text-[var(--color-healthy)]">{days === 0 ? 'on time' : `${-days}d early`}</span>
  }
  return (
    <span
      className="inline-block rounded border border-[var(--color-risk)] bg-[var(--color-risk-bg)] px-1.5 py-0.5 text-[11px] tabular-nums text-[var(--color-risk)]"
      title={settled ? 'Arrived later than planned' : 'Past planned arrival, still in transit'}
    >
      {days}d {settled ? 'late' : 'slipping'}
    </span>
  )
}

function jobsOfBatch(order: LogisticsListRow): { jobNos: string; components: string; fallback: boolean } {
  const packed = order.jobs.filter((job) => job.items.some((it) => allocatedInBatch(it.id, order.packages) > 0))
  const fallback = packed.length === 0
  const jobs = fallback ? order.jobs : packed
  const join = (values: (string | undefined | null)[]) =>
    [...new Set(values.map((v) => v?.trim()).filter((v): v is string => !!v))].join(' + ')
  return { jobNos: join(jobs.map((j) => j.jobNo)), components: join(jobs.map((j) => j.componentDetail)), fallback }
}


interface ColumnFilterState {
  moNo: string[]
  orderType: string[]
  mode: string[]
  customer: string[]
  batch: string[]
  jobNo: string[]
  component: string[]
  works: string[]
  incoterm: string[]
  status: string[]
  submitted: string[]
  closed: string[]
  sent: string[]
  net: Range
  gross: Range
  delay: Range
  rfd: Range
  gateOut: Range
}

const EMPTY_COLUMN_FILTERS: ColumnFilterState = {
  moNo: [], orderType: [], mode: [], customer: [], batch: [], jobNo: [], component: [], works: [],
  incoterm: [], status: [], submitted: [], closed: [], sent: [],
  net: EMPTY_RANGE, gross: EMPTY_RANGE, delay: EMPTY_RANGE, rfd: EMPTY_RANGE, gateOut: EMPTY_RANGE,
}

function countActive(c: ColumnFilterState): number {
  return Object.values(c).filter((v) => (Array.isArray(v) ? v.length > 0 : rangeActive(v as Range))).length
}

export function LogisticsStatusList() {
  const navigate = useNavigate()
  const { user } = useAuth()

  const [searchParams] = useSearchParams()
  const [tab, setTab] = useState<'orders' | 'services' | 'packing-list'>(searchParams.get('tab') === 'services' ? 'services' : 'orders')
  const initialServiceType = searchParams.get('serviceType')

  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [cols, setCols] = useState<ColumnFilterState>(EMPTY_COLUMN_FILTERS)
  const setCol = <K extends keyof ColumnFilterState>(key: K) => (value: ColumnFilterState[K]) =>
    setCols((c) => ({ ...c, [key]: value }))
  const activeFilters = countActive(cols)
  const [page, setPage] = useState(1)
  const [expandedId, setExpandedId] = useState<number | null>(null)

  const [rowsRaw, setRowsRaw] = useState<LogisticsListRow[]>([])
  const [total, setTotal] = useState(0)
  const [pageCount, setPageCount] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [exporting, setExporting] = useState(false)

  const [downloadingId, setDownloadingId] = useState<number | null>(null)
  const [reopeningId, setReopeningId] = useState<number | null>(null)
  const [deletingId, setDeletingId] = useState<number | null>(null)
  const [creatingBatchId, setCreatingBatchId] = useState<number | null>(null)

  const [confirmReopen, setConfirmReopen] = useState<LogisticsListRow | null>(null)

  const [statusOptions, setStatusOptions] = useState<string[]>([])
  const [orderTypeOptions, setOrderTypeOptions] = useState<string[]>([])
  const [customerOptions, setCustomerOptions] = useState<string[]>([])
  const [jobNumberOptions, setJobNumberOptions] = useState<string[]>([])
  const [componentOptions, setComponentOptions] = useState<string[]>([])
  const [modeOptions, setModeOptions] = useState<string[]>([])
  const [moOptions, setMoOptions] = useState<string[]>([])
  const [incotermOptions, setIncotermOptions] = useState<string[]>([])
  const [batchOptions, setBatchOptions] = useState<number[]>([])
  const [worksOptions, setWorksOptions] = useState<string[]>([])
  const [optionsError, setOptionsError] = useState<string | null>(null)

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search), 300)
    return () => clearTimeout(timer)
  }, [search])

  const loadOptions = useCallback(() => {
    setOptionsError(null)
    fetchLogisticsFilterOptions()
      .then((options) => {
        setStatusOptions((options.statuses ?? []).map((s) => s.value))
        setOrderTypeOptions((options.order_types ?? []).map((t) => t.value))
        setCustomerOptions(options.customers ?? [])
        setJobNumberOptions(options.job_numbers ?? [])
        setComponentOptions(options.component_details ?? [])
        setModeOptions(options.shipment_modes ?? [])
        setMoOptions(options.mo_nos ?? [])
        setIncotermOptions(options.incoterms ?? [])
        setBatchOptions(options.batch_nos ?? [])
        setWorksOptions(options.works ?? [])
      })
      .catch((err) => {
        setOptionsError(err instanceof Error ? err.message : 'Could not load filter options')
      })
  }, [])

  useEffect(() => { loadOptions() }, [loadOptions])


  async function handleDelete(id: number, restore: boolean) {
    setDeletingId(id)
    setError(null)
    try {
      if (restore) await undoDeleteLogisticsOrder(id)
      else await deleteLogisticsOrder(id)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message
        : `Could not ${restore ? 'restore' : 'delete'} this order`)
    } finally {
      setDeletingId(null)
    }
  }

  const query: LogisticsQuery = useMemo(() => ({
    page,
    pageSize: PAGE_SIZE,
    status: cols.status,
    orderType: cols.orderType,
    customer: cols.customer,
    jobNumber: cols.jobNo,
    componentDetail: cols.component,
    moNo: cols.moNo,
    shipmentMode: cols.mode,
    batchNo: cols.batch,
    works: cols.works,
    incoterm: cols.incoterm,
    submitted: cols.submitted,
    closed: cols.closed,
    sentToTrucking: cols.sent,
    netWeightMin: cols.net.from || undefined,
    netWeightMax: cols.net.to || undefined,
    grossWeightMin: cols.gross.from || undefined,
    grossWeightMax: cols.gross.to || undefined,
    delayMin: cols.delay.from || undefined,
    delayMax: cols.delay.to || undefined,
    rfdFrom: cols.rfd.from || undefined,
    rfdTo: cols.rfd.to || undefined,
    gateOutFrom: cols.gateOut.from || undefined,
    gateOutTo: cols.gateOut.to || undefined,
    search: debouncedSearch,
    jobKind: 'standard',
    includeDeleted: !!user?.isAdmin,
  }), [page, cols, debouncedSearch, user?.isAdmin])

  const firstRender = useRef(true)
  useEffect(() => {
    if (firstRender.current) { firstRender.current = false; return }
    setPage(1)
  }, [cols, debouncedSearch])

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const { rows: apiRows, pagination } = await listLogisticsOrders(query)
      setRowsRaw(apiRows.map(apiToRow))
      setTotal(pagination?.total ?? apiRows.length)
      setPageCount(pagination?.total_pages ?? 1)
    } catch (err) {
      setError(err instanceof ApiError && err.status === 403
        ? "Signed in, but this account doesn't have permission to view logistics."
        : err instanceof Error ? err.message : 'Could not load logistics orders')
      setRowsRaw([])
      setTotal(0)
      setPageCount(0)
    } finally {
      setLoading(false)
    }
  }, [query])

  useEffect(() => { void load() }, [load])

  const { sorted: rows, sort, toggle } = useSort(rowsRaw, {
    systemId: (o) => o.systemId,
    orderType: (o) => orderTypeLabel(o.department, o.orderType),
    mode: (o) => o.shipmentMode ?? '',
    customer: (o) => o.customerName,
    batch: (o) => o.batchNo,
    net: (o) => totalListPackageNetWeight(o.packages),
    gross: (o) => totalListPackageGrossWeight(o.packages),
    incoterm: (o) => o.incoterm ?? '',
    status: (o) => o.status,
    submitted: (o) => (o.recordState === 'submitted' ? 1 : 0),
    closed: (o) => (o.isLocked ? 1 : 0),
    delay: (o) => arrivalDelayDays(o) ?? -99999,
    actualRfd: (o) => o.actualRfdDate ?? '',
  })

  const canEdit = can(user, 'editAny')


  async function handleCreateBatch(order: LogisticsListRow) {
    setCreatingBatchId(order.id)
    setError(null)
    try {
      const created = await createLogisticsBatch(order.id)
      navigate(`/logistics-status/${created.id}/edit/2`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create a new batch')
    } finally {
      setCreatingBatchId(null)
    }
  }


  async function handleReopen(order: LogisticsListRow) {
    setReopeningId(order.id)
    setError(null)
    try {
      await reopenLogisticsOrder(order.id)
      setConfirmReopen(null)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not reopen this order')
    } finally {
      setReopeningId(null)
    }
  }


  async function downloadBatch(order: LogisticsListRow) {
    setDownloadingId(order.id)
    setError(null)
    try {
      const blob = await exportLogisticsBatchExcel(order.id)
      const name = (order.systemId && order.systemId !== '—' ? order.systemId : `order-${order.id}`)
        .replace(/[^A-Za-z0-9._-]+/g, '_')
      downloadBlob(blob, `logistics_${name}.xlsx`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not download this batch')
    } finally {
      setDownloadingId(null)
    }
  }

  async function doExcel() {
    setExporting(true)
    try {
      const blob = await exportLogisticsExcel(query)
      downloadBlob(blob, `logistics_orders_${new Date().toISOString().slice(0, 10)}.xlsx`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not export')
    } finally {
      setExporting(false)
    }
  }

  const shown = loading ? 'Loading…' : `${total} total${pageCount > 1 ? ` · page ${page} of ${pageCount}` : ''}`

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <PageHeader title="Logistics Status" subtitle={shown} module="logisticsStatus" />
        {/* The search sits in the header row (Orders tab only) instead of a
            card of its own, so the table starts higher up the page. Column
            filters live in the table headers; "Clear all" stays beside the
            search while any is applied. */}
        {tab === 'orders' && (
          <div className="flex min-w-[260px] max-w-xl flex-1 items-center gap-2">
            <div className="relative flex-1">
              <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="ID, MO no., customer, item, job no., booking no…"
                className="h-9 w-full rounded-lg border border-line bg-surface pl-9 pr-3 text-sm text-ink placeholder:text-muted"
              />
            </div>
            {activeFilters > 0 && (
              <button type="button" onClick={() => setCols(EMPTY_COLUMN_FILTERS)}
                title={`${activeFilters} column filter${activeFilters > 1 ? 's' : ''} applied`}
                className="whitespace-nowrap rounded border border-line px-2.5 py-1.5 text-xs text-ink hover:border-muted">
                Clear {activeFilters} filter{activeFilters > 1 ? 's' : ''}
              </button>
            )}
          </div>
        )}
        <div className="flex gap-2">
          {/* This button exports the ORDERS list only — hidden on Packing
              List, which has its own "Export Excel" (and a per-MO download)
              scoped to packing-only columns. Two same-labelled buttons doing
              different things was exactly the confusion that shipped a
              Packing List download full of order/department/customer
              columns nobody asked for. */}
          {tab !== 'packing-list' && (
            <Button variant="outline" onClick={() => void doExcel()} disabled={exporting || total === 0}>
              {exporting ? 'Exporting…' : 'Export Excel'}
            </Button>
          )}
          {can(user, 'enter') && (
            <Button asChild>
              <Link to="/logistics-status/new">New Logistics Order</Link>
            </Button>
          )}
        </div>
      </div>

      <SegmentedControl
        options={[
          { value: 'orders' as const, label: 'Orders' },
          { value: 'services' as const, label: 'Service Jobs' },
          { value: 'packing-list' as const, label: 'Packing List' },
        ]}
        value={tab}
        onChange={setTab}
      />

      {tab === 'services' ? (
        <ServiceJobsTab initialTypeFilter={initialServiceType === 'customer-rework' || initialServiceType === 'import-fob' ? initialServiceType : undefined} />
      ) : tab === 'packing-list' ? (
        <PackingListTab />
      ) : (
      <>
      {optionsError && (
        <div className="flex items-center gap-3 rounded-lg bg-risk-bg px-3 py-2 text-sm text-risk">
          <span>Filter options couldn’t be loaded — {optionsError}</span>
          <button type="button" onClick={loadOptions} className="underline">Retry</button>
        </div>
      )}

      {error && (
        <div className="flex items-center gap-3 rounded-lg bg-risk-bg px-3 py-2 text-sm text-risk">
          <span>{error}</span>
          <button type="button" onClick={() => void load()} className="underline">Retry</button>
        </div>
      )}

      {/* Rows are SERVER-paged, so this drives the fetch rather than slicing
          an already-loaded array. Above the table, beside the top scrollbar,
          so neither needs a scroll to the bottom of a long page. */}
      {/* Pulled in against the page's gap-6 on both sides, so the bar hugs the table. */}
      <div className="-mb-5 -mt-3">
        <Pagination page={page} pageCount={pageCount} total={total} pageSize={PAGE_SIZE} onPage={setPage}
          spacingClassName="px-1 py-0" />
      </div>

      {rows.length === 0 ? (
        <Card>
          <CardContent className="flex h-48 flex-col items-center justify-center gap-2 text-center text-muted">
            <Truck size={28} />
            <p>{loading ? 'Loading logistics orders…' : 'No logistics orders match this search.'}</p>
          </CardContent>
        </Card>
      ) : (
        <TopScrolled className="max-h-[65vh] overflow-y-auto overflow-x-hidden rounded-xl border border-line bg-surface [scrollbar-width:auto]">
          {/* ONE LINE PER ROW: every header and cell is nowrap, and a value
              longer than its column is cut with an ellipsis (Clip) and shown
              whole on hover — the table scrolls sideways instead of growing
              tall. The expanded details row below is left to wrap normally. */}
          <table className="w-full min-w-[2600px] text-sm [&>thead_th]:whitespace-nowrap">
            <thead className="sticky top-0 z-10 bg-canvas-alt text-xs text-muted shadow-[0_1px_0_var(--color-line)]">
              <tr>
                {/* Serial number — pinned left, so it stays put while the
                    table scrolls sideways (z-20: above the cells and the
                    sticky header row). */}
                <th className="sticky left-0 z-20 whitespace-nowrap bg-canvas-alt px-3 py-2 text-right shadow-[1px_0_0_var(--color-line)]">#</th>
                <HeaderCell label="MO #" sortKey="systemId" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="MO #" options={plain(moOptions)} value={cols.moNo} onChange={setCol('moNo')} />} />
                <HeaderCell label="Order Type" sortKey="orderType" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Order Type" options={withBlanks(orderTypeOptions)} value={cols.orderType} onChange={setCol('orderType')} />} />
                <HeaderCell label="Mode" sortKey="mode" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Mode" options={withBlanks(modeOptions)} value={cols.mode} onChange={setCol('mode')} />} />
                <HeaderCell label="Customer" sortKey="customer" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Customer" options={plain(customerOptions)} value={cols.customer} onChange={setCol('customer')} />} />
                <HeaderCell label="Batch #" sortKey="batch" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Batch #" options={batchOptions.map((b) => ({ value: String(b), label: `Batch ${b}` }))} value={cols.batch} onChange={setCol('batch')} />} />
                <HeaderCell label="Job No."
                  filter={<ListColumnFilter label="Job No." options={plain(jobNumberOptions)} value={cols.jobNo} onChange={setCol('jobNo')} />} />
                <HeaderCell label="Component Detail"
                  filter={<ListColumnFilter label="Component Detail" options={plain(componentOptions)} value={cols.component} onChange={setCol('component')} />} />
                <HeaderCell label="Net Wt (kg)" sortKey="net" sort={sort} onToggle={toggle} align="right"
                  filter={<RangeColumnFilter label="Net Wt" kind="number" unit="kg" value={cols.net} onChange={setCol('net')} />} />
                <HeaderCell label="Gross Wt (kg)" sortKey="gross" sort={sort} onToggle={toggle} align="right"
                  filter={<RangeColumnFilter label="Gross Wt" kind="number" unit="kg" value={cols.gross} onChange={setCol('gross')} />} />
                <HeaderCell label="Works"
                  filter={<ListColumnFilter label="Works" options={withBlanks(worksOptions)} value={cols.works} onChange={setCol('works')} />} />
                <HeaderCell label="Incoterm" sortKey="incoterm" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Incoterm" options={withBlanks(incotermOptions)} value={cols.incoterm} onChange={setCol('incoterm')} />} />
                <th className="px-3 py-2 text-left">Booking No.</th>
                <HeaderCell label="Status" sortKey="status" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Status" options={plain(statusOptions)} value={cols.status} onChange={setCol('status')} />} />
                <HeaderCell label="Submitted" sortKey="submitted" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Submitted" options={plain(['Draft', 'Submitted'])} value={cols.submitted} onChange={setCol('submitted')} />} />
                <HeaderCell label="Closed" sortKey="closed" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Closed" options={plain(['Closed', 'Open'])} value={cols.closed} onChange={setCol('closed')} />} />
                <HeaderCell label="Arrival delay" sortKey="delay" sort={sort} onToggle={toggle} align="right"
                  filter={<RangeColumnFilter label="Arrival delay" kind="number" unit="days" value={cols.delay} onChange={setCol('delay')} />} />
                <HeaderCell label="Actual RFD" sortKey="actualRfd" sort={sort} onToggle={toggle}
                  filter={<RangeColumnFilter label="Actual RFD" kind="date" value={cols.rfd} onChange={setCol('rfd')} />} />
                <HeaderCell label="Gate Out"
                  filter={<RangeColumnFilter label="Gate Out" kind="date" value={cols.gateOut} onChange={setCol('gateOut')} />} />
                <HeaderCell label="Sent to Trucking"
                  filter={<ListColumnFilter label="Sent to Trucking" options={plain(['Sent', 'Not sent'])} value={cols.sent} onChange={setCol('sent')} />} />
                <th className="px-3 py-2 text-left">Customer Note</th>
                <th className="px-3 py-2 text-left"></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((o, index) => {
                const isSplitOrder = (o.batchInfo.batchesEver ?? 1) > 1
                const works = o.packingWorks.join(", ")
                const batchJobs = jobsOfBatch(o)
                const isOpen = expandedId === o.id
                const rowBg = isOpen ? 'bg-canvas-alt' : o.unallocatedItems > 0 ? 'bg-[var(--color-watch-bg)]' : ''
                const serial = (page - 1) * PAGE_SIZE + index + 1
                return (
                  <Fragment key={o.id}>
                  <tr
                    className={`group cursor-pointer whitespace-nowrap border-t border-line hover:bg-canvas-alt ${isSplitOrder ? 'border-l-2 border-l-brand' : ''} ${rowBg} ${o.isDeleted ? DELETED_ROW_CLASS : ''}`}
                    onClick={() => setExpandedId(isOpen ? null : o.id)}
                    aria-expanded={isOpen}
                  >
                    {/* The pinned cell needs its OWN opaque background (the
                        row's, or the page's), or the columns scrolling under
                        it show through. The missing-fields marker moved here
                        from the row, which this cell would otherwise cover. */}
                    <td
                      className={`sticky left-0 z-[5] px-3 py-1.5 text-right text-[13px] tabular-nums text-muted group-hover:bg-canvas-alt ${rowBg || 'bg-surface'}`}
                      style={{ boxShadow: `${o.missingFields.length > 0 ? 'inset 3px 0 0 var(--color-watch), ' : ''}1px 0 0 var(--color-line)` }}
                    >
                      {serial}
                    </td>
                    <td className="px-3 py-1.5">
                      <div className="flex items-center gap-2">
                      <span className="tabular-nums font-semibold">
                        <span className={`mr-1.5 inline-block text-[10px] text-muted transition-transform ${isOpen ? 'rotate-90' : ''}`}>▶</span>
                        {o.systemId}
                      </span>
                      {o.missingFields.length > 0 && (
                        <span
                          className="inline-block rounded bg-[var(--color-watch-bg)] px-1.5 py-0.5 text-[10.5px] text-[var(--color-watch)]"
                          title={`Missing: ${o.missingFields.join(', ')}`}
                        >
                          {o.missingFields.length} field{o.missingFields.length > 1 ? 's' : ''} missing
                        </span>
                      )}
                      </div>
                    </td>
                    <td className="px-3 py-1.5"><Clip width="w-40" text={o.orderTypeStated ? orderTypeLabel(o.department, o.orderType) : `${o.department} —`} /></td>
                    <td className="px-3 py-1.5 text-[13px]">{o.shipmentMode ?? '—'}</td>
                    <td className="px-3 py-1.5"><Clip width="w-60" text={o.customerName} /></td>
                    <td className="px-3 py-1.5">
                      <div className="flex items-center">
                      <Clip width="w-36" className="text-[13px]" text={batchDisplayLabel(o.batchInfo.batchSequence, o.batchLabel)} />
                      {isSplitOrder && (
                        <span
                          className="ml-1.5 rounded-full bg-brand/10 px-1.5 py-0.5 text-[10px] text-brand"
                          title={`This order has held ${o.batchInfo.batchesEver} batch(es)`}
                        >
                          Split order
                        </span>
                      )}
                      </div>
                    </td>
                    {/* The two job columns WRAP rather than clip — they are the
                        reason to scan the list for batching. */}
                    <td className="w-48 min-w-48 whitespace-normal break-words px-3 py-1.5 text-[13px] tabular-nums"
                      title={batchJobs.fallback ? 'Nothing packed into this batch yet — the order\'s jobs' : undefined}>
                      <span className={batchJobs.fallback ? 'text-muted' : ''}>{batchJobs.jobNos || '—'}</span>
                    </td>
                    <td className="w-72 min-w-72 whitespace-normal break-words px-3 py-1.5 text-[13px]"
                      title={batchJobs.fallback ? 'Nothing packed into this batch yet — the order\'s jobs' : undefined}>
                      <span className={batchJobs.fallback ? 'text-muted' : ''}>{batchJobs.components || '—'}</span>
                    </td>
                    <td className="px-3 py-1.5 text-right tabular-nums">{num(totalListPackageNetWeight(o.packages))}</td>
                    <td className="px-3 py-1.5 text-right tabular-nums">{num(totalListPackageGrossWeight(o.packages))}</td>
                    <td className="px-3 py-1.5 text-[13px] text-muted"><Clip width="w-48" text={works} /></td>
                    <td className="px-3 py-1.5 text-[13px]">{o.incoterm || '—'}</td>
                    <td className="px-3 py-1.5 text-[13px] tabular-nums">{o.bookingNo || '—'}</td>
                    <td className="px-3 py-1.5">
                      <StatusBadge label={o.status} />
                    </td>
                    <td className="px-3 py-1.5">
                      {o.recordState === 'submitted'
                        ? <span className="rounded border border-line px-1.5 py-0.5 text-[11px] text-muted">Submitted</span>
                        : <span className="rounded border border-[var(--color-watch)]/30 bg-[var(--color-watch-bg)] px-1.5 py-0.5 text-[11px] text-[var(--color-watch)]">Draft</span>}
                    </td>
                    <td className="px-3 py-1.5">
                      {o.isLocked
                        ? <span className="rounded border border-line px-1.5 py-0.5 text-[11px] text-muted" title="Delivered — an admin must reopen it before editing">Closed</span>
                        : <span className="text-muted">—</span>}
                    </td>
                    <td className="px-3 py-1.5 text-right">
                      <DelayCell days={arrivalDelayDays(o)} settled={!!o.actualArrivalDate} />
                    </td>
                    <td className="px-3 py-1.5 text-[13px] tabular-nums">
                      {(() => {
                        const actual = o.actualRfdDate
                        return actual ? <span>{actual}</span> : <span className="text-muted">—</span>
                      })()}
                    </td>
                    <td className="px-3 py-1.5 text-[13px] tabular-nums">
                      {o.gateOutDate ? <span>{o.gateOutDate}</span> : <span className="text-muted">—</span>}
                    </td>
                    <td className="px-3 py-1.5">
                      {o.sentToTrucking
                        ? <span className="rounded border border-[var(--color-healthy)]/30 bg-[var(--color-healthy-bg)] px-1.5 py-0.5 text-[11px] text-[var(--color-healthy)]">Sent</span>
                        : <span className="text-xs text-muted">Not sent</span>}
                    </td>
                    <td className="px-3 py-1.5 text-[13px] text-muted"><Clip width="w-64" text={o.customerNote} /></td>
                    <td className="px-3 py-1.5">
                      <div className="flex gap-1.5" onClick={(e) => e.stopPropagation()}>
                        <button
                          onClick={() => navigate(`/logistics-status/${o.id}`)}
                          className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-muted"
                        >
                          Open
                        </button>
                        {canEdit && (
                          <button
                            onClick={() => navigate(`/logistics-status/${o.id}/edit/order`)}
                            disabled={o.isLocked}
                            title={o.isLocked ? 'Closed — an admin must reopen it before editing' : undefined}
                            className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-muted disabled:opacity-40"
                          >
                            Edit
                          </button>
                        )}
                        {user?.isAdmin && o.isLocked && (
                          <button
                            onClick={() => setConfirmReopen(o)}
                            disabled={reopeningId === o.id}
                            className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-muted disabled:opacity-40"
                          >
                            {reopeningId === o.id ? 'Reopening…' : 'Reopen'}
                          </button>
                        )}
                        <button
                          onClick={() => navigate(`/logistics-status/${o.id}/history`)}
                          title="View change history"
                          className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-muted"
                        >
                          History
                        </button>
                        <button
                          onClick={() => void downloadBatch(o)}
                          disabled={downloadingId === o.id}
                          title="Download this batch as Excel — every field, including empty ones"
                          className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-muted disabled:opacity-40"
                        >
                          {downloadingId === o.id ? 'Downloading…' : 'Download'}
                        </button>
                        {/* Admin only — and only the admin ever sees a deleted
                            order to restore, since the list fetches them for
                            nobody else. */}
                        {user?.isAdmin && (
                          <RowDeleteActions
                            isDeleted={o.isDeleted}
                            busy={deletingId === o.id}
                            label={`order ${o.moNo || o.id}`}
                            onDelete={() => void handleDelete(o.id, false)}
                            onUndo={() => void handleDelete(o.id, true)}
                          />
                        )}
                      </div>
                    </td>
                  </tr>
                  {isOpen && (
                    <tr className="border-t border-line bg-canvas-alt/60">
                      <td colSpan={24} className="px-3 py-3">
                        <LogisticsRowDetails
                          order={o}
                          canCreateBatch={canEdit && o.batchInfo.isFounding}
                          creatingBatch={creatingBatchId === o.id}
                          onCreateBatch={() => void handleCreateBatch(o)}
                        />
                      </td>
                    </tr>
                  )}
                  </Fragment>
                )
              })}
            </tbody>
          </table>
        </TopScrolled>
      )}

      </>
      )}

      <ConfirmDialog
        open={!!confirmReopen}
        title="Reopen this order?"
        description={
          <>
            <span className="font-medium text-ink">{confirmReopen?.moNo || `Order #${confirmReopen?.id}`}</span> is
            closed. Reopening makes it editable again until it is submitted at "Delivered" once more.
          </>
        }
        confirmLabel="Yes, reopen it"
        confirmingLabel="Reopening…"
        confirming={!!confirmReopen && reopeningId === confirmReopen.id}
        danger={false}
        onConfirm={() => confirmReopen && void handleReopen(confirmReopen)}
        onCancel={() => setConfirmReopen(null)}
      />
    </div>
  )
}

function allocatedInBatch(itemId: string, packages: LogisticsListRow['packages']): number {
  return packages.reduce(
    (sum, pkg) => sum + pkg.allocations
      .filter((a) => a.itemId === itemId)
      .reduce((s, a) => s + (a.quantity ?? 0), 0),
    0,
  )
}


function LogisticsRowDetails({
  order, canCreateBatch, creatingBatch, onCreateBatch,
}: {
  order: LogisticsListRow
  canCreateBatch: boolean
  creatingBatch: boolean
  onCreateBatch: () => void
}) {
  const jobNos = jobNumbers(order.jobs)

  const jobRows = order.jobs
    .map((job) => ({
      job,
      items: job.items
        .map((it) => ({ ...it, batchQuantity: allocatedInBatch(it.id, order.packages) }))
        .filter((it) => it.batchQuantity > 0),
    }))
    .filter((row) => row.items.length > 0)

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-1.5 text-xs">
        <span className="font-semibold text-muted">Job numbers:</span>
        {jobNos.length === 0
          ? <span className="text-muted">none entered</span>
          : jobNos.map((j, i) => (
              <span key={i} className="rounded bg-surface px-1.5 py-0.5 tabular-nums">{j}</span>
            ))}
      </div>
      {jobRows.length === 0 ? (
        <div className="text-xs text-muted">Nothing from this order is packed into this batch yet.</div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-xs">
            <thead className="text-muted">
              <tr>
                <th className="py-1 pr-3 text-left">#</th>
                <th className="py-1 pr-3 text-left">Job no.</th>
                <th className="py-1 pr-3 text-left">Component detail / Item</th>
                <th className="py-1 pr-3 text-right">Qty (this batch)</th>
                <th className="py-1 pr-3 text-right">Net wt. (this batch)</th>
              </tr>
            </thead>
            <tbody className="text-ink">
              {jobRows.map(({ job, items }, i) => {
                const jobQuantity = items.length
                const jobNetWeight = items.reduce(
                  (s, it) => s + (it.unitWeight !== undefined ? it.batchQuantity * it.unitWeight : 0), 0,
                )
                const jobHasWeight = items.some((it) => it.unitWeight !== undefined)
                return (
                  <Fragment key={i}>
                    <tr className="border-t border-line/60 font-medium">
                      <td className="py-1 pr-3 tabular-nums">{i + 1}</td>
                      <td className="py-1 pr-3 tabular-nums">{job.jobNo || '—'}</td>
                      <td className="py-1 pr-3">{job.componentDetail || <span className="italic font-normal text-muted">Not named</span>}</td>
                      <td className="py-1 pr-3 text-right tabular-nums">{jobQuantity}</td>
                      <td className="py-1 pr-3 text-right tabular-nums">{jobHasWeight ? num(jobNetWeight) : '—'}</td>
                    </tr>
                    {items.map((it, j) => (
                      <tr key={j} className="border-t border-line/30 text-muted">
                        <td className="py-1 pr-3" />
                        <td className="py-1 pr-3" />
                        <td className="py-1 pr-3 pl-4">↳ {it.itemName || <span className="italic">Not named</span>}</td>
                        <td className="py-1 pr-3 text-right tabular-nums">{it.batchQuantity}</td>
                        <td className="py-1 pr-3 text-right tabular-nums">
                          {it.unitWeight !== undefined ? num(it.batchQuantity * it.unitWeight) : '—'}
                        </td>
                      </tr>
                    ))}
                  </Fragment>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {canCreateBatch && (
        <div className="flex justify-start">
          <Button
            size="sm"
            onClick={onCreateBatch}
            disabled={creatingBatch}
            title="Start a new batch of this order — packing, shipping and status start fresh"
          >
            {creatingBatch ? 'Creating…' : 'Create New Batch'}
          </Button>
        </div>
      )}
    </div>
  )
}
