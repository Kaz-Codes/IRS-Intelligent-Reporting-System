import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { PageHeader } from '@/components/PageHeader'
import { StatusBadge } from '@/components/StatusBadge'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/features/auth/AuthContext'
import { can } from '@/lib/roleAccess'
import {
  WIZARD_STEPS, marketingDelay, buildRemarksFeed,
  totalQuantity, totalNetWeight, orderTypeLabel, batchDisplayLabel,
  packingDelay, packingSavings, seaFreightSavings, packingMaterialMfgDelay,
  DOCUMENT_ITEMS, DOCUMENT_STAGES, type DocumentationStatus,
} from './schema'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { PackingProgressTag } from './PackingProgressTag'
import { ApiError } from '@/lib/api/client'
import {
  getLogisticsOrder, submitLogisticsOrder, reopenLogisticsOrder, createLogisticsBatch,
  getLinkedTruckingJobs, getLogisticsBatches, parseSubmitErrors,
  type ApiLinkedTruckingJob, type ApiLogisticsOrder,
} from '@/lib/api/logistics'
import {
  apiToRow, totalListPackageNetWeight, totalListPackageGrossWeight,
  type LogisticsListRow,
} from '@/lib/api/logisticsMap'


const DOC_STATUS_STYLE: Record<DocumentationStatus, string> = {
  'Done': 'text-[var(--color-healthy)] bg-[var(--color-healthy-bg)]',
  'In Progress': 'text-[var(--color-watch)] bg-[var(--color-watch-bg)]',
  'Pending': 'text-muted bg-canvas-alt',
}

