import { useState } from 'react'
import { useFormContext, useFieldArray, useWatch, Controller } from 'react-hook-form'
import { Label } from '@/components/ui/label'
import { Input } from '@/components/ui/input'
import {
  daysBetween, emptyContainer, packageNo, packageGrossWeight, blockNegativeKeyDown,
  type LogisticsDraft, type LogisticsContainer, type LogisticsPackage, type LogisticsJob,
  type LogisticsJobItem, type PackageAllocation,
} from '../../schema'
import { SearchableSelect } from '@/components/ui/SearchableSelect'
import { searchPorts } from '@/lib/api/masters'
import { toOptions } from '@/lib/api/useMasterOptions'
import { uuid } from '@/lib/uuid'

const normContainer = (s: string) => s.replace(/\s+/g, '').toUpperCase()

function loadPortOptions(query: string) {
  return searchPorts(query).then((rows) => toOptions(rows, (p) => p.port_type))
}

const CONTAINER_TYPES = ["20' Dry", "40' Dry", "40' High Cube", "20' Open Top", "40' Open Top", "Flat Rack", "Flat Rack OW", "40' Out of Gauge", "LCL", "AIR"]
const selectClass =
  'flex h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink ' +
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50'

function DerivedField({ label, value, derivation }: { label: string; value: string; derivation: string }) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label>{label}</Label>
      <div className="flex h-10 w-full items-center rounded-lg border border-line bg-canvas-alt px-3 text-sm tabular-nums text-muted">
        {value}
      </div>
      <p className="text-xs text-muted">{derivation}</p>
    </div>
  )
}


function resolveAllocationDisplay(
  alloc: PackageAllocation,
  jobs: LogisticsJob[],
): { itemName: string; jobNo: string; quantity: number | undefined } | undefined {
  for (const job of jobs) {
    const item = job.items.find((it) => it.id === alloc.itemId)
    if (item) return { itemName: item.itemName, jobNo: job.jobNo, quantity: alloc.quantity }
  }
  return undefined
}


