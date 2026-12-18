import { useState } from 'react'
import { useFormContext, useFieldArray, useWatch, Controller } from 'react-hook-form'
import { Label } from '@/components/ui/label'
import { Input } from '@/components/ui/input'
import { IRS_FACTORIES } from '@/features/truckingStatus/schema'
import { uuid } from '@/lib/uuid'
import {
  PACKING_STATUSES, emptyPackage, packingDelay, packingSavings, packingMaterialMfgDelay,
  totalPackageGrossWeight, totalPackageNetWeight, packageNetWeight, packageGrossWeight, packageNo,
  outstandingForOtherPackages, outstandingByItem, isAllocationLocked, blockNegativeKeyDown,
  type LogisticsDraft, type LogisticsJob, type LogisticsPackage, type LogisticsJobItem, type PackageAllocation,
  type ExternalAllocationSource,
} from '../../schema'
import { useLogisticsBatch } from '../LogisticsBatchContext'

const selectClass =
  'flex h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink ' +
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50'

function DerivedField({ label, value, derivation, hint }: {
  label: string; value: string; derivation: string; hint?: string
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <Label>{label}</Label>
      <div className="flex h-10 w-full items-center rounded-lg border border-line bg-canvas-alt px-3 text-sm tabular-nums text-muted">
        {value}
      </div>
      {/* WHY IT IS BLANK, not just that it is. These two weights are derived
          on the server and a package can be missing one for a reason nothing
          on this screen otherwise states — most often an item net weight
          nobody typed back in Step 1. A gross weight that never arrives is
          not cosmetic: the packing KPIs' tare ratio is computed from it, so
          the line simply drops out of that figure, silently, for ever. */}
      <p className={`text-xs ${hint ? 'text-[var(--color-watch)]' : 'text-muted'}`}>
        {hint ?? derivation}
      </p>
    </div>
  )
}


function AllocationRow({
  pkgIndex, item, qty, allocations, onChange,
  assignWholeChecked, onAssignWholeToggle, maxAllocatable,
}: {
  pkgIndex: number
  item: LogisticsJobItem

  qty: number | undefined
  allocations: PackageAllocation[]
  onChange: (next: PackageAllocation[]) => void
  assignWholeChecked?: boolean
  onAssignWholeToggle?: (checked: boolean) => void

  maxAllocatable?: number
}) {
  const existing = allocations.find((a) => a.itemId === item.id)
  const value = existing?.quantity ?? ''
  const overAllocated = maxAllocatable !== undefined && existing?.quantity !== undefined && existing.quantity > maxAllocatable

  function handleChange(raw: string) {
    const qty = raw === '' ? undefined : Math.max(0, Number(raw))
    const next = allocations.filter((a) => a.itemId !== item.id)
    next.push({ id: existing?.id ?? `alloc-${pkgIndex}-${item.id}`, itemId: item.id, quantity: qty })
    onChange(next)
  }

  return (
    <div className="rounded border border-line/50 bg-surface px-2 py-1.5">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <span className="min-w-0 flex-1 truncate text-xs">
          {item.itemName || <span className="italic text-muted">Not named</span>}
        </span>
        <span className="shrink-0 text-[11px] tabular-nums text-muted">Order qty: {qty ?? '—'}</span>
        <input
          type="number"
          step="1"
          min="0"
          value={value}
          aria-label={`Quantity of ${item.itemName || 'this item'} in this package`}
          onKeyDown={blockNegativeKeyDown}
          onChange={(e) => handleChange(e.target.value)}
          className={`h-8 w-28 rounded border bg-surface px-2 text-sm tabular-nums ${overAllocated ? 'border-risk' : 'border-line'}`}
        />
        {onAssignWholeToggle && (
          <label className="inline-flex shrink-0 items-center gap-1.5 text-[11px] text-muted">
            <input
              type="checkbox"
              checked={assignWholeChecked ?? false}
              onChange={(e) => onAssignWholeToggle(e.target.checked)}
            />
            Assign whole item
          </label>
        )}
      </div>
      {overAllocated && (
        <p className="mt-1 text-[11px] text-risk">Exceeds available quantity ({maxAllocatable} left)</p>
      )}
    </div>
  )
}


