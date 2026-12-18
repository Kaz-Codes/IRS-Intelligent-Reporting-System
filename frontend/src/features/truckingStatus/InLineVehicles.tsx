import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Package, Phone, Container } from 'lucide-react'
import {
  getAvailableVehicles, IN_LINE_STATUSES, type ApiAvailableVehicle,
} from '@/lib/api/trucking'

const STATUS_TONE: Record<string, string> = {
  'Going to load': 'border-line bg-canvas-alt text-muted',
  'Loading': 'border-[var(--color-watch)]/30 bg-[var(--color-watch-bg)] text-[var(--color-watch)]',
  'On road': 'border-brand/30 bg-brand-soft text-brand',
}

function num(value: number | null | undefined, suffix = '') {
  return value == null ? '—' : `${value.toLocaleString()}${suffix}`
}

function TruckCard({ v }: { v: ApiAvailableVehicle }) {
  const lines = v.jobs.flatMap((j) => j.lines.map((l) => ({ ...l, job: j })))

  const loadedWithoutBreakdown =
    lines.length === 0 && (v.no_of_packages ? v.no_of_packages > 0 : v.gross_weight != null)

  return (
    <div className="flex flex-col">
      {/* The body: cab on the left, cargo box on the right. */}
      <div className="flex items-stretch gap-1">
        <div className="flex w-16 shrink-0 flex-col justify-between rounded-l-lg border border-r-0 border-line bg-canvas-alt px-2 py-2">
          <span className="text-[10px] uppercase tracking-wide text-muted">Cab</span>
          <span className="truncate text-[11px] text-ink" title={v.driver_phone ?? undefined}>
            {v.driver_phone ? <Phone size={10} className="mb-0.5 inline" /> : null}
            {v.driver_phone ?? '—'}
          </span>
        </div>

        <div className="flex-1 rounded-r-lg border border-line bg-surface">
          <div className="flex flex-wrap items-center gap-2 border-b border-line px-3 py-2">
            {/* This read `Vehicle ${v.id}` — the DATABASE id, printed in
                the same shape as the list's positional `Vehicle 2`, so one
                truck could read "Vehicle 42" here and "Vehicle 3" there and
                neither number was a vehicle number. Imports records the
                same rule: never derive a display number from an id. */}
            <span className="text-sm font-semibold text-ink">
              {v.vehicle_number || <span className="text-muted">No vehicle number</span>}
            </span>
            <span className="text-xs text-muted">{v.vehicle_type || '—'}</span>
            <span className={`ml-auto rounded-full border px-2 py-0.5 text-[10.5px] ${
              STATUS_TONE[v.tracking_status ?? ''] ?? 'border-line bg-canvas-alt text-muted'}`}>
              {v.tracking_status ?? '—'}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-x-3 gap-y-1 px-3 py-2 sm:grid-cols-4">
            <Figure label="Packages" value={num(v.no_of_packages)} />
            <Figure label="Gross" value={num(v.gross_weight, ' kg')} />
            <Figure label="Trips" value={String(v.jobs.length)} />
            <Figure
              label="Container"
              value={v.container_no || (v.container_type ?? '—')}
              icon={v.container_no ? <Container size={10} /> : undefined}
            />
          </div>

          {/* WHAT IS ACTUALLY ON THE TRUCK — packages where the job came from
              logistics, its item lines otherwise. Grouped by job, because one
              truck can be carrying several and which box belongs to which
              matters when it is unloaded. */}
          <div className="border-t border-line px-3 py-2">
            {v.jobs.length === 0 && (
              <p className="text-xs text-muted">Not carrying anything yet.</p>
            )}

            {v.jobs.map((j) => (
              <div key={j.consignment_id} className="mb-1.5 last:mb-0">
                <div className="flex flex-wrap items-baseline gap-2">
                  <Link
                    to={`/trucking/${j.consignment_id}`}
                    className="text-xs font-medium text-brand underline-offset-2 hover:underline"
                  >
                    {j.reference_no || `Job ${j.consignment_id}`}
                  </Link>
                  <span className="text-[10.5px] text-muted">{j.movement_type ?? '—'}</span>
                  {j.packages > 0 && (
                    <span className="text-[10.5px] text-muted">
                      <Package size={9} className="mb-0.5 inline" /> {j.packages}
                    </span>
                  )}
                </div>

                {j.lines.length > 0 && (
                  <ul className="mt-0.5 flex flex-col gap-0.5 pl-3">
                    {j.lines.map((l, i) => (
                      <li key={i} className="flex flex-wrap items-baseline gap-x-2 text-[11px]">
                        <span className="text-ink">{l.label || '—'}</span>
                        {l.details && <span className="text-muted">{l.details}</span>}
                        {/* An item line can carry both now — 20 Pcs at
                            300 kg — and the weight alone does not say how
                            many went on. A package has only its weight. */}
                        <span className="ml-auto tabular-nums text-muted">
                          {[l.quantity != null ? `${l.quantity}` : null,
                            l.gross_weight != null ? `${l.gross_weight} kg` : null]
                            .filter(Boolean).join(' · ')}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            ))}

            {v.jobs.length > 0 && lines.length === 0 && (
              <p className="text-[10.5px] text-muted">
                {loadedWithoutBreakdown
                  ? 'Loaded from the shipping sheet, which recorded the truck’s totals but not which packages made them up.'
                  : 'No packages assigned to this truck yet.'}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Wheels. */}
      <div className="mx-6 flex justify-between px-4">
        <span className="h-1.5 w-6 rounded-b-full bg-line" />
        <span className="h-1.5 w-6 rounded-b-full bg-line" />
        <span className="h-1.5 w-6 rounded-b-full bg-line" />
      </div>
    </div>
  )
}

function Figure({ label, value, icon }: { label: string; value: string; icon?: React.ReactNode }) {
  return (
    <div className="flex flex-col">
      <span className="text-[10px] uppercase tracking-wide text-muted">{label}</span>
      <span className="truncate text-xs tabular-nums text-ink" title={value}>
        {icon} {value}
      </span>
    </div>
  )
}

export function InLineVehicles() {
  const [rows, setRows] = useState<ApiAvailableVehicle[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    getAvailableVehicles(null, IN_LINE_STATUSES)
      .then((r) => { if (!cancelled) setRows(r) })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof Error ? e.message : 'Could not load vehicles')
      })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [])

  return (
    <section className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">Vehicles in line</h3>
        <span className="text-xs text-muted">
          Going to load, loading or on road · a truck leaves this list once delivered
        </span>
      </div>

      {loading && <p className="text-xs text-muted">Loading vehicles…</p>}
      {error && <p className="text-xs text-risk">{error}</p>}

      {!loading && !error && rows.length === 0 && (
        <p className="text-xs text-muted">
          No vehicle is out at the moment. A truck appears here from the time it is
          assigned until it is delivered.
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {rows.map((v) => <TruckCard key={v.id} v={v} />)}
      </div>
    </section>
  )
}
