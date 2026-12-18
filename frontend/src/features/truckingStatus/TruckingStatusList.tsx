import { useCallback, useEffect, useMemo, useRef, useState, Fragment } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ChevronDown, ChevronRight, Download, Search } from 'lucide-react'
import { PageHeader } from '@/components/PageHeader'
import {
  ListColumnFilter, RangeColumnFilter, EMPTY_RANGE, rangeActive, type Range,
} from '@/components/ColumnFilter'
import { TopScrolled, HeaderCell, Clip, plain, withBlanks } from '@/components/ListTable'
import { InLineVehicles } from './InLineVehicles'
import { Button } from '@/components/ui/button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { StatusBadge } from '@/components/StatusBadge'
import { useAuth } from '@/features/auth/AuthContext'
import { RowDeleteActions, DELETED_ROW_CLASS } from '@/components/RowDeleteActions'
import { can } from '@/lib/roleAccess'
import { importItems, isWeightUnit, trackingRollup, vehicleJobLoad } from './schema'
import { Pagination, useSort } from '@/components/Pagination'
import { SegmentedControl } from '@/components/SegmentedControl'
import { ApiError } from '@/lib/api/client'
import {
  listTruckingJobs, getOpenRequests, fetchTruckingFilterOptions,
  exportTruckingExcel, exportTruckingJobExcel, downloadBlob, reopenTruckingJob,
  deleteTruckingJob, undoDeleteTruckingJob,
  AGED_REQUEST_WARNING_DAYS, AGED_REQUEST_CRITICAL_DAYS,
  type TruckingQuery, type ApiOpenRequest,
} from '@/lib/api/trucking'
import { apiToRow, sourceLabel, type TruckingListRow } from '@/lib/api/truckingMap'

const PAGE_SIZE = 50

function AllocationNote({ request }: { request: ApiOpenRequest }) {
  const a = request.allocation
  if (!a || a.packages === 0) return null

  if (a.blocked > 0) {
    return (
      <div className="mt-0.5 text-[10.5px] text-[var(--color-watch)]">
        {a.blocked} of {a.packages} package{a.packages === 1 ? '' : 's'} cannot be loaded —
        no gross weight recorded in logistics
      </div>
    )
  }

  if (a.loaded > 0) {
    return (
      <div className="mt-0.5 text-[10.5px] text-muted">
        {a.loaded} of {a.packages} already on {a.taken_by.join(', ') || 'another trip'} ·{' '}
        {a.outstanding} still to load
      </div>
    )
  }

  return null
}


