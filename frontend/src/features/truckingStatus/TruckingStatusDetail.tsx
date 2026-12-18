import { useCallback, useEffect, useState } from 'react'
import { Link, useParams, useNavigate } from 'react-router-dom'
import { PageHeader } from '@/components/PageHeader'
import { StatusBadge } from '@/components/StatusBadge'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { useAuth } from '@/features/auth/AuthContext'
import { can } from '@/lib/roleAccess'
import {
  freightSavings,
  ratePerKg,
  jobGrossWeight,
  vehicleJobLoad,
  trackingRollup,
  carriedItems,
  importItems,
  jobDisplayName,
} from './schema'
import { ApiError } from '@/lib/api/client'
import {
  getTruckingJob, submitTruckingJob, reopenTruckingJob, parseSubmitErrors,
} from '@/lib/api/trucking'
import { apiToRow, sourceLabel, type TruckingListRow } from '@/lib/api/truckingMap'

const rs = (v?: number | null) => (v === undefined || v === null ? '—' : `Rs. ${Math.round(v).toLocaleString('en-US')}`)


function delayDays(r: TruckingListRow): number | null {
  if (!r.etaWorks || !r.dispatchNoteDate) return null
  const eta = new Date(r.etaWorks).getTime()
  const today = new Date(new Date().toISOString().slice(0, 10)).getTime()
  if (Number.isNaN(eta)) return null
  return Math.round((today - eta) / 86_400_000)
}