function DocStatusChip({ status }: { status: DocumentationStatus }) {
  return (
    <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${DOC_STATUS_STYLE[status]}`}>
      {status}
    </span>
  )
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const dateShort = (v?: string) => {
  if (!v) return '—'
  const d = new Date(v)
  if (Number.isNaN(+d)) return '—'
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${String(d.getFullYear()).slice(2)}`
}
const num = (v: number) => v.toLocaleString('en-US')
const pkr = (v: number | undefined) => (v === undefined || v === 0 ? '—' : `Rs. ${Math.round(v).toLocaleString('en-US')}`)
const daysFmt = (n: number | null) => (n === null ? '—' : n <= 0 ? 'on time' : `+${n} d`)

const EXPORT_COSTS: { name: string; label: string }[] = [
  { name: 'packingCost', label: 'Packing Cost' },
  { name: 'insurance', label: 'Insurance' },
  { name: 'truckingLhrToKhi', label: 'Trucking (Lhr → Khi / HUB)' },
  { name: 'fumigationCost', label: 'Fumigation Cost' },
  { name: 'lashing', label: 'Lashing' },
  { name: 'hubCharges', label: 'HUB Charges' },
  { name: 'hubContainerMovement', label: 'HUB Transportation (Port → HUB → Port)' },
  { name: 'customClearanceCharges', label: 'Custom Clearance Charges' },
  { name: 'portCharges', label: 'Port Charges' },
  { name: 'containerDetention', label: 'Container Detention' },
  { name: 'dhlCharges', label: 'DHL Charges' },
  { name: 'seaAirFreight', label: 'Sea/Air Freight (Actual)' },
  { name: 'fobCharges', label: 'FOB Charges' },
  { name: 'loloYardCharges', label: 'LOLO + Yard Charges' },
  { name: 'dumpAtYard', label: 'Dump At Yard' },
  { name: 'dumpingFreight', label: 'Dumping Freight' },
  { name: 'weighmentCharges', label: 'Weighment Charges' },
  { name: 'loadingUnloadingCharges', label: 'Loading / Unloading / Stuffing / Lifters' },
  { name: 'portReturnCharges', label: 'Port Return Charges' },
  { name: 'portStorageCharges', label: 'Port Storage Charges' },
]
const LOCAL_COSTS: { name: string; label: string }[] = [
  { name: 'packingCost', label: 'Packing Cost' },
  { name: 'transportationCharges', label: 'Transportation Charges' },
  { name: 'containerDetention', label: 'Container Detention' },
  { name: 'fobCharges', label: 'FOB Charges' },
]


export default function LogisticsStatusDetail() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const { user } = useAuth()

  const [row, setRow] = useState<LogisticsListRow | null>(null)
  const [truckingJobs, setTruckingJobs] = useState<ApiLinkedTruckingJob[]>([])
  const [batches, setBatches] = useState<ApiLogisticsOrder[]>([])
  const [loading, setLoading] = useState(true)
  const [notFound, setNotFound] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [reopening, setReopening] = useState(false)
  const [confirmReopen, setConfirmReopen] = useState(false)
  const [submitErrors, setSubmitErrors] = useState<string[] | null>(null)
  const [creatingBatch, setCreatingBatch] = useState(false)

  const load = useCallback(async () => {
    if (!id) return
    setLoading(true)
    setError(null)
    setNotFound(false)
    try {
      const o = await getLogisticsOrder(id)
      setRow(apiToRow(o))
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) setNotFound(true)
      else setError(err instanceof Error ? err.message : 'Could not load this order')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => { void load() }, [load])

  useEffect(() => {
    if (!id) return
    let cancelled = false
    getLogisticsBatches(id)
      .then((b) => { if (!cancelled) setBatches(b) })
      .catch(() => { /* strip just doesn't render */ })
    return () => { cancelled = true }
  }, [id, row?.batchInfo.batchesEver])

  async function handleCreateBatch() {
    if (!row) return
    setCreatingBatch(true)
    setError(null)
    try {
      const created = await createLogisticsBatch(row.id)
      navigate(`/logistics-status/${created.id}/edit/2`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create a new batch')
    } finally {
      setCreatingBatch(false)
    }
  }

  useEffect(() => {
    if (!id) return
    let cancelled = false
    getLinkedTruckingJobs(id)
      .then((jobs) => { if (!cancelled) setTruckingJobs(jobs) })
      .catch(() => { /* panel just says "not linked" */ })
    return () => { cancelled = true }
  }, [id])

  async function handleSubmit() {
    if (!row) return
    setSubmitting(true)
    setError(null)
    setSubmitErrors(null)
    try {
      await submitLogisticsOrder(row.id)
      await load()
    } catch (err) {
      if (err instanceof ApiError) {
        const parsed = parseSubmitErrors(err.detail)
        if (parsed) { setSubmitErrors(parsed.errors); return }
      }
      setError(err instanceof Error ? err.message : 'Could not submit this order')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleReopen() {
    if (!row) return
    setConfirmReopen(false)
    setReopening(true)
    setError(null)
    try {
      await reopenLogisticsOrder(row.id)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not reopen this order')
    } finally {
      setReopening(false)
    }
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <PageHeader title="Loading order…" module="logisticsStatus" />
      </div>
    )
  }

  if (notFound || !row) {
    return (
      <div className="space-y-4">
        <PageHeader title="Logistics order not found" module="logisticsStatus" />
        {error && <p className="text-sm text-risk">{error}</p>}
        <button onClick={() => navigate('/logistics-status')} className="text-sm text-brand hover:underline">
          ← Back to logistics orders
        </button>
      </div>
    )
  }

  const editable = (can(user, 'editAny') || can(user, 'editOwnDraft')) && !row.isLocked
  const submittable = editable && row.recordState !== 'submitted'
  const submitBlocked = row.missingFields.length > 0

  const isExport = row.orderType === 'Export'
  const costs = isExport ? EXPORT_COSTS : LOCAL_COSTS
  const costTotal = costs.reduce((s, c) => s + (Number((row as unknown as Record<string, number>)[c.name]) || 0), 0)

  const allOrderItems = row.jobs.flatMap((j) => j.items)
  const jobNoByItemId = new Map(row.jobs.flatMap((j) => j.items.map((it) => [it.id, j.jobNo] as const)))

  const qty = totalQuantity(row.jobs)
  const netW = totalNetWeight(row.jobs)
  const arrivalDelay = row.arrivalDelayDays ?? null
  const transitTime = row.transitTimeDays ?? null
  const totalPkgNet = totalListPackageNetWeight(row.packages)
  const totalPkgGross = totalListPackageGrossWeight(row.packages)
  const mDelay = marketingDelay(row.firstRfdDate, row.gateOutDate)
  const pDelay = packingDelay(row)
  const mfgDelay = packingMaterialMfgDelay(row)
  const pSavings = packingSavings(row)
  const seaFreightSaving = seaFreightSavings(row)
  const feed = buildRemarksFeed(row.remarksLog)

  const siblingAllocations = batches
    .filter((b) => b.id !== row.id)
    .flatMap((b) => (b.packages ?? []).filter((p) => !p.is_deleted))
    .flatMap((p) => (Array.isArray(p.allocations) ? (p.allocations as { itemId: string; quantity?: number }[]) : []))
  const outstanding: Record<string, number> = {}
  for (const item of allOrderItems) {
    const allocated = row.packages.reduce(
      (sum, pkg) => sum + pkg.allocations
        .filter((a) => a.itemId === item.id)
        .reduce((s, a) => s + (a.quantity ?? 0), 0),
      0,
    ) + siblingAllocations
      .filter((a) => a.itemId === item.id)
      .reduce((s, a) => s + (a.quantity ?? 0), 0)
    outstanding[item.id] = Math.max(0, (item.quantity ?? 0) - allocated)
  }

  const EditLink = ({ step }: { step: string }) => {
    if (!editable) return null
    const stepNo = WIZARD_STEPS.find((s) => s.key === step)?.step ?? 1
    return (
      <button onClick={() => navigate(`/logistics-status/${row.id}/edit/${stepNo}`)} className="ml-auto text-xs text-brand hover:underline">
        Edit
      </button>
    )
  }

  return (
    <div className="space-y-4 pb-16">
      <div className="text-xs text-muted">
        <button onClick={() => navigate('/logistics-status')} className="hover:underline">Logistics Status</button>
        {' › '}{row.systemId}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <PageHeader
          title={row.systemId}
          subtitle={`${row.customerName} · ${orderTypeLabel(row.department, row.orderType)} · ${batchDisplayLabel(row.batchNo, row.batchLabel)} · ${allOrderItems.length} item${allOrderItems.length === 1 ? '' : 's'}`}
          module="logisticsStatus"
        />
        <div className="flex flex-wrap items-center gap-3">
          <StatusBadge label={row.status} />
          <span className={`rounded border px-1.5 py-0.5 text-[11px] ${row.recordState === 'submitted'
            ? 'border-line text-muted'
            : 'border-[var(--color-watch)]/30 bg-[var(--color-watch-bg)] text-[var(--color-watch)]'}`}>
            {row.recordState === 'submitted' ? 'Submitted' : 'Draft'}
          </span>
          {/* Items of this ORDER not yet packed, on any batch — opens Packing. */}
          <PackingProgressTag
            progress={row.packingProgress}
            unallocatedItems={row.unallocatedItems}
            unallocatedJobs={row.unallocatedJobs}
            outstanding={row.packingOutstanding}
            onClick={editable ? () => navigate(`/logistics-status/${row.id}/edit/2`) : undefined}
          />
          {row.isLocked && (
            <span className="rounded border border-line px-1.5 py-0.5 text-[11px] text-muted"
              title="Delivered and submitted — an admin must reopen it before editing">
              Closed
            </span>
          )}
          {row.isLocked && user?.isAdmin && (
            <Button variant="outline" onClick={() => setConfirmReopen(true)} disabled={reopening}>
              {reopening ? 'Reopening…' : 'Reopen'}
            </Button>
          )}
          <Button variant="outline" onClick={() => window.print()}>Export PDF</Button>
          {submittable && (
            <Button
              variant="outline"
              onClick={() => void handleSubmit()}
              disabled={submitting || submitBlocked}
              title={submitBlocked ? `Missing: ${row.missingFields.join(', ')}` : undefined}
            >
              {submitting ? 'Submitting…' : 'Submit'}
            </Button>
          )}
          {editable && (
            <Button asChild>
              <a href="#" onClick={(e) => { e.preventDefault(); navigate(`/logistics-status/${row.id}/edit/order`) }}>
                Edit order
              </a>
            </Button>
          )}
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-3 rounded-lg bg-risk-bg px-3 py-2 text-sm text-risk">
          <span>{error}</span>
          <button type="button" onClick={() => void load()} className="underline">Retry</button>
        </div>
      )}

      {submitErrors && submitErrors.length > 0 && (
        <div className="rounded-lg bg-risk-bg px-3 py-2.5 text-sm text-risk">
          <p className="font-medium">This order can’t be submitted yet:</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {submitErrors.map((e, i) => <li key={i}>{e}</li>)}
          </ul>
        </div>
      )}

      {row.isLocked && (
        <div className="rounded-lg border border-line bg-canvas-alt px-3.5 py-2.5 text-sm text-muted">
          This order is closed. An admin must reopen it before it can be edited.
        </div>
      )}

      {/* key figures */}
      <div className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-3 lg:grid-cols-6">
        <KeyFigure label="Total quantity" value={num(qty)} sub={`${allOrderItems.length} item line${allOrderItems.length === 1 ? '' : 's'}`} />
        <KeyFigure label="Total weight" value={`${num(totalPkgGross)} kg`} sub={`${num(totalPkgNet)} kg net`} />
        <KeyFigure label="MO No." value={row.moNo || '—'} sub={batchDisplayLabel(row.batchNo, row.batchLabel)} />
        <KeyFigure label="Packages" value={row.packages.length ? String(row.packages.length) : '—'} sub={row.packages.length ? (row.packingStatus ?? 'No packing status') : 'None yet'} />
        <KeyFigure label="Expenditure" value={pkr(costTotal || undefined)} sub={`${costs.length} cost line${costs.length === 1 ? '' : 's'} tracked`} />
        <KeyFigure label="Incoterm" value={row.incoterm || '—'} sub={row.department} />
      </div>

      {/* batches on this order — only shown once there's more than one to
          distinguish; every batch's own row here is a full order in its own
          right (own status, own packages) — this is a directory, not a
          summary of one. */}
      {batches.length > 1 && (
        <div className="rounded-xl border border-line bg-surface">
          <div className="border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted">
            Batches on this order
          </div>
          <div className="divide-y divide-line">
            {batches.map((b) => (
              <div key={b.id} className="flex flex-wrap items-center gap-3 px-4 py-2 text-sm">
                <span className="font-medium tabular-nums">
                  {batchDisplayLabel(b.batch_info.batch_sequence, b.batch_label ?? undefined)}
                </span>
                {b.id === row.id && (
                  <span className="rounded border border-line px-1.5 py-0.5 text-[10.5px] text-muted">This batch</span>
                )}
                {b.batch_info.is_founding && (
                  <span className="rounded border border-brand/30 bg-brand/10 px-1.5 py-0.5 text-[10.5px] text-brand">Founding</span>
                )}
                <StatusBadge label={b.current_status ?? ''} />
                {b.id !== row.id && (
                  <button
                    onClick={() => navigate(`/logistics-status/${b.id}`)}
                    className="ml-auto text-xs text-brand hover:underline"
                  >
                    Open →
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* section nav */}
      <nav className="sticky top-0 z-20 -mx-1 flex gap-1 overflow-x-auto rounded-lg border border-line bg-surface p-1 shadow-sm">
        {WIZARD_STEPS.map((s) => (
          <a key={s.key} href={`#s-${s.key}`} className="flex-1 whitespace-nowrap rounded px-3 py-1.5 text-center text-xs text-muted hover:bg-canvas-alt hover:text-ink">
            {s.label}
          </a>
        ))}
      </nav>

      {/* 1 — order */}
      <Section id="s-order" title="Order details" edit={<EditLink step="order" />}>
        <FieldGrid>
          <Field label="Department" value={row.department} />
          <Field label="Order type" value={row.orderType} />
          <Field label="Customer" value={row.customerName} span={2} />
          <Field label="Origin" value={isExport ? row.originCountry : `${row.originCity}, ${row.originProvince}`} />
          <Field label="MO No." value={row.moNo} mono />
          <Field label="Batch" value={batchDisplayLabel(row.batchNo, row.batchLabel)} />
          <Field label="Incoterm" value={row.incoterm} />
          <Field label="First RFD (this batch)" value={dateShort(row.firstRfdDate)} mono />
          <Field label="Actual RFD (this batch)" value={dateShort(row.actualRfdDate)} mono />
        </FieldGrid>

        <div className="mt-4 overflow-auto rounded-lg border border-line">
          <table className="w-full text-sm">
            <thead className="bg-canvas-alt text-xs text-muted">
              <tr>
                <th className="px-3 py-2 text-left">Job #</th>
                <th className="px-3 py-2 text-left">Component detail</th>
                <th className="px-3 py-2 text-right">Quantity</th>
                <th className="px-3 py-2 text-right">Net wt (kg)</th>
              </tr>
            </thead>
            <tbody>
              {row.jobs.map((j, i) => (
                <tr key={i} className="border-t border-line">
                  <td className="px-3 py-2 tabular-nums text-muted">{j.jobNo || '—'}</td>
                  <td className="px-3 py-2">{j.componentDetail || <span className="italic text-muted">Not named</span>}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{j.quantity !== undefined ? num(j.quantity) : '—'}</td>
                  <td className="px-3 py-2 text-right tabular-nums">{j.netWeight !== undefined ? num(j.netWeight) : '—'}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="border-t-2 border-line font-semibold">
                <td className="px-3 py-2">Total</td>
                <td className="px-3 py-2" />
                <td className="px-3 py-2 text-right tabular-nums">{num(qty)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{num(netW)}</td>
              </tr>
            </tfoot>
          </table>
        </div>

        {allOrderItems.length > 0 && (
          <div className="mt-3 overflow-auto rounded-lg border border-line">
            <table className="w-full text-sm">
              <thead className="bg-canvas-alt text-xs text-muted">
                <tr>
                  <th className="px-3 py-2 text-left">Item</th>
                  <th className="px-3 py-2 text-right">Quantity</th>
                  <th className="px-3 py-2 text-right">Net wt (kg)</th>
                  <th className="px-3 py-2 text-right">Unit wt (kg)</th>
                </tr>
              </thead>
              <tbody>
                {allOrderItems.map((it, i) => (
                  <tr key={i} className="border-t border-line">
                    <td className="px-3 py-2">{it.itemName || <span className="italic text-muted">Not named</span>}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{it.quantity !== undefined ? num(it.quantity) : '—'}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{it.netWeight !== undefined ? num(it.netWeight) : '—'}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{it.unitWeight !== undefined ? num(it.unitWeight) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      {/* 2 — packing */}
      <Section id="s-packing" title="Packing" edit={<EditLink step="packing" />}>
        {/* batch-level packing — entered once for the whole batch */}
        <div className="mb-3 flex items-center gap-2">
          <span className="text-[13px] font-semibold">This batch</span>
          {row.packingStatus && <span className="ml-auto"><StatusBadge label={row.packingStatus} /></span>}
        </div>
        <FieldGrid>
          <Field label="Packing works" value={row.packingWorks.length ? row.packingWorks.join(', ') : undefined} span={2} />
          <Field label="Colour code" value={row.colourCode} />
          <Field label="Target packing date" value={dateShort(row.targetPackingDate)} mono />
          <Field label="Packing date" value={dateShort(row.packingDate)} mono />
          <Field label="Packing delay" value={daysFmt(pDelay)} mono />
          <Field label="Target pkg material mfg" value={dateShort(row.targetPackingMaterialMfgDate)} mono />
          <Field label="Actual pkg material mfg" value={dateShort(row.actualPackingMaterialMfgDate)} mono />
          <Field label="Pkg material mfg delay" value={daysFmt(mfgDelay)} mono />
          <Field label="Quoted / actual cost" value={`${pkr(row.quotedPackingCost)} / ${pkr(row.packingCost)}`} mono />
          <Field label="Savings" value={pSavings === null ? undefined : pkr(pSavings)} mono />
        </FieldGrid>

        <div className="mt-4" />
        {row.packages.length === 0 ? (
          <p className="text-sm text-muted">No packages added yet.</p>
        ) : (
          <div className="space-y-3">
            {row.packages.map((pkg, i) => {
              return (
                <div key={i} className="rounded-lg border border-line">
                  <div className="flex flex-wrap items-center gap-2 border-b border-line bg-canvas-alt px-3 py-2 text-[13px]">
                    <span className="font-semibold">Package {i + 1}</span>
                    {pkg.packageNo && <span className="text-muted">({pkg.packageNo})</span>}
                  </div>
                  <div className="p-3">
                    <FieldGrid>
                      <Field label="Box weight" value={pkg.boxWeight !== undefined ? `${num(pkg.boxWeight)} kg` : undefined} mono />
                      <Field label="Box size (L × W × H)" mono value={
                        [pkg.boxLength, pkg.boxWidth, pkg.boxHeight].some((d) => d !== undefined)
                          ? `${[pkg.boxLength, pkg.boxWidth, pkg.boxHeight].map((d) => (d === undefined ? '—' : num(d))).join(' × ')} in`
                          : undefined} />
                      <Field label="Box net weight" value={pkg.boxNetWeight !== undefined ? `${num(pkg.boxNetWeight)} kg` : undefined} mono />
                      <Field label="Box gross weight" value={pkg.boxGrossWeight !== undefined ? `${num(pkg.boxGrossWeight)} kg` : undefined} mono />
                    </FieldGrid>
                  </div>
                  {pkg.allocations.length > 0 && (
                    <div className="border-t border-line px-4 py-2 text-[12px] text-muted">
                      {pkg.allocations.map((a) => {
                        const item = allOrderItems.find((it) => it.id === a.itemId)
                        const jobNo = jobNoByItemId.get(a.itemId)
                        const label = item
                          ? (jobNo ? `${jobNo} · ${item.itemName || 'Unnamed item'}` : item.itemName || 'Unnamed item')
                          : 'Item no longer on this order'
                        return (
                          <div key={a.id}>
                            {label}: {a.quantity ?? 0}
                          </div>
                        )
                      })}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}

        <div className="mt-4 overflow-auto rounded-lg border border-line">
          <table className="w-full text-sm">
            <thead className="bg-canvas-alt text-xs text-muted">
              <tr>
                <th className="px-3 py-2 text-left">Item</th>
                <th className="px-3 py-2 text-right">Order qty</th>
                <th className="px-3 py-2 text-right">Outstanding</th>
              </tr>
            </thead>
            <tbody>
              {allOrderItems.map((item) => {
                const rest = outstanding[item.id] ?? item.quantity ?? 0
                return (
                  <tr key={item.id} className="border-t border-line">
                    <td className="px-3 py-2">{item.itemName || '—'}</td>
                    <td className="px-3 py-2 text-right tabular-nums text-muted">{item.quantity ?? '—'}</td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {rest === 0 ? <span className="text-[var(--color-healthy)]">Fully allocated</span> : <span className="text-[var(--color-watch)]">{rest}</span>}
                    </td>
                  </tr>
                )
              })}
            </tbody>
            <tfoot>
              <tr className="border-t-2 border-line font-semibold">
                <td className="px-3 py-2">Package totals</td>
                <td colSpan={2} className="px-3 py-2 text-right tabular-nums">
                  {num(totalPkgNet)} kg net · {num(totalPkgGross)} kg gross
                </td>
              </tr>
            </tfoot>
          </table>
        </div>
      </Section>

      {/* 3 — shipping */}
      <Section id="s-shipping" title="Shipping" edit={<EditLink step="shipping" />}>
        {!isExport && (
          <p className="mb-3 text-xs italic text-muted">Shipping details usually apply to export orders.</p>
        )}
        <div className="mb-4 overflow-auto rounded-lg border border-line">
          <table className="w-full text-sm">
            <thead className="bg-canvas-alt text-xs text-muted">
              <tr>
                <th className="px-3 py-2 text-left">Container type</th>
                <th className="px-3 py-2 text-left">Container no.</th>
                <th className="px-3 py-2 text-left">Packages</th>
              </tr>
            </thead>
            <tbody>
              {row.containers.length === 0 && (
                <tr><td colSpan={3} className="px-3 py-4 text-center text-muted">No containers added yet</td></tr>
              )}
              {row.containers.map((c, i) => {
                const isShared = c.consignmentId !== row.id
                const packagesHere = row.packages.filter((p) => p.containerId === c.backendId)
                return (
                  <tr key={i} className="border-t border-line">
                    <td className="px-3 py-2">
                      {c.containerType || '—'}
                      {isShared && (
                        <span className="ml-1.5 rounded bg-brand/10 px-1.5 py-0.5 text-[10px] text-brand">Shared</span>
                      )}
                    </td>
                    <td className="px-3 py-2 tabular-nums text-muted">{c.containerNo || '—'}</td>
                    <td className="px-3 py-2 text-muted">
                      {packagesHere.length === 0 ? '—' : packagesHere.map((p) => p.packageNo ?? `#${p.backendId}`).join(', ')}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <FieldGrid>
          <Field label="POL" value={row.pol} />
          <Field label="POD" value={row.pod} />
          <Field label="Shipping line" value={row.shippingLine} />
          <Field label="Clearing agent" value={row.clearingAgent} />
          <Field label="Booking no." value={row.bookingNo} mono />
          <Field label="Port in date" value={dateShort(row.portInDate)} mono />
          <Field label="ETD / sailing date" value={dateShort(row.etdSailingDate)} mono />
          <Field label="CRO arrival date" value={dateShort(row.croArrivalDate)} mono />
          <Field label="Actual arrival date" value={dateShort(row.actualArrivalDate)} mono />
          <Field label="Arrival delay" value={daysFmt(arrivalDelay)} mono />
          <Field label="Transit time" value={transitTime === null ? '—' : `${transitTime} d`} mono />
          <Field label="HUB arrival date" value={dateShort(row.hubArrivalDate)} mono />
          <Field label="HUB stayed" value={row.hubStayedDays == null ? '—' : `${row.hubStayedDays} d`} mono />
          <Field label="C.C. docs date" value={dateShort(row.ccDocsDate)} mono />
          <Field label="Shipping agent" value={row.shippingAgent} />
          <Field label="Cut off date" value={dateShort(row.cutOffDate)} mono />
          <Field label="Stuffing location" value={row.stuffingLocation} />
          <Field label="Pick-up from" value={row.pickupFrom} />
          <Field label="Vessel / voyage" value={row.vesselVoyage} />
        </FieldGrid>
      </Section>

      {/* 4 — expenditures */}
      <Section id="s-expenditures" title="Expenditures" edit={<EditLink step="expenditures" />}>
        <div className="overflow-auto rounded-lg border border-line">
          <table className="w-full text-sm">
            <tbody>
              {costs.map((c) => {
                const v = Number((row as unknown as Record<string, number>)[c.name]) || 0
                return (
                  <tr key={c.name} className="border-t border-line first:border-t-0">
                    <td className="px-3 py-2 text-muted">{c.label}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{pkr(v)}</td>
                  </tr>
                )
              })}
            </tbody>
            <tfoot>
              <tr className="border-t-2 border-line font-semibold">
                <td className="px-3 py-2">Total expenditure</td>
                <td className="px-3 py-2 text-right tabular-nums">{pkr(costTotal)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
        <p className="mt-2 text-xs italic text-muted">
          {isExport ? 'Export orders track the full cost set.' : 'Local orders only track packing and transportation charges.'}
        </p>
        {isExport && (
          <div className="mt-2 flex items-center justify-between rounded-lg border border-line bg-canvas-alt px-3 py-2 text-sm">
            <span className="text-muted">Quoted sea/air freight: {pkr(row.quotedSeaFreight)}</span>
            <span className={
              seaFreightSaving === null ? 'text-muted'
                : seaFreightSaving < 0 ? 'text-[var(--color-risk)]' : 'text-[var(--color-healthy)]'
            }>
              {seaFreightSaving === null ? '—'
                : seaFreightSaving < 0 ? `Over by ${pkr(Math.abs(seaFreightSaving))}` : `Saved ${pkr(seaFreightSaving)}`}
            </span>
          </div>
        )}
      </Section>

      {/* 5 — status */}
      <Section id="s-status" title="Status" edit={<EditLink step="status" />}>
        <FieldGrid>
          <Field label="Current status" value={<StatusBadge label={row.status} />} />
          <Field label="Marketing RFD delay" value={daysFmt(mDelay)} mono />
          <Field label="Gate out date" value={dateShort(row.gateOutDate)} mono />
        </FieldGrid>

        <div className="mt-3 rounded-lg border border-line bg-canvas-alt px-3 py-2.5 text-[13px]">
          <div className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">Trucking</div>
          {/* Read-through via GET /logistics/{id}/trucking-jobs — the reverse
              lookup cross_module already provides. "Sent" is the order's own
              flag; a job existing is what proves trucking actually took it. */}
          {truckingJobs.length === 0 ? (
            !row.sentToTrucking
              ? <p className="text-muted">Not sent to Trucking yet.</p>
              : <p className="text-muted">Awaiting trucking pickup — visible as an open request in Trucking Status.</p>
          ) : (
            <div className="space-y-1.5">
              {truckingJobs.map((job) => {
                const vehicles = (job.vehicles ?? []).filter((v) => !v.is_deleted)
                const delivered = vehicles.filter((v) => v.tracking_status === 'Delivered').length
                const rollup = vehicles.length === 0
                  ? 'No vehicles yet'
                  : delivered === vehicles.length
                    ? 'All delivered'
                    : `${delivered} of ${vehicles.length} delivered`
                return (
                  <div key={job.id} className="grid gap-1 sm:grid-cols-3">
                    <div><span className="text-muted">Job:</span> #{job.id}</div>
                    <div><span className="text-muted">Transporter:</span> {job.transporter_name || '—'}</div>
                    <div><span className="text-muted">Vehicles:</span> {vehicles.length}</div>
                    <div className="sm:col-span-3"><span className="text-muted">Tracking:</span> {rollup}</div>
                  </div>
                )
              })}
            </div>
          )}
        </div>

        {/* Generated server-side (build_system_remarks) — never stored, never
            editable. Legacy `system: true` rows already in remarksLog (from
            before system remarks moved server-side) still render below,
            alongside this rather than instead of it — they're real history
            for existing orders and are never regenerated or removed. */}
        <div className="mt-3 rounded-lg border border-line bg-canvas-alt px-3 py-2.5 text-[13px] leading-relaxed text-ink/80">
          {row.systemRemarks || 'No system-generated history yet.'}
        </div>

        {feed.length > 0 && (
          <div className="mt-3 space-y-2">
            {feed.map((entry) => (
              <div key={entry.id} className="rounded-lg border border-line bg-canvas-alt/40 px-3 py-2 text-[13px]">
                <div className="mb-0.5 flex items-center gap-2 text-[11px] text-muted">
                  {entry.system && (
                    <span className="rounded bg-[var(--color-info-bg)] px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-[var(--color-info)]">
                      System
                    </span>
                  )}
                  <span>{entry.authoredBy}</span>
                  <span>·</span>
                  <span>{new Date(entry.authoredAt).toLocaleString()}</span>
                </div>
                <p className="text-ink/80">{entry.text}</p>
              </div>
            ))}
          </div>
        )}
      </Section>

      {/* 6 — documentation, per BATCH. A bank name / payment term nobody has
          entered reads "Pending", like the documents themselves. */}
      <Section id="s-documentation" title="Documentation" edit={<EditLink step="documentation" />}>
        <FieldGrid>
          <Field label="Bank name" value={row.bankName || 'Pending'} />
          <Field label="Payment term" value={row.paymentTerm || 'Pending'} />
        </FieldGrid>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          {DOCUMENT_STAGES.map(({ stage, label }) => (
            <div key={stage} className="rounded-lg border border-line">
              <div className="border-b border-line px-3 py-2 text-xs font-semibold uppercase tracking-wide text-muted">
                {label}
              </div>
              <div className="divide-y divide-line">
                {DOCUMENT_ITEMS.filter((d) => d.stage === stage).map((d) => (
                  <div key={d.key} className="flex items-center justify-between gap-3 px-3 py-2 text-[13px]">
                    <span className="text-ink">{d.label}</span>
                    <DocStatusChip status={row[d.key]} />
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </Section>

      {/* "Create New Batch" sits on its own at the bottom-left of the page,
          not among the header's toolbar buttons — it is a bigger decision
          than Export/Submit/Edit (it starts a whole new order record), and
          only against the FOUNDING batch (see LogisticsStatusList.tsx's own
          note on why a sibling batch doesn't get this too). Styled like the
          navbar's own selected state (bg-brand/text-on-brand) so it reads as
          more than just another grey button. */}
      {editable && row.batchInfo.isFounding && (
        <div className="flex justify-start">
          <Button
            onClick={() => void handleCreateBatch()}
            disabled={creatingBatch}
            title="Start a new batch of this order — packing, shipping and status start fresh"
          >
            {creatingBatch ? 'Creating…' : 'Create New Batch'}
          </Button>
        </div>
      )}

      <ConfirmDialog
        open={confirmReopen}
        title="Reopen this order?"
        description={
          <>
            <span className="font-medium text-ink">{row.systemId}</span> is closed. Reopening
            makes it editable again until it is submitted at "Delivered" once more.
          </>
        }
        confirmLabel="Yes, reopen it"
        confirmingLabel="Reopening…"
        confirming={reopening}
        danger={false}
        onConfirm={() => void handleReopen()}
        onCancel={() => setConfirmReopen(false)}
      />
    </div>
  )
}

/* ---------- small local building blocks, matching ImportsStatusDetail's ---------- */

function KeyFigure({ label, value, sub, warn }: { label: string; value: string; sub?: string; warn?: boolean }) {
  return (
    <div className={`bg-surface px-3.5 py-2.5 ${warn ? 'bg-[var(--color-watch-bg)]' : ''}`}>
      <div className={`text-[10px] font-semibold uppercase tracking-wide ${warn ? 'text-[var(--color-watch)]' : 'text-muted'}`}>{label}</div>
      <div className="mt-0.5 truncate text-[15px] font-semibold tabular-nums">{value}</div>
      {sub && <div className="mt-0.5 truncate text-[10.5px] text-muted">{sub}</div>}
    </div>
  )
}

function Section({
  id, title, children, edit,
}: { id: string; title: string; children: React.ReactNode; edit?: React.ReactNode }) {
  return (
    <section id={id} className="scroll-mt-20 rounded-xl border border-line bg-surface">
      <div className="flex items-center gap-2 border-b border-line px-4 py-2.5">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-muted">{title}</h2>
        {edit}
      </div>
      <div className="p-4">{children}</div>
    </section>
  )
}

function FieldGrid({ children }: { children: React.ReactNode }) {
  return <div className="grid grid-cols-2 gap-x-5 gap-y-3 lg:grid-cols-4">{children}</div>
}

function Field({
  label, value, span, mono,
}: { label: string; value?: React.ReactNode; span?: 2; mono?: boolean }) {
  return (
    <div className={span === 2 ? 'col-span-2' : undefined}>
      <div className="text-[10.5px] uppercase tracking-wide text-muted">{label}</div>
      <div className={`mt-0.5 text-[13.5px] ${mono ? 'tabular-nums' : ''}`}>
        {value === undefined || value === null || value === '' ? <span className="italic text-muted">—</span> : value}
      </div>
    </div>
  )
}