function PackageContainerRow({
  pkg, index, total, checked, onToggle, allItems, jobs,
}: {
  pkg: LogisticsPackage
  index: number
  total: number
  checked: boolean
  onToggle: (checked: boolean) => void
  allItems: LogisticsJobItem[]
  jobs: LogisticsJob[]
}) {
  const [collapsed, setCollapsed] = useState(true)
  const grossWeight = packageGrossWeight(pkg, allItems)
  const rows = pkg.allocations
    .filter((a) => a.quantity != null && a.quantity > 0)
    .map((a) => resolveAllocationDisplay(a, jobs))
    .filter((r): r is NonNullable<typeof r> => !!r)

  return (
    <div className="rounded border border-line/50 bg-surface">
      <div
        className="flex cursor-pointer items-center gap-2 px-2 py-1"
        onClick={() => setCollapsed((c) => !c)}
      >
        <span className={`inline-block text-[10px] text-muted transition-transform ${collapsed ? '' : 'rotate-90'}`}>▶</span>
        <label className="inline-flex items-center gap-1.5 text-xs" onClick={(e) => e.stopPropagation()}>
          <input type="checkbox" checked={checked} onChange={(e) => onToggle(e.target.checked)} />
          {packageNo(index, total)}
        </label>
        <span className="ml-auto shrink-0 text-[11px] tabular-nums text-muted">
          Gross: {grossWeight === undefined ? '—' : `${grossWeight.toLocaleString()} kg`}
        </span>
      </div>
      {!collapsed && (
        <div className="border-t border-line/50 px-2 py-1.5">
          {rows.length === 0 ? (
            <p className="text-[11px] text-muted">No items allocated to this package yet.</p>
          ) : (
            <table className="w-full text-[11px]">
              <thead className="text-muted">
                <tr>
                  <th className="pb-1 pr-2 text-left font-medium">Item</th>
                  <th className="pb-1 pr-2 text-left font-medium">Job #</th>
                  <th className="pb-1 text-right font-medium">Qty</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r, ri) => (
                  <tr key={ri} className="border-t border-line/40">
                    <td className="py-1 pr-2">{r.itemName || <span className="italic text-muted">Not named</span>}</td>
                    <td className="py-1 pr-2 text-muted">{r.jobNo || '—'}</td>
                    <td className="py-1 text-right tabular-nums">{r.quantity ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  )
}


function ContainerPackagesSection({
  packagesList, assignedIds, onTogglePackage, allItems, jobs,
}: {
  packagesList: LogisticsPackage[]
  assignedIds: Set<string>
  onTogglePackage: (packageId: string, checked: boolean) => void
  allItems: LogisticsJobItem[]
  jobs: LogisticsJob[]
}) {
  const [collapsed, setCollapsed] = useState(true)
  const assignedCount = packagesList.filter((pkg) => assignedIds.has(pkg.id)).length

  return (
    <div className="mt-3 border-t border-line/60 pt-3">
      <div
        className="mb-2 flex cursor-pointer items-center gap-2"
        onClick={() => setCollapsed((c) => !c)}
      >
        <span className={`inline-block text-[10px] text-muted transition-transform ${collapsed ? '' : 'rotate-90'}`}>▶</span>
        <h4 className="text-[11px] font-semibold uppercase tracking-wide text-muted">
          Packages in this container
        </h4>
        <span className="text-[11px] text-muted">({assignedCount}/{packagesList.length} assigned)</span>
      </div>
      {!collapsed && (
        <div className="space-y-1.5">
          {packagesList.map((pkg, pi) => (
            <PackageContainerRow
              key={pkg.id}
              pkg={pkg}
              index={pi}
              total={packagesList.length}
              checked={assignedIds.has(pkg.id)}
              onToggle={(checked) => onTogglePackage(pkg.id, checked)}
              allItems={allItems}
              jobs={jobs}
            />
          ))}
        </div>
      )}
    </div>
  )
}

export function Step3Shipping() {
  const { register, control, setValue, formState: { errors } } = useFormContext<LogisticsDraft>()
  const { fields: containerFields, append: appendContainer, remove: removeContainer } = useFieldArray({ control, name: 'containers' })
  const [bulkCount, setBulkCount] = useState('')
  const [cro, actualArrival, etdSailing, orderType, watchedContainers, watchedPackages, watchedJobs] = useWatch({
    control,
    name: ['croArrivalDate', 'actualArrivalDate', 'etdSailingDate', 'orderType', 'containers', 'packages', 'jobs'],
  })
  const containersList = (watchedContainers ?? []) as LogisticsContainer[]
  const packagesList = (watchedPackages ?? []) as LogisticsPackage[]
  const jobs = (watchedJobs ?? []) as LogisticsJob[]
  const allItems = jobs.flatMap((j) => j.items)

  const arrivalDelay = daysBetween(cro, actualArrival)
  const transitTime = daysBetween(etdSailing, actualArrival)


  function handleBulkAdd() {
    const count = Math.floor(Number(bulkCount))
    if (!Number.isFinite(count) || count <= 0) return
    for (let i = 0; i < count; i++) appendContainer(emptyContainer(`container-${uuid()}`))
    setBulkCount('')
  }


  const duplicateNote = (index: number): string | null => {
    const current = containersList[index]
    const no = (current?.containerNo ?? '').trim()
    if (!no) return null
    const norm = normContainer(no)
    const type = current?.containerType ?? ''
    const isDuplicate = containersList.some((c, i) => {
      if (i === index) return false
      const otherNo = (c?.containerNo ?? '').trim()
      return !!otherNo && normContainer(otherNo) === norm && (c?.containerType ?? '') === type
    })
    return isDuplicate ? 'Already entered as another container in this order — both resolve to the same one' : null
  }


  function handleTogglePackage(containerIndex: number, packageId: string, checked: boolean) {
    containersList.forEach((c, i) => {
      const current = c.packageIds ?? []
      const withoutThisPackage = current.filter((pid) => pid !== packageId)
      const next = i === containerIndex && checked
        ? [...withoutThisPackage, packageId]
        : withoutThisPackage
      if (next.length !== current.length || next.some((pid, k) => pid !== current[k])) {
        setValue(`containers.${i}.packageIds`, next, { shouldDirty: true })
      }
    })
  }

  return (
    <div className="flex flex-col gap-4">
      {orderType === 'Local' && (
        <div className="rounded-lg border border-line bg-canvas-alt px-4 py-3 text-sm text-muted">
          Shipping details usually apply to export orders. Leave these blank for a local order.
        </div>
      )}

      <section className="rounded-xl border border-line bg-surface">
        <h3 className="border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted">
          Containers — a shipment can mix types
        </h3>
        <div className="space-y-2 p-4">
          <div className="flex flex-wrap items-end gap-2.5 rounded-lg border border-line bg-canvas-alt/40 p-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="bulk-container-count">Total Containers</Label>
              <Input
                id="bulk-container-count"
                type="number"
                step="1"
                min="0"
                className="w-32"
                placeholder="e.g. 5"
                value={bulkCount}
                onKeyDown={blockNegativeKeyDown}
                onChange={(e) => setBulkCount(e.target.value)}
              />
            </div>
            <button
              type="button"
              onClick={handleBulkAdd}
              className="h-10 rounded-lg border border-line px-4 text-sm hover:border-muted"
            >
              OK
            </button>
            <p className="text-xs text-muted">
              Adds that many empty containers at once, on top of any already here.
            </p>
          </div>

          {containerFields.map((f, i) => {
            const note = duplicateNote(i)
            const assignedIds = new Set(containersList[i]?.packageIds ?? [])
            return (
              <div key={f.id} className="rounded-lg border border-line bg-canvas-alt/40 p-3">
                <div className="grid grid-cols-[1fr_1fr_auto] items-end gap-3">
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor={`containers.${i}.containerType`}>Container Type</Label>
                    <select id={`containers.${i}.containerType`} className={selectClass} {...register(`containers.${i}.containerType`)}>
                      <option value="">Select…</option>
                      {CONTAINER_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
                    </select>
                  </div>
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor={`containers.${i}.containerNo`}>Container No.</Label>
                    <Input
                      id={`containers.${i}.containerNo`}
                      placeholder="e.g. MSKU1234567"
                      {...register(`containers.${i}.containerNo`)}
                    />
                    {note && <p className="text-xs text-muted">{note}</p>}
                    {errors.containers?.[i]?.containerNo && (
                      <p className="text-xs text-risk">{String(errors.containers[i]?.containerNo?.message)}</p>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => removeContainer(i)}
                    className="h-10 w-10 rounded border border-line text-muted hover:border-risk hover:text-risk"
                    title="Remove container"
                  >×</button>
                </div>

                {/* Which of THIS order's own packages go in this container — a
                    package belongs to at most one, so this is still a
                    checklist, not a quantity split (unlike item→package
                    allocation) — but each row now also shows what's actually
                    packed inside. Collapsible at two levels: the whole list
                    (ContainerPackagesSection) and each package within it
                    (PackageContainerRow), both collapsed by default. */}
                {packagesList.length > 0 && (
                  <ContainerPackagesSection
                    packagesList={packagesList}
                    assignedIds={assignedIds}
                    onTogglePackage={(packageId, checked) => handleTogglePackage(i, packageId, checked)}
                    allItems={allItems}
                    jobs={jobs}
                  />
                )}
              </div>
            )
          })}

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => appendContainer(emptyContainer(`container-${uuid()}`))}
              className="rounded-lg border border-line px-3 py-1.5 text-xs hover:border-muted"
            >
              + Add container
            </button>
            <span className="text-xs text-muted">
              {containerFields.length === 0 ? 'No containers added yet' : `${containerFields.length} container${containerFields.length === 1 ? '' : 's'}`}
            </span>
          </div>
        </div>
      </section>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          {/* Port master, FREE TEXT STILL ALLOWED. Unlike imports — which
              stores port IDs — a logistics order stores `pol`/`pod` as plain
              STRING columns (logistics/models.py), so whatever is typed is
              persisted verbatim whether or not the master knows it. Loaded
              orders carry port names that predate the Port master, and they
              must keep opening and saving unchanged. */}
          <Label htmlFor="pol">POL (Port of Loading)</Label>
          <Controller
            control={control}
            name="pol"
            render={({ field }) => (
              <SearchableSelect
                id="pol"
                value={field.value ?? ''}
                onChange={field.onChange}
                loadOptions={loadPortOptions}
                allowFreeText
                placeholder="Search or type a port…"
                emptyMessage="No matching port — it will be kept as typed"
              />
            )}
          />
          {errors.pol && <p className="text-xs text-risk">{errors.pol.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          {/* Same as POL above — a plain string column, so free text persists. */}
          <Label htmlFor="pod">POD (Port of Discharge)</Label>
          <Controller
            control={control}
            name="pod"
            render={({ field }) => (
              <SearchableSelect
                id="pod"
                value={field.value ?? ''}
                onChange={field.onChange}
                loadOptions={loadPortOptions}
                allowFreeText
                placeholder="Search or type a port…"
                emptyMessage="No matching port — it will be kept as typed"
              />
            )}
          />
          {errors.pod && <p className="text-xs text-risk">{errors.pod.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="shippingLine">Shipping Line</Label>
          <Input id="shippingLine" {...register('shippingLine')} />
          {errors.shippingLine && <p className="text-xs text-risk">{errors.shippingLine.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="clearingAgent">Clearing Agent</Label>
          <Input id="clearingAgent" {...register('clearingAgent')} />
          {errors.clearingAgent && <p className="text-xs text-risk">{errors.clearingAgent.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="bookingNo">Booking No.</Label>
          <Input id="bookingNo" {...register('bookingNo')} />
          {errors.bookingNo && <p className="text-xs text-risk">{errors.bookingNo.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="portInDate">Port In Date</Label>
          <Input id="portInDate" type="date" {...register('portInDate')} />
          {errors.portInDate && <p className="text-xs text-risk">{errors.portInDate.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="etdSailingDate">ETD / Sailing Date</Label>
          <Input id="etdSailingDate" type="date" {...register('etdSailingDate')} />
          {errors.etdSailingDate && <p className="text-xs text-risk">{errors.etdSailingDate.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="croArrivalDate">CRO Arrival Date</Label>
          <Input id="croArrivalDate" type="date" {...register('croArrivalDate')} />
          {errors.croArrivalDate && <p className="text-xs text-risk">{errors.croArrivalDate.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="actualArrivalDate">Actual Arrival Date</Label>
          <Input id="actualArrivalDate" type="date" {...register('actualArrivalDate')} />
          {errors.actualArrivalDate && <p className="text-xs text-risk">{errors.actualArrivalDate.message}</p>}
        </div>

        <DerivedField
          label="Arrival Delay (days)"
          value={arrivalDelay === null ? '—' : String(arrivalDelay)}
          derivation="Actual arrival date − CRO arrival date"
        />
        <DerivedField
          label="Transit Time (days)"
          value={transitTime === null ? '—' : String(transitTime)}
          derivation="Actual arrival date − ETD / sailing date"
        />

        {/* Port-in Plan sheet columns — loaded from the shipping-plan
            workbook, flat with the rest of Shipping. Not a separate card:
            these are shipping facts, not Step 6's Documentation. */}
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="hubArrivalDate">HUB Arrival Date</Label>
          <Input id="hubArrivalDate" type="date" {...register('hubArrivalDate')} />
          {errors.hubArrivalDate && <p className="text-xs text-risk">{errors.hubArrivalDate.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="hubStayedDays">HUB Stayed (days)</Label>
          <Input id="hubStayedDays" type="number" step="1"
            onKeyDown={blockNegativeKeyDown}
            {...register('hubStayedDays', { valueAsNumber: true })} />
          {errors.hubStayedDays && <p className="text-xs text-risk">{String(errors.hubStayedDays?.message)}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="ccDocsDate">C.C. Docs Date</Label>
          <Input id="ccDocsDate" type="date" {...register('ccDocsDate')} />
          {errors.ccDocsDate && <p className="text-xs text-risk">{errors.ccDocsDate.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="shippingAgent">Shipping Agent</Label>
          <Input id="shippingAgent" {...register('shippingAgent')} />
          {errors.shippingAgent && <p className="text-xs text-risk">{errors.shippingAgent.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="cutOffDate">Cut Off Date</Label>
          <Input id="cutOffDate" type="date" {...register('cutOffDate')} />
          {errors.cutOffDate && <p className="text-xs text-risk">{errors.cutOffDate.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="stuffingLocation">Stuffing Location</Label>
          <Input id="stuffingLocation" {...register('stuffingLocation')} />
          {errors.stuffingLocation && <p className="text-xs text-risk">{errors.stuffingLocation.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          {/* The sheet's own header is "Pick-up T." but its values are
              locations/parties ("HUB", "DAMCO"), never a time. */}
          <Label htmlFor="pickupFrom">Pick-up From</Label>
          <Input id="pickupFrom" {...register('pickupFrom')} />
          {errors.pickupFrom && <p className="text-xs text-risk">{errors.pickupFrom.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="vesselVoyage">Vessel / Voyage #</Label>
          <Input id="vesselVoyage" {...register('vesselVoyage')} />
          {errors.vesselVoyage && <p className="text-xs text-risk">{errors.vesselVoyage.message}</p>}
        </div>
      </div>
    </div>
  )
}