export function TruckingStatusList() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const canEdit = can(user, 'editAny')

  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [cols, setCols] = useState<JobFilterState>(EMPTY_JOB_FILTERS)
  const setCol = <K extends keyof JobFilterState>(key: K) => (value: JobFilterState[K]) =>
    setCols((c) => ({ ...c, [key]: value }))
  const activeFilters = countActive(cols)
  const [page, setPage] = useState(1)
  const [expandedId, setExpandedId] = useState<number | null>(null)
  const [requestTab, setRequestTab] = useState<'all' | 'from-logistics' | 'from-import-fob'>('all')

  const [jobsRaw, setJobsRaw] = useState<TruckingListRow[]>([])
  const [requests, setRequests] = useState<ApiOpenRequest[]>([])
  const [total, setTotal] = useState(0)
  const [pageCount, setPageCount] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [exporting, setExporting] = useState(false)
  const [reopeningId, setReopeningId] = useState<number | null>(null)
  const [deletingId, setDeletingId] = useState<number | null>(null)
  const [confirmReopen, setConfirmReopen] = useState<TruckingListRow | null>(null)

  const [downloadingId, setDownloadingId] = useState<number | null>(null)

  const [movementOptions, setMovementOptions] = useState<string[]>([])
  const [sourceOptions, setSourceOptions] = useState<string[]>([])
  const [referenceOptions, setReferenceOptions] = useState<string[]>([])
  const [transporterOptions, setTransporterOptions] = useState<string[]>([])
  const [paymentOptions, setPaymentOptions] = useState<string[]>([])
  const [routeOptions, setRouteOptions] = useState<string[]>([])
  const [optionsError, setOptionsError] = useState<string | null>(null)

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search), 300)
    return () => clearTimeout(timer)
  }, [search])

  const loadOptions = useCallback(() => {
    setOptionsError(null)
    fetchTruckingFilterOptions()
      .then((options) => {
        setMovementOptions((options.movement_types ?? []).map((m) => m.value))
        setSourceOptions(options.sources ?? [])
        setReferenceOptions(options.references ?? [])
        setTransporterOptions(options.transporters ?? [])
        setPaymentOptions(options.payment_statuses ?? [])
        setRouteOptions(options.route_places ?? [])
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
      if (restore) await undoDeleteTruckingJob(id)
      else await deleteTruckingJob(id)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message
        : `Could not ${restore ? 'restore' : 'delete'} this trip`)
    } finally {
      setDeletingId(null)
    }
  }

  const query: TruckingQuery = useMemo(() => ({
    page,
    pageSize: PAGE_SIZE,
    movementType: cols.movement,
    source: cols.source,
    reference: cols.reference,
    transporter: cols.transporter,
    route: cols.route,
    payment: cols.payment,
    tracking: cols.tracking,
    submitted: cols.submitted,
    closed: cols.closed,
    vehiclesMin: cols.vehicles.from || undefined,
    vehiclesMax: cols.vehicles.to || undefined,
    executionFrom: cols.execution.from || undefined,
    executionTo: cols.execution.to || undefined,
    delayMin: cols.delay.from || undefined,
    delayMax: cols.delay.to || undefined,
    search: debouncedSearch,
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
      const [listed, open] = await Promise.all([
        listTruckingJobs(query),
        getOpenRequests(),
      ])
      setJobsRaw(listed.rows.map(apiToRow))
      setTotal(listed.pagination?.total ?? listed.rows.length)
      setPageCount(listed.pagination?.total_pages ?? 1)
      setRequests(open)
    } catch (err) {
      setError(err instanceof ApiError && err.status === 403
        ? "Signed in, but this account doesn't have permission to view trucking."
        : err instanceof Error ? err.message : 'Could not load trucking trips')
      setJobsRaw([])
      setRequests([])
      setTotal(0)
      setPageCount(0)
    } finally {
      setLoading(false)
    }
  }, [query])

  useEffect(() => { void load() }, [load])

  const { sorted: jobsSorted, sort, toggle } = useSort(jobsRaw, {
    systemId: (r) => r.systemId,
    source: (r) => sourceLabel(r.source),
    movement: (r) => r.movementType,
    transporter: (r) => r.transporterName ?? '',
    vehicles: (r) => r.vehicles.length,
    payment: (r) => r.paymentTerm ?? '',
    execution: (r) => r.executionDate ?? '',
    submitted: (r) => (r.recordState === 'submitted' ? 1 : 0),
    closed: (r) => (r.isLocked ? 1 : 0),
  })

  const jobs = jobsSorted

  const visibleRequests = requestTab === 'all'
    ? requests
    : requests.filter((r) => r.source === requestTab)

  async function handleReopen(job: TruckingListRow) {
    setReopeningId(job.id)
    setError(null)
    try {
      await reopenTruckingJob(job.id)
      setConfirmReopen(null)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not reopen this trip')
    } finally {
      setReopeningId(null)
    }
  }


  function handleTakeAction(r: ApiOpenRequest) {
    const params = new URLSearchParams({ source: r.source, source_ref: r.source_ref })
    navigate(`/trucking-status/new?${params}`)
  }


  async function downloadJob(job: TruckingListRow) {
    setDownloadingId(job.id)
    setError(null)
    try {
      const blob = await exportTruckingJobExcel(job.id)
      const name = (job.systemId && job.systemId !== '—' ? job.systemId : `job-${job.id}`)
        .replace(/[^A-Za-z0-9._-]+/g, '_')
      downloadBlob(blob, `trucking_${name}.xlsx`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not download this trip')
    } finally {
      setDownloadingId(null)
    }
  }

  async function doExcel() {
    setExporting(true)
    try {
      const blob = await exportTruckingExcel(query)
      downloadBlob(blob, `trucking-status-${new Date().toISOString().slice(0, 10)}.xlsx`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not export')
    } finally {
      setExporting(false)
    }
  }

  const shown = loading ? 'Loading…' : `${total} trip${total === 1 ? '' : 's'}${pageCount > 1 ? ` · page ${page} of ${pageCount}` : ''}`

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <PageHeader title="Trucking Status" subtitle={shown} module="truckingStatus" />
        {/* The search sits in the header row instead of a card of its own;
            column filters live in the jobs table's headers. */}
        <div className="flex min-w-[260px] max-w-xl flex-1 items-center gap-2">
          <div className="relative flex-1">
            <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Reference, transporter, item…"
              className="h-9 w-full rounded-lg border border-line bg-surface pl-9 pr-3 text-sm text-ink placeholder:text-muted"
            />
          </div>
          {activeFilters > 0 && (
            <button type="button" onClick={() => setCols(EMPTY_JOB_FILTERS)}
              title={`${activeFilters} column filter${activeFilters > 1 ? 's' : ''} applied`}
              className="whitespace-nowrap rounded border border-line px-2.5 py-1.5 text-xs text-ink hover:border-muted">
              Clear {activeFilters} filter{activeFilters > 1 ? 's' : ''}
            </button>
          )}
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => void doExcel()} disabled={exporting || total === 0}>
            <Download size={16} /> {exporting ? 'Exporting…' : 'Excel'}
          </Button>
          {can(user, 'enter') && (
            <Button asChild>
              <Link to="/trucking-status/new">New Trucking Trip</Link>
            </Button>
          )}
        </div>
      </div>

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

      {/* ---- Trucks still out ---- */}
      {/* A THIRD VIEW, and a different question from the two below: not work
          waiting to be taken, nor jobs we own, but which TRUCKS are in flight
          right now. One leaves it the moment it is delivered, because the
          hire ends there and the next use is a new record. */}
      <InLineVehicles />

      {/* ---- Open Requests (handed over from the other two modules) ---- */}
      <section className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-sm font-semibold">Open Requests</h3>
          <span className="rounded-full bg-[var(--color-watch-bg)] px-2 py-0.5 text-[11px] text-[var(--color-watch)]">{requests.length}</span>
          <span className="text-xs text-muted">
            Explicitly handed over from Logistics and Imports — take one to start an owned job
          </span>
        </div>
        <SegmentedControl
          options={[
            { value: 'all' as const, label: `All (${requests.length})` },
            { value: 'from-logistics' as const, label: `Logistics (${requests.filter((r) => r.source === 'from-logistics').length})` },
            { value: 'from-import-fob' as const, label: `Import FOB (${requests.filter((r) => r.source === 'from-import-fob').length})` },
          ]}
          value={requestTab}
          onChange={setRequestTab}
        />
        {visibleRequests.length === 0 ? (
          <div className="rounded-xl border border-dashed border-line px-3 py-6 text-center text-sm text-muted">
            {loading
              ? 'Loading open requests…'
              : 'No open requests right now. One appears here when Logistics sends an order to trucking, or Imports sends a FOB consignment.'}
          </div>
        ) : (
          <div className="max-h-[55vh] overflow-auto rounded-xl border border-line [scrollbar-width:auto]">
            <table className="w-full min-w-[900px] text-left text-sm">
              <thead className="sticky top-0 z-10 bg-canvas-alt text-xs uppercase text-muted shadow-[0_1px_0_var(--color-line)]">
                <tr>
                  <th className="px-3 py-2">Request</th>
                  <th className="px-3 py-2">Source</th>
                  <th className="px-3 py-2">Movement</th>
                  <th className="px-3 py-2">Counterparty</th>
                  <th className="px-3 py-2">Reference</th>
                  <th className="px-3 py-2">Age</th>
                  <th className="px-3 py-2"></th>
                </tr>
              </thead>
              <tbody>
                {visibleRequests.map((r) => (
                  <tr key={`${r.source}:${r.source_ref}`} className="border-t border-line hover:bg-canvas-alt">
                    <td className="px-3 py-2 font-medium text-ink">
                      {r.label}
                      <AllocationNote request={r} />
                    </td>
                    <td className="px-3 py-2"><SourceTag source={r.source} /></td>
                    <td className="px-3 py-2">{r.movement_type ?? '—'}</td>
                    <td className="px-3 py-2 text-muted">{r.customer ?? r.supplier ?? '—'}</td>
                    {/* WHAT THIS SOURCE IS CALLED, decided server-side: an
                        MO for a logistics order, the payment reference
                        (lc6222, never the bare instrument number) for an
                        import. This held its own copy of that chain, which
                        is the same thing that let `IMP-{id}` outlive the
                        server rule that retired it. */}
                    <td className="px-3 py-2 tabular-nums">{r.source_label ?? '—'}</td>
                    <td className="px-3 py-2"><AgeBadge daysOpen={r.days_open} /></td>
                    <td className="px-3 py-2">
                      {/* A request is derived from its source record — there is
                          nothing in trucking to open until it is taken. */}
                      {can(user, 'enter') && (
                        <button
                          onClick={() => handleTakeAction(r)}
                          className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-brand hover:text-brand"
                        >
                          Take Action
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* ---- Owned trucking trips ---- */}
      <section className="flex flex-col gap-1">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-semibold">Trucking Trips</h3>
          <span className="rounded-full bg-canvas-alt px-2 py-0.5 text-[11px] text-muted">{total}</span>
        </div>
        {/* Server-paged: this drives the fetch, it does not slice a loaded
            array. Above the table, beside the top scrollbar. */}
        <Pagination page={page} pageCount={pageCount} total={total} pageSize={PAGE_SIZE} onPage={setPage}
          spacingClassName="px-1 py-0" />
        {/* ONE LINE PER ROW: a value longer than its column is cut with an
            ellipsis (Clip) and shown whole on hover; the table scrolls
            sideways from the bar on top instead of growing tall. */}
        <TopScrolled className="max-h-[60vh] overflow-y-auto overflow-x-hidden rounded-xl border border-line [scrollbar-width:auto]">
          <table className="w-full min-w-[1900px] text-left text-sm [&>thead_th]:whitespace-nowrap">
            <thead className="sticky top-0 z-10 bg-canvas-alt text-xs uppercase text-muted shadow-[0_1px_0_var(--color-line)]">
              <tr>
                {/* Serial number — pinned left while the table scrolls sideways. */}
                <th className="sticky left-0 z-20 whitespace-nowrap bg-canvas-alt px-3 py-2 text-right shadow-[1px_0_0_var(--color-line)]">#</th>
                <HeaderCell label="Reference" sortKey="systemId" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Reference" options={withBlanks(referenceOptions)} value={cols.reference} onChange={setCol('reference')} />} />
                <HeaderCell label="Source" sortKey="source" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Source" options={sourceOptions.map((v) => ({ value: v, label: sourceOptionLabel(v) }))} value={cols.source} onChange={setCol('source')} />} />
                <HeaderCell label="Movement" sortKey="movement" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Movement" options={plain(movementOptions)} value={cols.movement} onChange={setCol('movement')} />} />
                <HeaderCell label="Transporter" sortKey="transporter" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Transporter" options={withBlanks(transporterOptions)} value={cols.transporter} onChange={setCol('transporter')} />} />
                <HeaderCell label="Route"
                  filter={<ListColumnFilter label="Route (pickup or destination)" options={withBlanks(routeOptions)} value={cols.route} onChange={setCol('route')} />} />
                <HeaderCell label="Items" />
                <HeaderCell label="Vehicles" sortKey="vehicles" sort={sort} onToggle={toggle}
                  filter={<RangeColumnFilter label="Vehicles" kind="number" value={cols.vehicles} onChange={setCol('vehicles')} />} />
                <HeaderCell label="Tracking"
                  filter={<ListColumnFilter label="Tracking" options={plain(['No vehicles', 'In progress', 'Delivered'])} value={cols.tracking} onChange={setCol('tracking')} />} />
                <HeaderCell label="Payment" sortKey="payment" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Payment" options={withBlanks(paymentOptions)} value={cols.payment} onChange={setCol('payment')} />} />
                <HeaderCell label="Execution" sortKey="execution" sort={sort} onToggle={toggle}
                  filter={<RangeColumnFilter label="Execution" kind="date" value={cols.execution} onChange={setCol('execution')} />} />
                {/* Typed per job, not derived — trucking has no delivery
                    date to subtract from. No column filter: it is a figure
                    to read beside the execution date, not one anyone has
                    asked to narrow the list by. */}
                <HeaderCell label="Transit days" align="right" />
                {/* ONE COLUMN FOR THREE FIELDS. The chain is sequential —
                    bilty, then ledger, then clearance — so how far it got is
                    the readable fact; three near-identical Yes/— columns
                    would crowd out what people actually scan for. The count
                    is the SERVER'S (`billing.done`), not counted here, so it
                    cannot disagree with the KPI that reports it. */}
                <HeaderCell label="Billing" align="right" />
                <HeaderCell label="Submitted" sortKey="submitted" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Submitted" options={plain(['Draft', 'Submitted'])} value={cols.submitted} onChange={setCol('submitted')} />} />
                <HeaderCell label="Closed" sortKey="closed" sort={sort} onToggle={toggle}
                  filter={<ListColumnFilter label="Closed" options={plain(['Closed', 'Open'])} value={cols.closed} onChange={setCol('closed')} />} />
                <HeaderCell label="Delay" align="right"
                  filter={<RangeColumnFilter label="Delay (days past ETA works)" kind="number" unit="days" value={cols.delay} onChange={setCol('delay')} />} />
                <th className="px-3 py-2"></th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((r, index) => {
                const rollup = trackingRollup(r.vehicles)
                const isOpen = expandedId === r.id
                const rowBg = isOpen ? 'bg-canvas-alt' : ''
                const serial = (page - 1) * PAGE_SIZE + index + 1
                const packages = r.takenSnapshot.filter((s) => s.sourcePackageId).length
                const parts = [
                  ...importItems(r.takenSnapshot).map((it) => it.itemDetails),
                  ...(r.items ?? []).map((it) => it.itemDetails),
                ].filter(Boolean)
                if (packages > 0) parts.push(`${packages} package${packages === 1 ? '' : 's'}`)
                const items = parts.length > 0 ? parts.join(' + ') : r.itemDetails
                return (
                  <Fragment key={r.id}>
                  <tr
                    className={`group cursor-pointer whitespace-nowrap border-t border-line hover:bg-canvas-alt ${rowBg} ${r.isDeleted ? DELETED_ROW_CLASS : ''}`}
                    onClick={() => setExpandedId(isOpen ? null : r.id)}
                    aria-expanded={isOpen}
                  >
                    {/* Pinned: needs its own opaque background, and carries the
                        missing-fields marker the row used to (it would cover it). */}
                    <td
                      className={`sticky left-0 z-[5] px-3 py-1.5 text-right text-[13px] tabular-nums text-muted group-hover:bg-canvas-alt ${rowBg || 'bg-surface'}`}
                      style={{ boxShadow: `${r.missingFields.length > 0 ? 'inset 3px 0 0 var(--color-watch), ' : ''}1px 0 0 var(--color-line)` }}
                    >
                      {serial}
                    </td>
                    <td className="px-3 py-1.5 font-medium text-ink">
                      <div className="flex items-center gap-1.5">
                        <span className={`inline-block text-[10px] text-muted transition-transform ${isOpen ? 'rotate-90' : ''}`}>▶</span>
                        <Clip width="w-40" text={r.systemId} />
                        {r.missingFields.length > 0 && (
                          <span
                            className="inline-block rounded bg-[var(--color-watch-bg)] px-1.5 py-0.5 text-[10.5px] text-[var(--color-watch)]"
                            title={`Missing: ${r.missingFields.join(', ')}`}
                          >
                            {r.missingFields.length} missing
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-3 py-1.5"><SourceTag source={r.source} /></td>
                    <td className="px-3 py-1.5"><Clip width="w-28" text={r.movementType} /></td>
                    <td className="px-3 py-1.5"><Clip width="w-48" text={r.transporterName} /></td>
                    {/* EVERY STOP, not the first of each. pickup/destination are mirrors
                        of pickups[0]/destinations[0], kept for the route filter and
                        the export — reading them here showed one leg of a run that
                        collects at two factories and drops at two sites. */}
                    <td className="px-3 py-1.5 text-muted">
                      <Clip width="w-64" text={`${(r.pickups?.length ? r.pickups : [r.pickup]).filter(Boolean).join(', ') || '—'} → ${(r.destinations?.length ? r.destinations : [r.destination]).filter(Boolean).join(', ') || '—'}`} />
                    </td>
                    <td className="px-3 py-1.5"><Clip width="w-64" text={items} /></td>
                    <td className="px-3 py-1.5 tabular-nums">{r.vehicles.length || '—'}</td>
                    <td className="px-3 py-1.5">
                      {r.vehicles.length
                        ? <StatusBadge label={rollup.label} />
                        : <span className="text-muted">awaiting vehicles</span>}
                    </td>
                    <td className="px-3 py-1.5"><Clip width="w-32" text={r.paymentTerm} /></td>
                    <td className="px-3 py-1.5 tabular-nums">{r.executionDate ?? '—'}</td>
                    <td className="px-3 py-1.5 text-right tabular-nums">{r.transitDays ?? '—'}</td>
                    <td className="px-3 py-1.5 text-right tabular-nums">
                      {/* A dash for a trip nobody has billed yet; 0/3 for one
                          whose paperwork is genuinely outstanding. Those are
                          different facts and the column must not merge them. */}
                      {r.billing?.recorded
                        ? (
                          <span
                            className={r.billing.done === r.billing.total
                              ? 'text-[var(--color-healthy)]'
                              : 'text-[var(--color-risk)]'}
                            title={r.billing.outstanding.length
                              ? `Outstanding: ${r.billing.outstanding.join(', ')}`
                              : 'Bilty, ledger entry and clearance all recorded'}>
                            {r.billing.done}/{r.billing.total}
                          </span>
                        )
                        : <span className="text-muted" title="No billing paperwork recorded">—</span>}
                    </td>
                    <td className="px-3 py-1.5">
                      {r.recordState === 'submitted'
                        ? <span className="rounded border border-line px-1.5 py-0.5 text-[11px] text-muted">Submitted</span>
                        : <span className="rounded border border-[var(--color-watch)]/30 bg-[var(--color-watch-bg)] px-1.5 py-0.5 text-[11px] text-[var(--color-watch)]">Draft</span>}
                    </td>
                    <td className="px-3 py-1.5">
                      {r.isLocked
                        ? <span className="rounded border border-line px-1.5 py-0.5 text-[11px] text-muted"
                            title="All vehicles delivered and submitted — an admin must reopen it before editing">Closed</span>
                        : <span className="text-muted">—</span>}
                    </td>
                    <td className="px-3 py-1.5 text-right"><DelayCell days={truckingDelayDays(r)} /></td>
                    <td className="px-3 py-1.5">
                      <div className="flex gap-1.5" onClick={(e) => e.stopPropagation()}>
                        <button
                          onClick={() => navigate(`/trucking-status/${r.id}`)}
                          className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-muted"
                        >
                          Open
                        </button>
                        {canEdit && (
                          <button
                            onClick={() => navigate(`/trucking-status/${r.id}/edit/1`)}
                            disabled={r.isLocked}
                            title={r.isLocked ? 'Closed — an admin must reopen it before editing' : undefined}
                            className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-muted disabled:opacity-40"
                          >
                            Edit
                          </button>
                        )}
                        {user?.isAdmin && r.isLocked && (
                          <button
                            onClick={() => setConfirmReopen(r)}
                            disabled={reopeningId === r.id}
                            className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-muted disabled:opacity-40"
                          >
                            {reopeningId === r.id ? 'Reopening…' : 'Reopen'}
                          </button>
                        )}
                        <button
                          onClick={() => navigate(`/trucking-status/${r.id}/history`)}
                          title="View change history"
                          className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-muted"
                        >
                          History
                        </button>
                        <button
                          onClick={() => void downloadJob(r)}
                          disabled={downloadingId === r.id}
                          title="Download this trip as Excel — same columns as the full export"
                          className="rounded border border-line px-2.5 py-1 text-[11px] hover:border-muted disabled:opacity-40"
                        >
                          {downloadingId === r.id ? 'Downloading…' : 'Download'}
                        </button>
                        {/* Admin only — and only the admin ever sees a deleted
                            job to restore, since the list fetches them for
                            nobody else. */}
                        {user?.isAdmin && (
                          <RowDeleteActions
                            isDeleted={r.isDeleted}
                            busy={deletingId === r.id}
                            label={`job ${r.systemId}`}
                            onDelete={() => void handleDelete(r.id, false)}
                            onUndo={() => void handleDelete(r.id, true)}
                          />
                        )}
                      </div>
                    </td>
                  </tr>
                  {isOpen && (
                    <tr className="border-t border-line bg-canvas-alt/60">
                      <td colSpan={16} className="px-3 py-3">
                        <TruckingRowDetails row={r} />
                      </td>
                    </tr>
                  )}
                  </Fragment>
                )
              })}
              {jobs.length === 0 && (
                <tr>
                  <td colSpan={16} className="px-3 py-8 text-center text-muted">
                    {loading ? 'Loading trucking trips…' : 'No trucking trips match these filters.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </TopScrolled>
      </section>

      <ConfirmDialog
        open={!!confirmReopen}
        title="Reopen this trip?"
        description={
          <>
            <span className="font-medium text-ink">{confirmReopen?.systemId || `Trip #${confirmReopen?.id}`}</span> is
            closed. Reopening makes it editable again until it is submitted with every vehicle delivered once more.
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

interface JobFilterState {
  reference: string[]
  source: string[]
  movement: string[]
  transporter: string[]
  route: string[]
  payment: string[]
  tracking: string[]
  submitted: string[]
  closed: string[]
  vehicles: Range
  execution: Range
  delay: Range
}

const EMPTY_JOB_FILTERS: JobFilterState = {
  reference: [], source: [], movement: [], transporter: [], route: [], payment: [],
  tracking: [], submitted: [], closed: [],
  vehicles: EMPTY_RANGE, execution: EMPTY_RANGE, delay: EMPTY_RANGE,
}

function countActive(c: JobFilterState): number {
  return Object.values(c).filter((v) => (Array.isArray(v) ? v.length > 0 : rangeActive(v as Range))).length
}


function sourceOptionLabel(source: string): string {
  return ['from-logistics', 'from-import-fob', 'manual'].includes(source) ? sourceLabel(source) : source
}


function truckingDelayDays(r: TruckingListRow): number | null {
  if (!r.etaWorks) return null
  if (!r.dispatchNoteDate) return null
  const today = new Date().toISOString().slice(0, 10)
  const a = new Date(r.etaWorks).getTime()
  const b = new Date(today).getTime()
  if (Number.isNaN(a) || Number.isNaN(b)) return null
  return Math.round((b - a) / 86_400_000)
}

function DelayCell({ days }: { days: number | null }) {
  if (days === null) return <span className="text-muted">—</span>
  if (days <= 0) return <span className="tabular-nums text-[var(--color-healthy)]">{days === 0 ? 'due today' : `${-days}d left`}</span>
  return (
    <span className="inline-block rounded border border-[var(--color-risk)] bg-[var(--color-risk-bg)] px-1.5 py-0.5 text-[11px] tabular-nums text-[var(--color-risk)]" title="Past ETA to works">
      {days}d overdue
    </span>
  )
}

function SourceTag({ source }: { source: string }) {
  const isManual = source === 'manual'
  return (
    <span
      className="rounded-full px-2 py-0.5 text-[11px]"
      style={isManual
        ? { backgroundColor: 'var(--color-canvas-alt)', color: 'var(--color-muted)' }
        : { backgroundColor: 'var(--color-info-bg)', color: 'var(--color-info)' }}
    >
      {sourceLabel(source)}
    </span>
  )
}


function AgeBadge({ daysOpen }: { daysOpen: number | null }) {
  if (daysOpen === null) return <span className="text-muted">—</span>

  if (daysOpen > AGED_REQUEST_CRITICAL_DAYS) {
    return (
      <span
        className="inline-block rounded border border-[var(--color-risk)] bg-[var(--color-risk-bg)] px-1.5 py-0.5 text-[11px] tabular-nums text-[var(--color-risk)]"
        title={`Open ${daysOpen} days — no trucking trip has taken this request yet`}
      >
        {daysOpen}d open
      </span>
    )
  }

  if (daysOpen > AGED_REQUEST_WARNING_DAYS) {
    return (
      <span
        className="inline-block rounded border border-[var(--color-watch)]/30 bg-[var(--color-watch-bg)] px-1.5 py-0.5 text-[11px] tabular-nums text-[var(--color-watch)]"
        title={`Open ${daysOpen} days — no trucking trip has taken this request yet`}
      >
        {daysOpen}d open
      </span>
    )
  }

  return <span className="tabular-nums text-muted">{daysOpen}d</span>
}

function TruckingRowDetails({ row }: { row: TruckingListRow }) {
  const [openVehicle, setOpenVehicle] = useState<string | null>(null)

  const byPackage = new Map(
    (row.takenSnapshot ?? [])
      .filter((p) => p.sourcePackageId)
      .map((p) => [p.sourcePackageId!, p]),
  )
  const byItem = new Map<string, { itemDetails?: string; uom?: string }>([
    ...importItems(row.takenSnapshot).map((it) => [it.id, it] as const),
    ...(row.items ?? []).map((it) => [it.itemRef ?? '', it] as const),
  ])

  if (row.vehicles.length === 0) {
    return <div className="text-xs text-muted">No vehicles assigned yet.</div>
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[620px] text-xs">
        <thead className="text-muted">
          <tr>
            <th className="py-1 pr-2 text-left"></th>
            <th className="py-1 pr-3 text-left">Vehicle</th>
            <th className="py-1 pr-3 text-left">Type</th>
            <th className="py-1 pr-3 text-left">Status</th>
            {/* No Packages column: the row opens to list the packages
                themselves, so a count beside it says less in more space. */}
            {/* THIS JOB'S SHARE, not the truck's. The whole truck — its total
                load, hire and the other jobs on it — is the Vehicles-in-line
                card's subject; here the question is what THIS job put on it,
                which is also what its freight is apportioned by. */}
            <th className="py-1 pr-3 text-right">Gross from this trip (kg)</th>
          </tr>
        </thead>
        <tbody className="text-ink">
          {row.vehicles.map((v) => {
            const open = openVehicle === v.id
            const packages = (v.packageRefs ?? [])
              .map((r) => byPackage.get(r.packageId))
              .filter((p): p is NonNullable<typeof p> => !!p)
            const mine = vehicleJobLoad(v, row.takenSnapshot)
            const items = (v.itemAllocations ?? [])
              .map((a) => ({ item: byItem.get(a.itemId), quantity: a.quantity, weight: a.weight }))
              .filter((x) => x.item)

            return (
              <Fragment key={v.id}>
                <tr
                  className="cursor-pointer border-t border-line/60 hover:bg-canvas-alt"
                  onClick={() => setOpenVehicle(open ? null : v.id)}
                >
                  <td className="py-1 pr-2 text-muted">
                    {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                  </td>
                  {/* NO INVENTED NAME. This read `Vehicle ${i + 1}` — the
                      truck's POSITION in this trip's list, which is not a
                      vehicle number, changes when a sibling is removed, and
                      cannot be looked up or searched for. A blank says what
                      is true: nobody has entered one. */}
                  <td className="py-1 pr-3 font-medium">{v.vehicleNumber || '—'}</td>
                  <td className="py-1 pr-3">{v.vehicleType || '—'}</td>
                  <td className="py-1 pr-3">{v.trackingStatus || '—'}</td>
                  <td className="py-1 pr-3 text-right tabular-nums">{mine.grossWeight ?? '—'}</td>
                </tr>

                {open && (
                  <tr className="border-t border-line/40 bg-canvas-alt/40">
                    <td />
                    <td colSpan={4} className="py-2 pr-3">
                      {packages.length === 0 && items.length === 0 && (
                        <span className="text-[11px] text-muted">
                          Nothing assigned to this vehicle yet.
                        </span>
                      )}

                      {packages.length > 0 && (
                        <div className="mb-2">
                          <div className="mb-0.5 text-[10px] uppercase tracking-wide text-muted">Packages</div>
                          <ul className="flex flex-col gap-0.5">
                            {packages.map((pkg) => (
                              <li key={pkg.sourcePackageId} className="flex flex-wrap items-baseline gap-x-2">
                                <span className="font-medium">{pkg.label}</span>
                                {pkg.itemDetails && <span className="text-muted">{pkg.itemDetails}</span>}
                                <span className="ml-auto tabular-nums text-muted">
                                  {pkg.grossWeight != null ? `${pkg.grossWeight} kg` : '—'}
                                </span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {items.length > 0 && (
                        <div>
                          <div className="mb-0.5 text-[10px] uppercase tracking-wide text-muted">
                            Other items on this vehicle
                          </div>
                          <ul className="flex flex-col gap-0.5">
                            {items.map((x, n) => (
                              <li key={n} className="flex flex-wrap items-baseline gap-x-2">
                                <span className="font-medium">{x.item!.itemDetails || '—'}</span>
                                <span className="ml-auto tabular-nums text-muted">
                                  {/* An item measured by weight has no
                                      separate count — the weight IS the
                                      quantity, so printing both would say
                                      the same thing twice. */}
                                  {isWeightUnit(x.item!.uom)
                                    ? (x.weight != null ? `${x.weight} kg` : '—')
                                    : <>
                                        {x.quantity ?? '—'}{x.item!.uom ? ` ${x.item!.uom}` : ''}
                                        {x.weight != null && <span className="ml-2">{x.weight} kg</span>}
                                      </>}
                                </span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </td>
                  </tr>
                )}
              </Fragment>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
