import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import { useFieldArray, useFormContext, useWatch } from 'react-hook-form'
import { Plus, Trash2 } from 'lucide-react'
import { Label } from '@/components/ui/label'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import {
  getOpenRequests, type ApiSnapshotLine, type ApiAvailableVehicle,
} from '@/lib/api/trucking'
import { AvailableVehicles } from '../AvailableVehicles'
import {
  CONTAINER_TYPES,
  VEHICLE_TRACKING_STATUSES,
  emptyVehicle,
  usesContainers,
  vehicleTotalLoad,
  assignedPackageIds,
  derivedVehicleLoad,
  hasPackageLines,
  itemAllocationTotals,
  importItems,
  vehicleDerivesLoad,
  type TruckingDraft,
  type Vehicle,
  type VehiclePackageRef,
  type VehicleItemAllocation,
  type VehicleContainer,
  type AllocatableItem,
  type TakenSourceSnapshot,
  VEHICLE_TYPES,
} from '../../schema'

const selectClass =
  'flex h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink ' +
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50'


function PackageAllocation({
  vehicleIndex, vehicles, setValue,
}: {
  vehicleIndex: number
  vehicles: Vehicle[]
  setValue: (name: `vehicles.${number}.packageRefs`, value: VehiclePackageRef[], opts?: { shouldDirty?: boolean }) => void
}) {
  const { control } = useFormContext<TruckingDraft>()
  const takenSnapshot = useWatch({ control, name: 'takenSnapshot' }) ?? []
  const allPackages = takenSnapshot.filter((s) => s.sourcePackageId)
  if (allPackages.length === 0) return null

  const thisVehicle = vehicles[vehicleIndex]
  const refs = thisVehicle?.packageRefs ?? []

  const assignedElsewhere = assignedPackageIds(vehicles.filter((_, i) => i !== vehicleIndex))
  const packageSnapshots = allPackages.filter((p) => !assignedElsewhere.has(p.sourcePackageId!))
  const takenCount = allPackages.length - packageSnapshots.length

  function toggle(packageId: string, checked: boolean) {
    const next = checked
      ? [...refs, { packageId }]
      : refs.filter((r) => r.packageId !== packageId)
    setValue(`vehicles.${vehicleIndex}.packageRefs`, next, { shouldDirty: true })
  }

  return (
    <div className="mt-3 rounded-lg border border-line bg-canvas-alt/40 p-3 sm:col-span-2 lg:col-span-3">
      <Label>Packages on this vehicle</Label>
      <div className="mt-1.5 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-muted">
            <tr>
              <th className="py-1 pr-3"></th>
              <th className="py-1 pr-3">Package</th>
              <th className="py-1 pr-3">Contents</th>
              <th className="py-1 pr-3">Net (kg)</th>
              <th className="py-1 pr-3">Gross (kg)</th>
              <th className="py-1 pr-3">L×W×H (in)</th>
            </tr>
          </thead>
          <tbody className="text-ink">
            {packageSnapshots.map((p) => {
              const checked = refs.some((r) => r.packageId === p.sourcePackageId)
              const id = `pkg-${vehicleIndex}-${p.sourcePackageId}`
              const dims = [p.length, p.width, p.height].every((d) => d != null)
                ? `${p.length}×${p.width}×${p.height}`
                : '—'
              return (
                <tr key={p.sourcePackageId} className="border-t border-line/60">
                  <td className="py-1 pr-3">
                    <input
                      id={id}
                      type="checkbox"
                      checked={checked}
                      onChange={(e) => toggle(p.sourcePackageId!, e.target.checked)}
                    />
                  </td>
                  <td className="py-1 pr-3 font-medium">
                    <label htmlFor={id}>{p.label}</label>
                  </td>
                  <td className="py-1 pr-3">{p.itemDetails ?? '—'}</td>
                  <td className="py-1 pr-3 tabular-nums">{p.netWeight ?? '—'}</td>
                  <td className="py-1 pr-3 tabular-nums">{p.grossWeight ?? '—'}</td>
                  <td className="py-1 pr-3 tabular-nums">{dims}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {/* Why the list is shorter than the trip's package count — otherwise a
          vehicle showing nothing looks like data that failed to load. */}
      {takenCount > 0 && (
        <p className="mt-2 text-[10.5px] text-muted">
          {packageSnapshots.length === 0
            ? 'Every package of this trip is already on another vehicle.'
            : `${takenCount} package${takenCount === 1 ? '' : 's'} not shown — already on another vehicle.`}
        </p>
      )}
    </div>
  )
}

function ImportWeightReference({ source, sourceRef }: { source?: string; sourceRef?: string }) {
  const [lines, setLines] = useState<ApiSnapshotLine[]>([])

  useEffect(() => {
    let cancelled = false
    if (source !== 'from-import-fob' || !sourceRef) {
      setLines([])
      return
    }
    getOpenRequests()
      .then((rows) => {
        if (cancelled) return
        const match = rows.find((r) => r.source === source && r.source_ref === sourceRef)
        setLines(match?.snapshot ?? [])
      })
      .catch(() => { if (!cancelled) setLines([]) })
    return () => { cancelled = true }
  }, [source, sourceRef])

  const withDims = lines.filter((l) =>
    l.net_weight != null || l.gross_weight != null || l.length != null || l.width != null || l.height != null)
  if (withDims.length === 0) return null

  return (
    <div className="rounded-lg border border-line bg-canvas-alt/40 p-3">
      <p className="mb-2 text-xs font-semibold text-muted">
        From imports — reference only, not written onto any vehicle
      </p>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-muted">
            <tr>
              <th className="py-1 pr-3">Item</th>
              <th className="py-1 pr-3">Net wt (kg)</th>
              <th className="py-1 pr-3">Gross wt (kg)</th>
              <th className="py-1 pr-3">L (cm)</th>
              <th className="py-1 pr-3">W (cm)</th>
              <th className="py-1 pr-3">H (cm)</th>
            </tr>
          </thead>
          <tbody className="text-ink">
            {withDims.map((l, i) => (
              <tr key={i} className="border-t border-line/60">
                <td className="py-1 pr-3 font-medium">{l.label}</td>
                <td className="py-1 pr-3 tabular-nums">{l.net_weight ?? '—'}</td>
                <td className="py-1 pr-3 tabular-nums">{l.gross_weight ?? '—'}</td>
                <td className="py-1 pr-3 tabular-nums">{l.length ?? '—'}</td>
                <td className="py-1 pr-3 tabular-nums">{l.width ?? '—'}</td>
                <td className="py-1 pr-3 tabular-nums">{l.height ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}


function Containers({
  vehicleIndex, vehicles, setValue,
}: {
  vehicleIndex: number
  vehicles: Vehicle[]
  setValue: (
    name: `vehicles.${number}.containers`,
    value: VehicleContainer[],
    opts?: { shouldDirty?: boolean },
  ) => void
}) {
  const rows = vehicles[vehicleIndex]?.containers ?? []

  function write(next: VehicleContainer[]) {
    setValue(`vehicles.${vehicleIndex}.containers`, next, { shouldDirty: true })
  }

  function set(index: number, field: keyof VehicleContainer, value: string) {
    write(rows.map((r, n) => (n === index ? { ...r, [field]: value } : r)))
  }

  return (
    <div className="flex flex-col gap-1.5 sm:col-span-2 lg:col-span-3">
      <div className="flex items-center justify-between">
        <Label>Containers on this vehicle</Label>
        <Button type="button" variant="outline" onClick={() => write([...rows, {}])}>
          <Plus size={14} /> Add container
        </Button>
      </div>

      {rows.length === 0 && (
        <p className="rounded-lg border border-dashed border-line bg-canvas-alt/40 px-3 py-2 text-xs text-muted">
          No containers on this vehicle yet. An import FOB job needs at least one to be
          submitted.
        </p>
      )}

      {rows.map((row, n) => (
        <div key={n} className="flex flex-wrap items-end gap-2">
          <div className="flex min-w-[12rem] flex-1 flex-col gap-1.5">
            <Label htmlFor={`vehicles.${vehicleIndex}.containers.${n}.containerNo`}>
              Container No.
            </Label>
            <Input
              id={`vehicles.${vehicleIndex}.containers.${n}.containerNo`}
              value={row.containerNo ?? ''}
              onChange={(e) => set(n, 'containerNo', e.target.value)}
            />
          </div>
          <div className="flex min-w-[10rem] flex-1 flex-col gap-1.5">
            <Label htmlFor={`vehicles.${vehicleIndex}.containers.${n}.containerType`}>
              Container Type
            </Label>
            <select
              id={`vehicles.${vehicleIndex}.containers.${n}.containerType`}
              className={selectClass}
              value={row.containerType ?? ''}
              onChange={(e) => set(n, 'containerType', e.target.value)}
            >
              <option value="">Select…</option>
              {CONTAINER_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
          <Button
            type="button"
            variant="ghost"
            onClick={() => write(rows.filter((_, m) => m !== n))}
            aria-label={`Remove container ${n + 1} from vehicle ${vehicleIndex + 1}`}
          >
            <Trash2 size={16} />
          </Button>
        </div>
      ))}
    </div>
  )
}

function ItemAllocation({
  title, note, showImportGross, rows, allItems, vehicleIndex, vehicles, setValue,
}: {

  title: string
  note?: string

  showImportGross?: boolean
  rows: AllocatableItem[]

  allItems: AllocatableItem[]
  vehicleIndex: number
  vehicles: Vehicle[]
  setValue: (
    name: `vehicles.${number}.itemAllocations`,
    value: VehicleItemAllocation[],
    opts?: { shouldDirty?: boolean },
  ) => void
}) {
  const named = rows.filter((it) => (it.itemDetails ?? '').trim() || it.quantity != null)
  if (named.length === 0) return null

  const mine = vehicles[vehicleIndex]?.itemAllocations ?? []
  const totals = itemAllocationTotals(allItems, vehicles)

  function set(itemId: string, field: 'quantity' | 'weight', raw: string) {
    const value = raw.trim() === '' ? undefined : Number(raw)
    const existing = mine.find((a) => a.itemId === itemId)
    const updated: VehicleItemAllocation = { ...(existing ?? { itemId }), [field]: value }

    const next = updated.quantity == null && updated.weight == null
      ? mine.filter((a) => a.itemId !== itemId)
      : [...mine.filter((a) => a.itemId !== itemId), updated]

    setValue(`vehicles.${vehicleIndex}.itemAllocations`, next, { shouldDirty: true })
  }

  const numberInput =
    'h-8 w-24 rounded border border-line bg-surface px-2 text-xs tabular-nums text-ink ' +
    'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50'

  return (
    <div className="mt-3 rounded-lg border border-line bg-canvas-alt/40 p-3 sm:col-span-2 lg:col-span-3">
      <Label>{title}</Label>
      {note && <p className="mt-0.5 text-[10.5px] text-muted">{note}</p>}
      <div className="mt-1.5 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="text-muted">
            <tr>
              <th className="py-1 pr-3">Item</th>
              <th className="py-1 pr-3">Total on trip</th>
              <th className="py-1 pr-3">UoM</th>
              {showImportGross && <th className="py-1 pr-3">Gross from imports (kg)</th>}
              <th className="py-1 pr-3">Qty on this vehicle</th>
              <th className="py-1 pr-3">Weight on this vehicle (kg)</th>
              <th className="py-1 pr-3">Allocated (all vehicles)</th>
            </tr>
          </thead>
          <tbody className="text-ink">
            {named.map((it) => {
              const row = mine.find((a) => a.itemId === it.id)
              const t = totals.get(it.id)
              const byWeight = t?.byWeight ?? false
              return (
                <tr key={it.id} className="border-t border-line/60">
                  <td className="py-1 pr-3 font-medium">{it.itemDetails || '—'}</td>
                  <td className="py-1 pr-3 tabular-nums">{it.quantity ?? '—'}</td>
                  <td className="py-1 pr-3">{it.uom || '—'}</td>
                  {showImportGross && (
                    <td className="py-1 pr-3 tabular-nums">
                      {/* A BLANK HERE IS A FACT ABOUT THE DATA, and it is
                          the usual case today: no import line in the
                          database carries a gross weight yet. Saying so is
                          the difference between "nobody weighed this" and
                          "this weighs nothing". */}
                      {it.grossWeight != null ? it.grossWeight : (
                        <span className="text-[10.5px] text-muted">
                          not weighed in imports
                        </span>
                      )}
                    </td>
                  )}
                  <td className="py-1 pr-3">
                    {byWeight ? (
                      <span className="text-muted" title={`Measured in ${it.uom} — the weight column is its quantity`}>
                        by weight
                      </span>
                    ) : (
                      <input
                        type="number" min="0" step="any" className={numberInput}
                        aria-label={`Quantity of ${it.itemDetails || 'item'} on vehicle ${vehicleIndex + 1}`}
                        value={row?.quantity ?? ''}
                        onChange={(e) => set(it.id, 'quantity', e.target.value)}
                      />
                    )}
                  </td>
                  <td className="py-1 pr-3">
                    <input
                      type="number" min="0" step="any" className={numberInput}
                      aria-label={`Weight of ${it.itemDetails || 'item'} on vehicle ${vehicleIndex + 1} in kg`}
                      value={row?.weight ?? ''}
                      onChange={(e) => set(it.id, 'weight', e.target.value)}
                    />
                  </td>
                  <td className={`py-1 pr-3 tabular-nums ${t?.over ? 'text-[var(--color-late)]' : 'text-muted'}`}>
                    {t?.allocated ?? '—'}
                    {t?.total != null && <> of {t.total}{byWeight ? ' kg' : ''}</>}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {/* THE SERVER REFUSES THIS, it is not merely coloured. The old table
          turned an over-allocation red and saved it anyway; the save now
          422s (allocation.over_allocated_items), so this is the warning that
          explains the refusal before it happens rather than a rule of its
          own. */}
      {named.some((it) => totals.get(it.id)?.over) && (
        <p className="mt-2 text-[10.5px] text-[var(--color-late)]">
          More is loaded across the vehicles than the job carries. Reduce it somewhere — the
          save will be refused until it fits.
        </p>
      )}
    </div>
  )
}


function DerivedLoad({
  snapshot, refs, itemAllocations,
}: {
  snapshot?: TakenSourceSnapshot[]
  refs?: VehiclePackageRef[]
  itemAllocations?: VehicleItemAllocation[]
}) {
  const load = derivedVehicleLoad(snapshot, refs, itemAllocations)

  const figure = (value: number | undefined, basis: number) => (
    <>
      <span className="text-sm tabular-nums text-ink">{value ?? '—'}</span>
      {value != null && basis < load.count && (
        <span className="text-[10.5px] text-muted"> over {basis} of {load.count} packages</span>
      )}
    </>
  )

  return (
    <div className="flex flex-col gap-1.5 sm:col-span-2 lg:col-span-1">
      <Label>Load on this vehicle (from this trip)</Label>
      <div className="flex h-10 items-center gap-4 rounded-lg border border-dashed border-line bg-canvas-alt/40 px-3">
        <span className="text-sm tabular-nums text-ink">
          {load.count} <span className="text-xs text-muted">pkg</span>
        </span>
        <span className="text-xs text-muted">
          gross {figure(load.grossWeight, load.grossBasis)}
        </span>
      </div>
      <p className="text-[10.5px] text-muted">
        From the packages ticked below
        {load.itemWeight != null && <>, plus {load.itemWeight} kg of loose items</>}.
      </p>
    </div>
  )
}

export function Step2Vehicles() {
  const { register, control, setValue } = useFormContext<TruckingDraft>()
  const { fields, append, remove } = useFieldArray({ control, name: 'vehicles' })

  const source = useWatch({ control, name: 'source' })
  const sourceRef = useWatch({ control, name: 'sourceRef' })
  const movementType = useWatch({ control, name: 'movementType' })
  const showContainers = usesContainers(movementType)
  const isInbound = movementType === 'Inbound'

  const vehicles = useWatch({ control, name: 'vehicles' })

  const snapshot = useWatch({ control, name: 'takenSnapshot' })
  const packageWise = hasPackageLines(snapshot)
  const items = useWatch({ control, name: 'items' }) ?? []
  const fromImports = useMemo(() => importItems(snapshot), [snapshot])
  const allItems = useMemo(() => [...fromImports, ...items], [fromImports, items])

  const { id } = useParams()
  const jobId = id ? Number(id) : null

  const loads = (vehicles ?? []).map((v) => vehicleTotalLoad(v, snapshot, packageWise))
  const grossSum = loads.reduce((t, l) => t + (l.grossWeight ?? 0), 0)
  const importRefGross = (v?: Vehicle) =>
    (v?.importConsignmentRefs ?? []).reduce((s, r) => s + (r.grossWeight ?? 0), 0)
  const importRefTotal = (vehicles ?? []).reduce((s, v) => s + importRefGross(v), 0)
  const importRefCount = (vehicles ?? []).reduce((s, v) => s + (v?.importConsignmentRefs?.length ?? 0), 0)


  function attachExisting(v: ApiAvailableVehicle, refs: VehiclePackageRef[]) {
    append({
      id: `vehicle-${v.id}`,
      vehicleNumber: v.vehicle_number ?? '',
      vehicleType: v.vehicle_type ?? '',
      driverPhone: v.driver_phone ?? '',
      trackingStatus: (v.tracking_status ?? undefined) as Vehicle['trackingStatus'],
      containers: v.containers?.map((c) => ({
        containerNo: c.container_no ?? undefined,
        containerType: c.container_type ?? undefined,
      })) ?? (v.container_no || v.container_type
        ? [{ containerNo: v.container_no ?? undefined,
             containerType: v.container_type ?? undefined }]
        : []),
      containerNo: v.container_no ?? '',
      containerType: v.container_type ?? '',
      noOfPackages: undefined,
      grossWeight: undefined,
      otherJobsPackages: v.no_of_packages ?? undefined,
      otherJobsGrossWeight: v.gross_weight ?? undefined,
      quotedFreight: v.quoted_freight ?? undefined,
      actualFreight: v.actual_freight ?? undefined,
      packageRefs: refs,
      importConsignmentRefs: [],
      itemAllocations: [],
    })
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between">
        <p className="text-sm text-muted">
          One consignment can move on several vehicles. Add a row per truck — packages, weights,
          container and tracking vary per vehicle.
        </p>
        <Button type="button" variant="outline" onClick={() => append(emptyVehicle())}>
          <Plus size={16} /> Add vehicle
        </Button>
      </div>

      <ImportWeightReference source={source} sourceRef={sourceRef} />

      {/* PUT THIS JOB ON A TRUCK THAT IS ALREADY GOING OUT. A truck is hired
          for one journey and several jobs can share it, so rather than
          entering the same vehicle twice the operator picks one that has not
          left yet and says which of this trip's packages ride on it. */}
      <div className="rounded-lg border border-line p-4">
        <div className="mb-3 flex items-center justify-between">
          <span className="text-sm font-medium text-ink">Add to a vehicle already going out</span>
          <span className="text-xs text-muted">Not yet delivered</span>
        </div>
        <AvailableVehicles
          jobId={jobId}
          snapshot={snapshot}
          vehicles={vehicles ?? []}
          onAttach={attachExisting}
        />
      </div>

      {fields.map((field, i) => (
        <div key={field.id} className="rounded-lg border border-line p-4">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-sm font-medium text-ink">Vehicle {i + 1}</span>
            {/* The last vehicle can be removed too. It used to be pinned
                because the step always started with one and an empty list
                was unreachable; a job now starts with none, so refusing to
                remove the only truck would just strand a row the operator
                added by mistake. */}
            <Button
              type="button"
              variant="ghost"
              onClick={() => remove(i)}
              aria-label={`Remove vehicle ${i + 1}`}
            >
              <Trash2 size={16} />
            </Button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`vehicles.${i}.vehicleNumber`}>Vehicle Number</Label>
              <Input id={`vehicles.${i}.vehicleNumber`} {...register(`vehicles.${i}.vehicleNumber`)} />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`vehicles.${i}.vehicleType`}>Vehicle Type</Label>
              <select id={`vehicles.${i}.vehicleType`} className={selectClass} {...register(`vehicles.${i}.vehicleType`)}>
                <option value="">Select…</option>
                {VEHICLE_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>

            {/* DERIVED OR TYPED, asked per vehicle and asked the same way
                the server asks it: a truck carrying ticked packages or
                allocated items is summed from them, and only a truck with
                neither keeps figures the operator types. Offering the input
                either way would show a number the next save replaces. */}
            {vehicleDerivesLoad(vehicles?.[i], snapshot) ? (
              <DerivedLoad
                snapshot={snapshot}
                refs={vehicles?.[i]?.packageRefs}
                itemAllocations={vehicles?.[i]?.itemAllocations}
              />
            ) : !isInbound && (
              /* AN INBOUND JOB HAS NO PACKAGES TO COUNT. What an import
                 consignment hands over is ITEMS — quantity, unit and
                 weight, apportioned in the imports table below. There is no
                 packing list behind it and never will be, so the box asked
                 for a number that does not exist. Still typed on an
                 intrafactory or manual run, where the operator really is
                 recording how many boxes went on. */
              <div className="flex flex-col gap-1.5">
                <Label htmlFor={`vehicles.${i}.noOfPackages`}>No. of Packages</Label>
                <Input id={`vehicles.${i}.noOfPackages`} type="number" step="1" {...register(`vehicles.${i}.noOfPackages`, { valueAsNumber: true })} />
              </div>
            )}

            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`vehicles.${i}.driverPhone`}>Driver Phone #</Label>
              <Input id={`vehicles.${i}.driverPhone`} type="tel" {...register(`vehicles.${i}.driverPhone`)} />
            </div>

            {/* THE TRUCK'S OWN HIRE. A truck is hired once however many jobs
                ride it, so the figure is entered here rather than once per
                job. Step 3 sums these and shows this trip's share. */}
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`vehicles.${i}.quotedFreight`}>Quoted Freight (Rs.)</Label>
              <Input id={`vehicles.${i}.quotedFreight`} type="number" step="0.01"
                {...register(`vehicles.${i}.quotedFreight`, { valueAsNumber: true })} />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`vehicles.${i}.actualFreight`}>Actual Freight (Rs.)</Label>
              <Input id={`vehicles.${i}.actualFreight`} type="number" step="0.01"
                {...register(`vehicles.${i}.actualFreight`, { valueAsNumber: true })} />
            </div>

            {!vehicleDerivesLoad(vehicles?.[i], snapshot) && (
              <>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor={`vehicles.${i}.grossWeight`}>Gross Weight (kg)</Label>
                  <Input id={`vehicles.${i}.grossWeight`} type="number" step="0.01" {...register(`vehicles.${i}.grossWeight`, { valueAsNumber: true })} />
                </div>
              </>
            )}

            {/* Containers: import FOB (inbound) only. */}
            {showContainers && (
              <Containers vehicleIndex={i} vehicles={vehicles ?? []} setValue={setValue} />
            )}

            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`vehicles.${i}.trackingStatus`}>Tracking Status</Label>
              <select id={`vehicles.${i}.trackingStatus`} className={selectClass} {...register(`vehicles.${i}.trackingStatus`)}>
                {VEHICLE_TRACKING_STATUSES.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </div>

            <PackageAllocation vehicleIndex={i} vehicles={vehicles ?? []} setValue={setValue} />
            {/* TWO TABLES, ONE ALLOCATION LIST. Split on screen because an
                operator needs to know whether a line came off an import
                consignment or was typed into this trip; shared underneath
                because the truck's gross, the freight split and the
                over-allocation refusal all read one list. */}
            <ItemAllocation
              title="Items on this vehicle (from import consignments)"
              note="Quantity, unit and weight as imports recorded them."
              showImportGross
              rows={fromImports}
              allItems={allItems}
              vehicleIndex={i}
              vehicles={vehicles ?? []}
              setValue={setValue}
            />
            <ItemAllocation
              title="Items on this vehicle (entered on this trip)"
              rows={items}
              allItems={allItems}
              vehicleIndex={i}
              vehicles={vehicles ?? []}
              setValue={setValue}
            />
          </div>
        </div>
      ))}

      {/* System-generated summary — no. of vehicles + their key details.
          PACKAGES AND GROSS ARE THE WHOLE TRUCK'S, across every job riding
          it, which is why they can exceed what this trip put on. The server
          server publishes what the OTHER jobs have loaded, and this screen
          adds its own live ticks to that — so the figures move as packages
          are assigned and are still right for a shared truck. Neither side
          could do it alone: the browser cannot see another trip's packages,
          and the stored figures describe the truck as of the last save. */}
      <div className="rounded-lg border border-line bg-canvas-alt p-4">
        <div className="mb-2 flex items-center justify-between">
          <span className="text-sm font-medium text-ink">
            {fields.length} vehicle{fields.length === 1 ? '' : 's'} on this trip
          </span>
          <span className="text-xs text-muted">Whole truck, all trips · System-generated</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-muted">
              <tr>
                <th className="py-1 pr-3">#</th>
                <th className="py-1 pr-3">Vehicle No.</th>
                <th className="py-1 pr-3">Packages (truck)</th>
                <th className="py-1 pr-3">Consignments</th>
                <th className="py-1 pr-3">Gross (truck, kg)</th>
                <th className="py-1 pr-3">Import wt (kg)</th>
                <th className="py-1 pr-3">Tracking</th>
              </tr>
            </thead>
            <tbody className="text-ink">
              {(vehicles ?? []).map((v, i) => {
                const refs = v?.importConsignmentRefs ?? []
                const load = vehicleTotalLoad(v, snapshot, packageWise)
                return (
                  <tr key={i} className="border-t border-line">
                    <td className="py-1 pr-3">{i + 1}</td>
                    <td className="py-1 pr-3">{v?.vehicleNumber || '—'}</td>
                    <td className="py-1 pr-3 tabular-nums">{load.packages ?? '—'}</td>
                    <td className="py-1 pr-3" title={refs.map((r) => r.consignmentId).join(', ') || undefined}>
                      {refs.length === 0 ? '—' : refs.length === 1 ? refs[0].consignmentId : `${refs.length} consignments`}
                    </td>
                    <td className="py-1 pr-3 tabular-nums">{load.grossWeight ?? '—'}</td>
                    <td className="py-1 pr-3 tabular-nums">{importRefGross(v) ? importRefGross(v).toLocaleString() : '—'}</td>
                    <td className="py-1 pr-3">{v?.trackingStatus || '—'}</td>
                  </tr>
                )
              })}
            </tbody>
            <tfoot className="text-muted">
              <tr className="border-t border-line">
                <td className="py-1 pr-3" colSpan={3}>Totals (whole trucks)</td>
                <td className="py-1 pr-3 tabular-nums">{importRefCount || '—'}</td>
                <td className="py-1 pr-3 tabular-nums">{grossSum.toFixed(2)}</td>
                <td className="py-1 pr-3 tabular-nums">{importRefTotal ? importRefTotal.toLocaleString() : '—'}</td>
                <td className="py-1 pr-3" />
              </tr>
            </tfoot>
          </table>
        </div>
      </div>
    </div>
  )
}