function JobAllocationBlock({
  job, pkgIndex, packages, allocations, externalPackages, onChange,
  isFullyAssignedToPackage, handleAssignWhole,
}: {
  job: LogisticsJob
  pkgIndex: number
  packages: LogisticsPackage[]
  allocations: PackageAllocation[]
  externalPackages: ExternalAllocationSource[]
  onChange: (next: PackageAllocation[]) => void
  isFullyAssignedToPackage: (items: LogisticsJobItem[], pkgIndex: number) => boolean
  handleAssignWhole: (items: LogisticsJobItem[], pkgIndex: number, checked: boolean) => void
}) {
  const [collapsed, setCollapsed] = useState(true)
  const visibleItems = job.items.filter((item) => !isAllocationLocked(item, packages, pkgIndex, externalPackages))
  const lockedCount = job.items.length - visibleItems.length

  if (job.items.length > 0 && visibleItems.length === 0) return null

  return (
    <div className="rounded-lg border border-line/60">
      <div
        className="flex cursor-pointer flex-wrap items-center gap-2 border-b border-line/60 bg-canvas-alt/50 px-2.5 py-1.5"
        onClick={() => setCollapsed((c) => !c)}
      >
        <span className={`inline-block text-[10px] text-muted transition-transform ${collapsed ? '' : 'rotate-90'}`}>▶</span>
        <span className="rounded bg-canvas-alt px-1.5 py-0.5 text-[11px] font-medium tabular-nums text-muted" title="Job number">
          {job.jobNo || 'No job #'}
        </span>
        <span className="text-[12px] font-medium">
          {job.componentDetail || <span className="italic text-muted">Untitled component</span>}
        </span>
        {lockedCount > 0 && (
          <span className="text-[11px] text-muted">(+{lockedCount} fully allocated elsewhere)</span>
        )}
        <label
          className="ml-auto inline-flex items-center gap-1.5 text-[11px] text-muted"
          onClick={(e) => e.stopPropagation()}
        >
          <input
            type="checkbox"
            checked={isFullyAssignedToPackage(visibleItems, pkgIndex)}
            disabled={visibleItems.length === 0}
            onChange={(e) => handleAssignWhole(visibleItems, pkgIndex, e.target.checked)}
          />
          Assign whole job
        </label>
      </div>
      {!collapsed && (
        <div className="space-y-1.5 px-2.5 py-1.5">
          {visibleItems.length === 0 ? (
            <p className="py-1.5 text-xs text-muted">This job has no items yet.</p>
          ) : (
            visibleItems.map((item) => (
              <AllocationRow
                key={item.id}
                pkgIndex={pkgIndex}
                item={item}
                qty={item.quantity}
                allocations={allocations}
                onChange={onChange}
                assignWholeChecked={isFullyAssignedToPackage([item], pkgIndex)}
                onAssignWholeToggle={(checked) => handleAssignWhole([item], pkgIndex, checked)}
                maxAllocatable={outstandingForOtherPackages(item, packages, pkgIndex, externalPackages)}
              />
            ))
          )}
        </div>
      )}
    </div>
  )
}


function WorksCheckboxes({ value, onChange }: { value: string[]; onChange: (next: string[]) => void }) {
  const selected = new Set(value ?? [])
  const options = [...IRS_FACTORIES, ...(value ?? []).filter((w) => !(IRS_FACTORIES as readonly string[]).includes(w))]
  function toggle(works: string, checked: boolean) {
    const next = options.filter((w) => (w === works ? checked : selected.has(w)))
    onChange(next)
  }
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-2 rounded-lg border border-line px-3 py-2.5">
      {options.map((w) => (
        <label key={w} className="inline-flex items-center gap-1.5 text-sm">
          <input type="checkbox" checked={selected.has(w)} onChange={(e) => toggle(w, e.target.checked)} />
          {w}
        </label>
      ))}
    </div>
  )
}


