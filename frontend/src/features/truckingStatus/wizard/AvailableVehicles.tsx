import { useEffect, useMemo, useState } from 'react'
import { ChevronDown, ChevronRight, Truck } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { getAvailableVehicles, type ApiAvailableVehicle } from '@/lib/api/trucking'
import {
  assignedPackageIds,
  hasPackageLines,
  type TakenSourceSnapshot,
  type Vehicle,
  type VehiclePackageRef,
} from '../schema'

function fmt(value: number | null | undefined, suffix = '') {
  return value == null ? '—' : `${value}${suffix}`
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="text-[10.5px] text-muted">{label}</span>
      <span className="text-xs tabular-nums text-ink">{value}</span>
    </div>
  )
}

export function AvailableVehicles({
  jobId, snapshot, vehicles, onAttach,
}: {
  jobId: number | null
  snapshot: TakenSourceSnapshot[] | undefined
  vehicles: Vehicle[]
  onAttach: (vehicle: ApiAvailableVehicle, refs: VehiclePackageRef[]) => void
}) {
  const [rows, setRows] = useState<ApiAvailableVehicle[]>([])
  const [open, setOpen] = useState<number | null>(null)
  const [picked, setPicked] = useState<Record<number, string[]>>({})
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    getAvailableVehicles(jobId)
      .then((r) => { if (!cancelled) setRows(r) })
      .catch(() => { if (!cancelled) setRows([]) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [jobId])

  const unassigned = useMemo(() => {
    const taken = assignedPackageIds(vehicles)
    return (snapshot ?? []).filter((p) => p.sourcePackageId && !taken.has(p.sourcePackageId))
  }, [snapshot, vehicles])

  const loadable = unassigned.filter((p) => p.grossWeight != null)
  const unweighed = unassigned.filter((p) => p.grossWeight == null)

  if (loading) {
    return <p className="text-xs text-muted">Looking for available vehicles…</p>
  }

  if (rows.length === 0) {
    return (
      <p className="text-xs text-muted">
        No vehicle is currently available. A truck appears here only while it is still
        going to load or loading — once delivered it returns to the transporter and is
        added again as a new vehicle.
      </p>
    )
  }

  function toggle(vehicleId: number, packageId: string, checked: boolean) {
    setPicked((prev) => {
      const current = prev[vehicleId] ?? []
      return {
        ...prev,
        [vehicleId]: checked
          ? [...current, packageId]
          : current.filter((p) => p !== packageId),
      }
    })
  }

  return (
    <div className="flex flex-col gap-2">
      {rows.map((v) => {
        const expanded = open === v.id
        const chosen = picked[v.id] ?? []
        return (
          <div key={v.id} className="rounded-lg border border-line">
            <button
              type="button"
              onClick={() => setOpen(expanded ? null : v.id)}
              aria-expanded={expanded}
              className="flex w-full items-center gap-2 px-3 py-2 text-left"
            >
              {expanded ? <ChevronDown size={14} className="text-muted" />
                        : <ChevronRight size={14} className="text-muted" />}
              <Truck size={14} className="text-muted" />
              {/* Never the database id dressed up as a name — see
                  InLineVehicles. An unnamed truck is still pickable; it is
                  told apart by its type, status and what it is carrying. */}
              <span className="text-sm font-medium text-ink">
                {v.vehicle_number || <span className="text-muted">No vehicle number</span>}
              </span>
              <span className="text-xs text-muted">{v.vehicle_type || '—'}</span>
              <span className="ml-auto text-xs text-muted">
                {v.tracking_status} · carrying {v.jobs.length} {v.jobs.length === 1 ? 'trip' : 'trips'}
                {v.gross_weight != null && ` · ${v.gross_weight} kg`}
              </span>
            </button>

            {expanded && (
              <div className="border-t border-line px-3 py-3">
                {/* Read-only: this truck belongs to its own hire, and to the
                    jobs already on it. */}
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <Field label="Driver phone" value={v.driver_phone || '—'} />
                  <Field label="Tracking" value={v.tracking_status || '—'} />
                  <Field label="Packages on board" value={fmt(v.no_of_packages)} />
                  <Field label="Gross weight" value={fmt(v.gross_weight, ' kg')} />
                  <Field label="Quoted freight" value={fmt(v.quoted_freight)} />
                  <Field label="Actual freight" value={fmt(v.actual_freight)} />
                  <Field label="Container" value={v.container_no || '—'} />
                </div>

                {v.jobs.length > 0 && (
                  <p className="mt-2 text-[10.5px] text-muted">
                    Already carrying: {v.jobs.map((j) =>
                      `${j.reference_no || `Job ${j.consignment_id}`} (${j.packages} pkg)`).join(', ')}
                  </p>
                )}

                <div className="mt-3 rounded-lg border border-dashed border-line bg-canvas-alt/40 p-3">
                  <Label>Packages of this trip to put on it</Label>

                  {loadable.length === 0 && unweighed.length === 0 && (
                    <p className="mt-1.5 text-xs text-muted">
                      {hasPackageLines(snapshot)
                        ? 'Every package of this trip is already on a vehicle.'
                        : 'This trip has no packing list. Add the truck, then record '
                          + 'what it carries on the vehicle itself.'}
                    </p>
                  )}

                  <div className="mt-1.5 flex flex-col gap-1.5">
                    {loadable.map((p) => (
                      <label key={p.sourcePackageId} className="flex items-center gap-2 text-xs text-ink">
                        <input
                          type="checkbox"
                          checked={chosen.includes(p.sourcePackageId!)}
                          onChange={(e) => toggle(v.id, p.sourcePackageId!, e.target.checked)}
                        />
                        <span className="font-medium">{p.label}</span>
                        {p.itemDetails && <span className="text-muted">— {p.itemDetails}</span>}
                        <span className="ml-auto tabular-nums text-muted">
                          {p.netWeight ?? '—'} / {p.grossWeight} kg
                        </span>
                      </label>
                    ))}
                  </div>

                  {unweighed.length > 0 && (
                    <p className="mt-2 text-[10.5px] text-[var(--color-watch)]">
                      {unweighed.length} package{unweighed.length === 1 ? '' : 's'} cannot be
                      loaded yet — no gross weight recorded in logistics, and the freight
                      split and the rate per kg both divide by it.
                    </p>
                  )}

                  <div className="mt-3 flex items-center gap-2">
                    {/* NOT GATED ON PICKING PACKAGES. This was
                        `disabled={chosen.length === 0}`, which made the
                        package checklist the ONLY way onto a truck — so a
                        job with no packing list could never borrow a
                        vehicle at all. That is every manually entered job,
                        every inbound job carrying import ITEMS, and any job
                        whose packages are already placed.

                        The gate was not buying anything either: each
                        vehicle card carries its own package checklist, so
                        what rides the truck is editable immediately after
                        attaching. Picking here is a shortcut, not the
                        contract. */}
                    <Button
                      type="button"
                      variant="outline"
                      onClick={() => {
                        onAttach(v, chosen.map((packageId) => ({ packageId })))
                        setPicked((prev) => ({ ...prev, [v.id]: [] }))
                        setOpen(null)
                      }}
                    >
                      Add to this trip
                    </Button>
                    <span className="text-[10.5px] text-muted">
                      {loadable.length === 0
                        ? 'Packages can be assigned on the vehicle itself.'
                        : `${chosen.length} package${chosen.length === 1 ? '' : 's'} selected`}
                    </span>
                  </div>
                </div>
              </div>
            )}
          </div>
        )
      })}
    </div>
  )
}