export function TruckingStatusDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()

  const [row, setRow] = useState<TruckingListRow | null>(null)
  const [loading, setLoading] = useState(true)
  const [notFound, setNotFound] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [reopening, setReopening] = useState(false)
  const [confirmReopen, setConfirmReopen] = useState(false)
  const [submitErrors, setSubmitErrors] = useState<string[] | null>(null)

  const load = useCallback(async () => {
    if (!id) return
    setLoading(true)
    setError(null)
    setNotFound(false)
    try {
      setRow(apiToRow(await getTruckingJob(id)))
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) setNotFound(true)
      else setError(err instanceof Error ? err.message : 'Could not load this trip')
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => { void load() }, [load])

  async function handleSubmit() {
    if (!row) return
    setSubmitting(true)
    setError(null)
    setSubmitErrors(null)
    try {
      await submitTruckingJob(row.id)
      await load()
    } catch (err) {
      if (err instanceof ApiError) {
        const parsed = parseSubmitErrors(err.detail)
        if (parsed) { setSubmitErrors(parsed.errors); return }
      }
      setError(err instanceof Error ? err.message : 'Could not submit this trip')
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
      await reopenTruckingJob(row.id)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not reopen this trip')
    } finally {
      setReopening(false)
    }
  }

  if (loading) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="Loading trip…" module="truckingStatus" />
      </div>
    )
  }

  if (notFound || !row) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title={`Trucking Trip ${id}`} subtitle="Detail view" module="truckingStatus" />
        <Card>
          <CardContent className="flex h-40 flex-col items-center justify-center gap-2 text-muted">
            <span>No trucking trip found for {id}.</span>
            {error && <span className="text-risk">{error}</span>}
            <button onClick={() => navigate('/trucking-status')} className="text-sm text-accent hover:underline">
              ← Back to trucking
            </button>
          </CardContent>
        </Card>
      </div>
    )
  }

  const carried = carriedItems(row.takenSnapshot, row.vehicles)
  const fromImports = importItems(row.takenSnapshot)
  const naming = jobDisplayName(row, row.systemId)

  const canEdit = (can(user, 'editAny') || can(user, 'editOwnDraft')) && !row.isLocked
  const submittable = canEdit && row.recordState !== 'submitted'
  const submitBlocked = row.missingFields.length > 0

  const gross = jobGrossWeight(row.vehicles, row.takenSnapshot)
  const savings = freightSavings(row.quotedFreight, row.actualFreight)
  const rate = ratePerKg(row.actualFreight, gross)
  const totals = row.invoiceTotals
  const unpaid = totals?.unpaid ?? null
  const notInvoiced = totals?.not_invoiced ?? null
  const rollup = trackingRollup(row.vehicles)
  const delay = delayDays(row)

  const sourceHref =
    row.sourceRef && row.source === 'from-logistics'
      ? `/logistics-status/${row.sourceRef}`
      : row.sourceRef && row.source === 'from-import-fob'
        ? `/imports-status/${row.sourceRef}`
        : null

  return (
    <div className="flex flex-col gap-4 pb-16">
      <div className="text-xs text-muted">
        <button onClick={() => navigate('/trucking-status')} className="hover:underline">Trucking Status</button>
        {' › '}{row.systemId}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        {/* NAMED, NOT NUMBERED — the same rule the wizard heading uses.
            `systemId` is a route target; what a person calls this trip is its
            Shipment Ref. / IDM, or its Bilty # on an intrafactory move. The
            fallback says it is a fallback, in the subtitle, rather than
            letting a bare id read as the reference. */}
        <PageHeader
          title={`Trucking Trip ${naming.name}`}
          subtitle={[
            row.movementType || 'Movement not set',
            sourceLabel(row.source),
            naming.isFallback ? naming.note : null,
          ].filter(Boolean).join(' · ')}
          module="truckingStatus"
        />
        <div className="flex flex-wrap items-center gap-3">
          {/* Job-level tracking is a ROLLUP over the vehicles, never stored. */}
          {row.vehicles.length > 0 && <StatusBadge label={rollup.label} />}
          <span className={`rounded border px-1.5 py-0.5 text-[11px] ${row.recordState === 'submitted'
            ? 'border-line text-muted'
            : 'border-[var(--color-watch)]/30 bg-[var(--color-watch-bg)] text-[var(--color-watch)]'}`}>
            {row.recordState === 'submitted' ? 'Submitted' : 'Draft'}
          </span>
          {row.isLocked && (
            <span className="rounded border border-line px-1.5 py-0.5 text-[11px] text-muted"
              title="All vehicles delivered and submitted — an admin must reopen it before editing">
              Closed
            </span>
          )}
          {row.isLocked && user?.isAdmin && (
            <Button variant="outline" onClick={() => setConfirmReopen(true)} disabled={reopening}>
              {reopening ? 'Reopening…' : 'Reopen'}
            </Button>
          )}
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
          {canEdit && (
            <Button asChild variant="outline">
              <Link to={`/trucking-status/${row.id}/edit/1`}>Edit</Link>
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
          <p className="font-medium">This trip can’t be submitted yet:</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {submitErrors.map((e, i) => <li key={i}>{e}</li>)}
          </ul>
        </div>
      )}

      {row.isLocked && (
        <div className="rounded-lg border border-line bg-canvas-alt px-3.5 py-2.5 text-sm text-muted">
          This trip is closed. An admin must reopen it before it can be edited.
        </div>
      )}

      {/* provenance banner */}
      {row.takenAt && (
        <div className="rounded-lg border border-line bg-canvas-alt px-4 py-3 text-sm text-muted">
          Taken from {sourceLabel(row.source)} order{' '}
          {sourceHref ? <Link to={sourceHref} className="text-brand hover:underline">{row.sourceRef}</Link> : row.sourceRef}
          {' '}on {new Date(row.takenAt).toLocaleString()}. This trip is now independent — it no longer updates from its source.
        </div>
      )}

      {/* key figures */}
      <div className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line sm:grid-cols-3 lg:grid-cols-6">
        <KeyFigure label="Vehicles" value={String(row.vehicles.length)} sub={rollup.label} />
        <KeyFigure label="Gross weight" value={`${gross.toFixed(0)} kg`} sub="this trip's share" />
        <KeyFigure label="Actual freight" value={rs(row.actualFreight)} sub={rate != null ? `Rs. ${rate.toFixed(2)}/kg` : 'rate n/a'} />
        <KeyFigure label="Unpaid" value={rs(unpaid)}
          sub={totals?.count ? `${totals.count} invoice${totals.count === 1 ? '' : 's'}` : 'no invoices'}
          warn={!!unpaid && unpaid > 0} />
        <KeyFigure
          label="ETA to works" value={row.etaWorks || '—'}
          sub={delay === null ? 'no ETA' : delay <= 0 ? (delay === 0 ? 'due today' : `${-delay}d left`) : `${delay}d overdue`}
          warn={delay !== null && delay > 0}
        />
        <KeyFigure label="Execution" value={row.executionDate || '—'} sub={row.transporterName ?? '—'} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Movement">
          <Row label="Execution date" value={row.executionDate} />
          <Row label="Transporter" value={row.transporterName} />
          <Row label="Shifting type" value={row.shiftingType} />
          <Row label="Dispatch note date" value={row.dispatchNoteDate} />
          <Row label="ETA to works" value={row.etaWorks} />
          <Row label="Transit days"
            value={row.transitDays != null ? `${row.transitDays} days` : undefined} />
          <div className="pt-2">
            <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-muted">Items</div>
            {/* A JOB CARRIES BOTH, and this used to show only one. What
                comes off a logistics order is its PACKAGES, totalled from
                their contents; cargo no order covers is typed on the job and
                has nowhere else to be recorded. Choosing between them hid
                the typed items on every job that also had packages. */}
            {carried.length === 0 && (row.items?.length ?? 0) === 0
              && fromImports.length === 0 && (
              <div className="text-sm text-muted">
                {row.sources && row.sources.length > 0
                  ? 'No packages assigned to a vehicle yet, and no other items entered.'
                  : row.itemDetails || 'No items entered.'}
              </div>
            )}

            {/* WHAT THE IMPORT CONSIGNMENTS HANDED OVER. Its own block, for
                the same reason the vehicle step gives it its own table: a
                line imports recorded and a line somebody typed here are not
                the same kind of fact, and the weight shown is whatever
                imports weighed — blank where it weighed nothing. */}
            {fromImports.length > 0 && (
              <ul className="flex flex-col gap-1">
                {fromImports.map((it) => (
                  <li key={it.id} className="flex flex-wrap items-baseline gap-x-2 text-sm">
                    <span className="font-medium">{it.itemDetails}</span>
                    <span className="text-xs tabular-nums text-muted">
                      {it.quantity ?? '—'}{it.uom ? ` ${it.uom}` : ''}
                    </span>
                    {it.grossWeight != null && (
                      <span className="text-xs tabular-nums text-muted">· {it.grossWeight} kg</span>
                    )}
                  </li>
                ))}
                <li className="pt-0.5 text-[10.5px] text-muted">
                  From the import consignments this trip took.
                </li>
              </ul>
            )}

            {carried.length > 0 && (
              <ul className="flex flex-col gap-1">
                {carried.map((it) => (
                  <li key={it.itemName} className="flex flex-wrap items-baseline gap-x-2 text-sm">
                    <span className="font-medium">{it.itemName}</span>
                    <span className="text-xs tabular-nums text-muted">{it.quantity ?? '—'}</span>
                  </li>
                ))}
                <li className="pt-0.5 text-[10.5px] text-muted">
                  From the packages assigned to this trip's vehicles.
                </li>
              </ul>
            )}

            {(row.items?.length ?? 0) > 0 && (
              <ul className={`flex flex-col gap-1 ${carried.length > 0 || fromImports.length > 0 ? 'mt-2 border-t border-line pt-2' : ''}`}>
                {row.items!.map((it, i) => (
                  <li key={i} className="flex flex-wrap items-baseline gap-x-2 text-sm">
                    <span className="font-medium">{it.itemDetails || <span className="italic text-muted">Unnamed item</span>}</span>
                    {(it.quantity != null || it.uom) && (
                      <span className="text-xs text-muted tabular-nums">
                        {it.quantity ?? '—'}{it.uom ? ` ${it.uom}` : ''}
                      </span>
                    )}
                  </li>
                ))}
                {(carried.length > 0 || fromImports.length > 0) && (
                  <li className="pt-0.5 text-[10.5px] text-muted">
                    Other items on this run — entered on the job itself.
                  </li>
                )}
              </ul>
            )}
          </div>
        </Section>

        <Section title="Freight & Payment">
          <Row label="Quoted freight" value={rs(row.quotedFreight)} />
          <Row label="Actual freight" value={rs(row.actualFreight)} />
          <Row label="Savings vs. quote" value={savings != null ? rs(savings) : undefined} />
          <Row label="Rate per kg" value={rate != null ? `Rs. ${rate.toFixed(2)}` : undefined} />
          <Row label="Payment term" value={row.paymentTerm} />
          <Row label="Invoiced" value={totals ? rs(totals.invoiced) : undefined} />
          {/* Freight nobody has billed for yet. Blank rather than 0 when the
              trip has no freight figure: "nothing left to bill" and "we do
              not know what it cost" are different answers. */}
          <Row label="Not invoiced" value={notInvoiced != null ? rs(notInvoiced) : undefined} />
          <Row label="Unpaid" value={unpaid != null ? rs(unpaid) : undefined} />
          <Row label="Detention" value={row.detention != null && row.detention > 0 ? rs(row.detention) : undefined} />
          {/* The billing paperwork chain. Each prints what is STORED, not a
              tick: the sheet holds answers like "Arranged By HUB" that a
              boolean would misreport as not done. "Pending" is shown for a
              blank rather than stored — nothing writes that word. */}
          <Row label="Bilty received" value={row.billBuiltyStatus ?? 'Pending'} />
          <Row label="Ledger entry" value={row.ledgerEntryStatus ?? 'Pending'} />
          <Row label="Bill cleared" value={row.billClearanceStatus ?? 'Pending'} />
        </Section>
      </div>

      {/* THE TRANSPORTER'S BILLS. Empty on every trip loaded from the sheet,
          and the note says why rather than leaving a blank panel: the
          movement sheets carry no column that identifies which trip a
          ledger bill belongs to, so those bills stay in the ledger and
          cannot be shown here. Invoices entered through the app appear
          normally. */}
      <Section title={`Invoices (${row.invoices?.length ?? 0})`}
        rightNote={totals && totals.count > 0
          ? `${rs(totals.invoiced)} invoiced · ${rs(totals.unpaid)} unpaid`
          : undefined}>
        {(row.invoices?.length ?? 0) === 0 ? (
          <p className="px-1 py-3 text-sm text-muted">
            No invoices recorded against this trip. Trips loaded from the
            Master Transportation sheet will always show none — the
            transporter ledger has no column identifying which trip a bill
            belongs to, so those bills are held in the ledger and counted in
            the KPI rather than attached here.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-muted">
                <tr className="border-b border-line">
                  <th className="py-1 pr-3">Invoice #</th>
                  <th className="py-1 pr-3">Vehicles</th>
                  <th className="py-1 pr-3">Generated</th>
                  <th className="py-1 pr-3">Submitted</th>
                  <th className="py-1 pr-3">Paid on</th>
                  <th className="py-1 pr-3">Payment by</th>
                  <th className="py-1 pr-3 text-right">Amount</th>
                  <th className="py-1 pr-3">Status</th>
                </tr>
              </thead>
              <tbody>
                {(row.invoices ?? []).map((i) => {
                  const trucks = (i.vehicle_ids ?? [])
                    .map((vid) => row.vehicles.find((v) => v.id === vid)?.vehicleNumber)
                    .filter(Boolean)
                  return (
                    <tr key={i.id} className="border-b border-line/60">
                      <td className="py-1.5 pr-3 font-medium text-ink">{i.invoice_no || '—'}</td>
                      {/* Named, not counted: which truck a bill covers is the
                          thing a reader is checking. */}
                      <td className="py-1.5 pr-3">{trucks.length ? trucks.join(', ') : '—'}</td>
                      <td className="py-1.5 pr-3">{i.bill_generation_date || '—'}</td>
                      <td className="py-1.5 pr-3">{i.bill_submission || '—'}</td>
                      <td className="py-1.5 pr-3">{i.payment_date || '—'}</td>
                      <td className="py-1.5 pr-3">{i.payment_by || '—'}</td>
                      <td className="py-1.5 pr-3 text-right tabular-nums">{rs(i.amount == null ? null : Number(i.amount))}</td>
                      <td className="py-1.5 pr-3">
                        <span className={i.payment_status === 'Un-Paid'
                          ? 'text-[var(--color-risk)]'
                          : i.payment_status === 'Paid' ? 'text-[var(--color-healthy)]' : 'text-muted'}>
                          {i.payment_status || 'Not recorded'}
                        </span>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <Section title={`Vehicles (${row.vehicles.length}) · ${rollup.label}`} rightNote={`Gross ${gross.toFixed(2)} kg from this trip`}>
        {row.vehicles.length === 0 ? (
          <p className="text-sm text-muted">No vehicles assigned yet.</p>
        ) : (
          <div className="overflow-x-auto [scrollbar-width:auto]">
            <table className="w-full min-w-[720px] text-left text-xs">
              <thead className="text-muted">
                <tr>
                  <th className="py-1 pr-3">#</th>
                  <th className="py-1 pr-3">Vehicle</th>
                  <th className="py-1 pr-3">Type</th>
                  <th className="py-1 pr-3">Packages (this trip)</th>
                  <th className="py-1 pr-3">Gross from this trip (kg)</th>
                  <th className="py-1 pr-3">Driver</th>
                  {row.movementType === 'Inbound' && <th className="py-1 pr-3">Container</th>}
                  <th className="py-1 pr-3">Tracking</th>
                </tr>
              </thead>
              <tbody className="text-ink">
                {row.vehicles.map((v, i) => {
                  const load = vehicleJobLoad(v, row.takenSnapshot)
                  return (
                  <tr key={i} className="border-t border-line">
                    <td className="py-1 pr-3">{i + 1}</td>
                    <td className="py-1 pr-3">{v.vehicleNumber || '—'}</td>
                    <td className="py-1 pr-3">{v.vehicleType || '—'}</td>
                    <td className="py-1 pr-3 tabular-nums">{load.packages ?? '—'}</td>
                    <td className="py-1 pr-3 tabular-nums">{load.grossWeight ?? '—'}</td>
                    <td className="py-1 pr-3">{v.driverPhone || '—'}</td>
                    {/* EVERY container on the truck, not just the first.
                        The singular columns mirror containers[0], so reading
                        them showed one of three with no sign the others
                        existed. */}
                    {row.movementType === 'Inbound' && (
                      <td className="py-1 pr-3">
                        {v.containers && v.containers.length > 0
                          ? v.containers
                              .map((c) => `${c.containerNo || '?'} (${c.containerType || '?'})`)
                              .join(', ')
                          : '—'}
                      </td>
                    )}
                    <td className="py-1 pr-3">
                      {v.trackingStatus ? <StatusBadge label={v.trackingStatus} /> : <span className="text-muted">—</span>}
                    </td>
                  </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      {/* Generated server-side (build_system_remarks) — never stored, never
          editable. Always shown, unlike the user Remarks section below, to
          match ImportsStatusDetail's system-remarks block. */}
      <Section title="System Remarks">
        <div className="rounded-lg border border-line bg-canvas-alt px-3 py-2.5 text-[13px] leading-relaxed text-ink/80">
          {row.systemRemarks || 'No system-generated history yet.'}
        </div>
      </Section>

      {row.remarks && (
        <Section title="Remarks">
          <p className="text-sm leading-relaxed text-ink/80">{row.remarks}</p>
        </Section>
      )}

      <ConfirmDialog
        open={confirmReopen}
        title="Reopen this trip?"
        description={
          <>
            <span className="font-medium text-ink">{row.systemId}</span> is closed. Reopening makes it editable
            again until it is submitted with every vehicle delivered once more.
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

function KeyFigure({ label, value, sub, warn }: { label: string; value: string; sub?: string; warn?: boolean }) {
  return (
    <div className={`bg-surface px-3.5 py-2.5 ${warn ? 'bg-[var(--color-watch-bg)]' : ''}`}>
      <div className={`text-[10px] font-semibold uppercase tracking-wide ${warn ? 'text-[var(--color-watch)]' : 'text-muted'}`}>{label}</div>
      <div className="mt-0.5 truncate text-[15px] font-semibold tabular-nums">{value}</div>
      {sub && <div className="mt-0.5 truncate text-[10.5px] text-muted">{sub}</div>}
    </div>
  )
}

function Section({ title, children, rightNote }: { title: string; children: React.ReactNode; rightNote?: string }) {
  return (
    <section className="rounded-xl border border-line bg-surface">
      <div className="flex items-center justify-between gap-2 border-b border-line px-4 py-2.5">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">{title}</h3>
        {rightNote && <span className="text-xs text-muted">{rightNote}</span>}
      </div>
      <div className="p-4">{children}</div>
    </section>
  )
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-4 border-b border-line py-1.5 text-sm last:border-b-0">
      <span className="text-muted">{label}</span>
      <span className="text-right text-ink">{value ?? '—'}</span>
    </div>
  )
}