export function Step2Packing() {
  const { control, register, setValue } = useFormContext<LogisticsDraft>()
  const { siblingPackages } = useLogisticsBatch()
  const { fields, append, remove } = useFieldArray({ control, name: 'packages' })
  const [bulkCount, setBulkCount] = useState('')


  function handleBulkAdd() {
    const count = Math.floor(Number(bulkCount))
    if (!Number.isFinite(count) || count <= 0) return
    for (let i = 0; i < count; i++) append(emptyPackage(`package-${uuid()}`))
    setBulkCount('')
  }

  const jobs = (useWatch({ control, name: 'jobs' }) ?? []) as LogisticsJob[]
  const items = jobs.flatMap((j) => j.items)
  const packages = (useWatch({ control, name: 'packages' }) ?? []) as LogisticsPackage[]

  const [firstRfdDate, packingDate, targetMfg, actualMfg, quotedPackingCost, packingCost] = useWatch({
    control,
    name: ['firstRfdDate', 'packingDate', 'targetPackingMaterialMfgDate', 'actualPackingMaterialMfgDate',
      'quotedPackingCost', 'packingCost'],
  })
  const delay = packingDelay({ firstRfdDate, packingDate })
  const mfgDelay = packingMaterialMfgDelay({ targetPackingMaterialMfgDate: targetMfg, actualPackingMaterialMfgDate: actualMfg })
  const savings = packingSavings({ quotedPackingCost, packingCost })

  const outstanding = outstandingByItem(items, packages, siblingPackages)
  const totalNet = totalPackageNetWeight(packages, items)
  const totalGross = totalPackageGrossWeight(packages, items)


  function isFullyAssignedToPackage(itemsToCheck: LogisticsJobItem[], pkgIndex: number): boolean {
    if (itemsToCheck.length === 0) return false
    return itemsToCheck.every((item) => {
      const current = packages[pkgIndex]?.allocations.find((a) => a.itemId === item.id)?.quantity ?? 0
      return current === outstandingForOtherPackages(item, packages, pkgIndex, siblingPackages)
    })
  }

  function handleAssignWhole(itemsToAssign: LogisticsJobItem[], pkgIndex: number, checked: boolean) {
    const current = packages[pkgIndex]?.allocations ?? []
    const targetIds = new Set(itemsToAssign.map((it) => it.id))
    const next = current.filter((a) => !targetIds.has(a.itemId))
    if (checked) {
      for (const item of itemsToAssign) {
        const target = outstandingForOtherPackages(item, packages, pkgIndex, siblingPackages)
        if (target <= 0) continue
        const existing = current.find((a) => a.itemId === item.id)
        next.push({
          id: existing?.id ?? `alloc-${pkgIndex}-${item.id}`,
          itemId: item.id,
          quantity: target,
        })
      }
    }
    setValue(`packages.${pkgIndex}.allocations`, next, { shouldDirty: true })
  }

  const days = (d: number | null) => (d === null ? '—' : `${d} day${Math.abs(d) === 1 ? '' : 's'}`)

  return (
    <div className="space-y-5">
      {/* batch-level packing — entered once for the whole batch */}
      <section className="rounded-xl border border-line bg-surface">
        <h3 className="border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted">
          Packing — applies to this whole batch
        </h3>
        <div className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="flex flex-col gap-1.5 sm:col-span-2 lg:col-span-4">
            <Label>Packing Works <span className="font-normal text-muted">(select every works packing this batch)</span></Label>
            <Controller
              control={control}
              name="packingWorks"
              render={({ field }) => (
                <WorksCheckboxes value={field.value ?? []} onChange={(next) => field.onChange(next)} />
              )}
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="colourCode">Colour Code</Label>
            <Input id="colourCode" {...register('colourCode')} />
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="packingStatus">Packing Status</Label>
            <select id="packingStatus" className={selectClass} {...register('packingStatus')}>
              <option value="">Select…</option>
              {PACKING_STATUSES.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="targetPackingDate">Target Packing Date</Label>
            <Input id="targetPackingDate" type="date" {...register('targetPackingDate')} />
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="packingDate">Packing Date</Label>
            <Input id="packingDate" type="date" {...register('packingDate')} />
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="targetPackingMaterialMfgDate">Target Packing Material Mfg Date</Label>
            <Input id="targetPackingMaterialMfgDate" type="date" {...register('targetPackingMaterialMfgDate')} />
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="actualPackingMaterialMfgDate">Actual Packing Material Mfg Date</Label>
            <Input id="actualPackingMaterialMfgDate" type="date" {...register('actualPackingMaterialMfgDate')} />
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="quotedPackingCost">Quoted Packing Cost (Rs.)</Label>
            <Input
              id="quotedPackingCost"
              type="number"
              step="0.01"
              min="0"
              onKeyDown={blockNegativeKeyDown}
              {...register('quotedPackingCost')}
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="packingCost">Actual Packing Cost (Rs.)</Label>
            <Input
              id="packingCost"
              type="number"
              step="0.01"
              min="0"
              onKeyDown={blockNegativeKeyDown}
              {...register('packingCost', { valueAsNumber: true })}
            />
            <p className="text-[11px] text-muted">Shown read-only in Expenditures</p>
          </div>
        </div>

        <div className="border-t border-line bg-canvas-alt px-4 py-2">
          <table className="w-full text-xs">
            <tbody>
              <tr>
                <td className="py-0.5 pr-3 text-muted" title="Packing date − this batch's First RFD date (Order Details)">Packing Delay</td>
                <td className="py-0.5 text-right tabular-nums">{days(delay)}</td>
              </tr>
              <tr>
                <td className="py-0.5 pr-3 text-muted" title="Actual − target packing material mfg date">Packing Material Mfg Delay</td>
                <td className="py-0.5 text-right tabular-nums">{days(mfgDelay)}</td>
              </tr>
              <tr>
                <td className="py-0.5 pr-3 text-muted" title="Quoted − actual packing cost; needs both">Savings (Rs.)</td>
                <td className={`py-0.5 text-right tabular-nums ${savings !== null && savings < 0 ? 'text-[var(--color-risk)]' : ''}`}>
                  {savings === null ? '—' : savings.toFixed(2)}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <div className="flex flex-wrap items-end gap-2.5 rounded-xl border border-line bg-surface p-3">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="bulk-package-count">Total Packages</Label>
          <Input
            id="bulk-package-count"
            type="number"
            step="1"
            min="0"
            className="w-32"
            placeholder="e.g. 10"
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
          Adds that many empty packages at once, on top of any already here.
        </p>
      </div>

      <div className="space-y-3">
        {fields.map((f, i) => {
          const pkg = packages[i] as LogisticsPackage | undefined
          const allocations = pkg?.allocations ?? []
          const netWeight = pkg ? packageNetWeight(pkg, items) : undefined
          const grossWeight = pkg ? packageGrossWeight(pkg, items) : undefined
          const assigned = allocations.some((a) => (Number(a.quantity) || 0) > 0)

          return (
            <section
              key={f.id}
              className={`rounded-xl border ${assigned
                ? 'border-[var(--color-healthy)]/40 bg-[var(--color-healthy-bg)]'
                : 'border-[var(--color-watch)]/30 bg-[var(--color-watch-bg)]'}`}
            >
              <div className="flex items-center gap-2 border-b border-line px-4 py-2.5">
                <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">Package {i + 1}</h3>
                <span className="rounded bg-canvas-alt px-1.5 py-0.5 text-[11px] tabular-nums text-muted" title="Package no.">
                  {packageNo(i, fields.length)}
                </span>
                {assigned ? (
                  <span className="text-[11px] font-semibold text-[var(--color-healthy)]">Items assigned</span>
                ) : (
                  <span className="text-[11px] font-semibold text-[var(--color-watch)]">Nothing assigned yet</span>
                )}
                <span className="ml-auto" />
                <button
                  type="button"
                  onClick={() => remove(i)}
                  className="h-6 w-6 rounded border border-line text-muted hover:border-risk hover:text-risk"
                  title="Remove package"
                >×</button>
              </div>

              <div className="grid gap-3 p-4 sm:grid-cols-3">
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor={`packages.${i}.boxWeight`}>Box Weight (kg)</Label>
                  <Input
                    id={`packages.${i}.boxWeight`}
                    type="number"
                    step="0.01"
                    min="0"
                    onKeyDown={blockNegativeKeyDown}
                    {...register(`packages.${i}.boxWeight`)}
                  />
                </div>
                {(['boxLength', 'boxWidth', 'boxHeight'] as const).map((dim) => (
                  <div key={dim} className="flex flex-col gap-1.5">
                    <Label htmlFor={`packages.${i}.${dim}`}>
                      Box {dim === 'boxLength' ? 'Length' : dim === 'boxWidth' ? 'Width' : 'Height'} (in)
                    </Label>
                    <Input
                      id={`packages.${i}.${dim}`}
                      type="number"
                      step="0.01"
                      min="0"
                      onKeyDown={blockNegativeKeyDown}
                      {...register(`packages.${i}.${dim}`)}
                    />
                  </div>
                ))}
                <DerivedField
                  label="Box Net Weight (kg)"
                  value={netWeight === undefined ? '—' : netWeight.toLocaleString()}
                  derivation="Allocated quantity × unit weight"
                  hint={netWeight !== undefined ? undefined
                    : assigned
                      ? 'The allocated items carry no net weight — add one in Step 1 for each.'
                      : 'Allocate items into this package below.'}
                />
                <DerivedField
                  label="Box Gross Weight (kg)"
                  value={grossWeight === undefined ? '—' : grossWeight.toLocaleString()}
                  derivation="Box net weight + box weight"
                  hint={grossWeight !== undefined ? undefined
                    : netWeight === undefined
                      ? 'Needs a box net weight first — see the note beside it.'
                      : 'Enter a box weight above to complete the gross weight.'}
                />
              </div>

              {/* per-item allocation into this package, GROUPED BY JOB — the job
                  number and component detail sit above their own items, so a
                  package spanning several jobs stays readable. */}
              <div className="border-t border-line px-4 py-3">
                <h4 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-muted">
                  Item allocation — quantity of each item placed in this package
                </h4>
                <div className="space-y-3">
                  {/* Jobs whose every item is fully packed elsewhere render
                      nothing (JobAllocationBlock), so say so rather than
                      leave an empty box. */}
                  {jobs.length > 0 && jobs.every((job) => job.items.length > 0 && job.items.every(
                    (item) => isAllocationLocked(item, packages, i, siblingPackages))) && (
                    <p className="text-xs text-muted">Every item of this order is fully allocated to other packages.</p>
                  )}
                  {jobs.map((job) => (
                    <JobAllocationBlock
                      key={job.id}
                      job={job}
                      pkgIndex={i}
                      packages={packages}
                      allocations={allocations}
                      externalPackages={siblingPackages}
                      onChange={(next) => setValue(`packages.${i}.allocations`, next, { shouldDirty: true })}
                      isFullyAssignedToPackage={isFullyAssignedToPackage}
                      handleAssignWhole={handleAssignWhole}
                    />
                  ))}
                </div>
              </div>
            </section>
          )
        })}

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => append(emptyPackage(`package-${uuid()}`))}
            className="rounded-lg border border-line px-3 py-1.5 text-xs hover:border-muted"
          >
            + Add package
          </button>
          <span className="text-xs text-muted">{fields.length} package{fields.length === 1 ? '' : 's'}</span>
        </div>
      </div>

      {/* outstanding-quantity summary across ALL packages */}
      <section className="rounded-xl border border-line bg-surface">
        <h3 className="border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted">
          Outstanding quantity — across all packages combined
        </h3>
        <div className="overflow-x-auto p-4">
          <table className="w-full text-left text-sm">
            <thead className="text-xs text-muted">
              <tr>
                <th className="pb-1 pr-3">Item</th>
                <th className="pb-1 pr-3">Order qty</th>
                <th className="pb-1">Outstanding</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => {
                const rest = outstanding[item.id] ?? item.quantity ?? 0
                return (
                  <tr key={item.id} className="border-t border-line">
                    <td className="py-1.5 pr-3">{item.itemName || <span className="italic text-muted">Not named</span>}</td>
                    <td className="py-1.5 pr-3 tabular-nums text-muted">{item.quantity ?? '—'}</td>
                    <td className="py-1.5 tabular-nums">
                      {rest === 0
                        ? <span className="text-[var(--color-healthy)]">Fully allocated</span>
                        : <span className={rest < 0 ? 'text-[var(--color-risk)]' : 'text-[var(--color-watch)]'}>{rest}</span>}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </section>

      {/* footer totals across all packages */}
      <div className="grid gap-4 sm:grid-cols-2">
        <DerivedField
          label="Total Package Net Weight (kg)"
          value={totalNet.toLocaleString()}
          derivation="Sum of every allocated quantity × its item's unit weight, across all packages"
        />
        <DerivedField
          label="Total Package Gross Weight (kg)"
          value={totalGross.toLocaleString()}
          derivation="Sum of each package's own box net weight + box weight"
        />
      </div>
    </div>
  )
}
