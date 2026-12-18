import { useState } from 'react'
import { useFormContext, useFieldArray, useWatch, Controller, type Control, type UseFormRegister, type FieldErrors } from 'react-hook-form'
import { Label } from '@/components/ui/label'
import { Input } from '@/components/ui/input'
import { SearchableSelect, NotInMasterNote } from '@/components/ui/SearchableSelect'
import { fetchCustomers } from '@/lib/api/masters'
import { checkMoExists } from '@/lib/api/logistics'
import { useMasterOptions, toOptions, isKnownMasterValue } from '@/lib/api/useMasterOptions'
import { ApiError } from '@/lib/api/client'
import { uuid } from '@/lib/uuid'
import {
  ORDER_TYPES, DEPARTMENTS, SHIPMENT_MODES, INCOTERMS, emptyJob, emptyJobItem,
  jobPendingFields, jobQuantity, jobNetWeight, itemUnitWeight, blockNegativeKeyDown,
  type LogisticsDraft, type LogisticsJob, type LogisticsJobItem,
} from '../../schema'
import { parseLogisticsImportFile, ExcelImportError } from '../excelImport'
import { useLogisticsBatch } from '../LogisticsBatchContext'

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


function JobItemBlock({ jobIndex, itemIndex, control, register, errors, remove, canRemove }: {
  jobIndex: number
  itemIndex: number
  control: Control<LogisticsDraft>
  register: UseFormRegister<LogisticsDraft>
  errors: FieldErrors<LogisticsDraft>
  remove: (index: number) => void
  canRemove: boolean
}) {
  const [collapsed, setCollapsed] = useState(true)
  const item = useWatch({ control, name: `jobs.${jobIndex}.items.${itemIndex}` }) as LogisticsJobItem | undefined
  const unitWeight = item ? itemUnitWeight(item) : undefined
  const itemErrors = errors.jobs?.[jobIndex]?.items?.[itemIndex]

  return (
    <div className="rounded-md border border-line/50 bg-canvas-alt/40">
      <div
        className="flex cursor-pointer items-center gap-2 px-2 py-1.5"
        onClick={() => setCollapsed((c) => !c)}
      >
        <span className={`inline-block text-[10px] text-muted transition-transform ${collapsed ? '' : 'rotate-90'}`}>▶</span>
        <span className="truncate text-xs font-medium">{item?.itemName || 'Not named'}</span>
        {item?.quantity != null && <span className="text-[11px] text-muted">qty {item.quantity}</span>}
        <button
          type="button"
          onClick={(e) => { e.stopPropagation(); remove(itemIndex) }}
          disabled={!canRemove}
          className="ml-auto h-6 w-6 shrink-0 rounded border border-line text-muted hover:border-risk hover:text-risk disabled:opacity-35"
          title="Remove item"
        >×</button>
      </div>

      {!collapsed && (
        <div className="grid items-end gap-2 border-t border-line/50 p-2 sm:grid-cols-2 lg:grid-cols-4">
          <div className="flex flex-col gap-1 lg:col-span-2">
            <Label htmlFor={`jobs.${jobIndex}.items.${itemIndex}.itemName`}>Item Name</Label>
            <Input id={`jobs.${jobIndex}.items.${itemIndex}.itemName`} {...register(`jobs.${jobIndex}.items.${itemIndex}.itemName`)} />
            {itemErrors?.itemName && <p className="text-xs text-risk">{itemErrors.itemName.message}</p>}
          </div>

          <div className="flex flex-col gap-1">
            <Label htmlFor={`jobs.${jobIndex}.items.${itemIndex}.quantity`}>Quantity</Label>
            <Input
              id={`jobs.${jobIndex}.items.${itemIndex}.quantity`}
              type="number"
              step="1"
              min="0"
              onKeyDown={blockNegativeKeyDown}
              {...register(`jobs.${jobIndex}.items.${itemIndex}.quantity`)}
            />
            {itemErrors?.quantity && <p className="text-xs text-risk">{itemErrors.quantity.message}</p>}
          </div>

          <div className="flex flex-col gap-1">
            <Label htmlFor={`jobs.${jobIndex}.items.${itemIndex}.netWeight`}>Net Weight (kg)</Label>
            <Input id={`jobs.${jobIndex}.items.${itemIndex}.netWeight`} type="number" step="0.01" {...register(`jobs.${jobIndex}.items.${itemIndex}.netWeight`)} />
          </div>

          <DerivedField
            label="Unit Weight (kg)"
            value={unitWeight != null ? unitWeight.toLocaleString() : '—'}
            derivation="Net weight ÷ quantity"
          />
        </div>
      )}
    </div>
  )
}


function JobItemsSection({ jobIndex, control, register, errors }: {
  jobIndex: number
  control: Control<LogisticsDraft>
  register: UseFormRegister<LogisticsDraft>
  errors: FieldErrors<LogisticsDraft>
}) {
  const { fields, append, remove } = useFieldArray({ control, name: `jobs.${jobIndex}.items` })

  return (
    <div className="space-y-2 border-t border-line/60 bg-surface p-3">
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-semibold uppercase tracking-wide text-muted">Items in this job</span>
        <span className="text-xs text-muted">{fields.length} item{fields.length === 1 ? '' : 's'}</span>
      </div>

      {fields.map((f, j) => (
        <JobItemBlock
          key={f.id}
          jobIndex={jobIndex}
          itemIndex={j}
          control={control}
          register={register}
          errors={errors}
          remove={remove}
          canRemove={fields.length > 1}
        />
      ))}

      <button
        type="button"
        onClick={() => append(emptyJobItem(`jobitem-${uuid()}`))}
        className="rounded-lg border border-line px-3 py-1.5 text-xs hover:border-muted"
      >
        + Add item
      </button>
    </div>
  )
}


function JobBlock({
  jobIndex, control, register, errors, remove, canRemove,
}: {
  jobIndex: number
  control: Control<LogisticsDraft>
  register: UseFormRegister<LogisticsDraft>
  errors: FieldErrors<LogisticsDraft>
  remove: (index: number) => void
  canRemove: boolean
}) {
  const [collapsed, setCollapsed] = useState(true)
  const job = useWatch({ control, name: `jobs.${jobIndex}` }) as LogisticsJob | undefined
  const pending = job ? jobPendingFields(job) : []
  const quantity = job ? jobQuantity(job) : 0
  const netWeight = job ? jobNetWeight(job) : 0

  return (
    <div className="rounded-lg border border-line bg-canvas-alt/40">
      <div
        className="flex cursor-pointer items-center gap-2 border-b border-line/60 px-3 py-2"
        onClick={() => setCollapsed((c) => !c)}
      >
        <span className={`inline-block text-[10px] text-muted transition-transform ${collapsed ? '' : 'rotate-90'}`}>▶</span>
        <span className="text-[11px] font-semibold uppercase tracking-wide text-muted">Job {jobIndex + 1}</span>
        <span className="truncate text-[13px] font-medium">{job?.componentDetail || 'Not named yet'}</span>
        <span className="ml-auto" />
        {pending.length > 0
          ? <span className="cursor-help rounded border border-[var(--color-watch)]/30 bg-[var(--color-watch-bg)] px-1.5 py-0.5 text-[10.5px] text-[var(--color-watch)]" title={`Still to add: ${pending.join(', ')}`}>{pending.length} pending</span>
          : <span className="rounded border border-[var(--color-healthy)]/30 bg-[var(--color-healthy-bg)] px-1.5 py-0.5 text-[10.5px] text-[var(--color-healthy)]">Complete</span>}
        <button
          type="button"
          onClick={(e) => { e.stopPropagation(); remove(jobIndex) }}
          disabled={!canRemove}
          className="ml-1 h-6 w-6 rounded border border-line text-muted hover:border-risk hover:text-risk disabled:opacity-35"
          title="Remove job"
        >×</button>
      </div>

      {!collapsed && (
        <>
          <div className="grid gap-3 p-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`jobs.${jobIndex}.jobNo`}>Job #</Label>
              <Input id={`jobs.${jobIndex}.jobNo`} {...register(`jobs.${jobIndex}.jobNo`)} />
            </div>

            <div className="flex flex-col gap-1.5 sm:col-span-1 lg:col-span-3">
              <Label htmlFor={`jobs.${jobIndex}.componentDetail`}>Component Detail</Label>
              <Input id={`jobs.${jobIndex}.componentDetail`} {...register(`jobs.${jobIndex}.componentDetail`)} />
              {errors.jobs?.[jobIndex]?.componentDetail && <p className="text-xs text-risk">{errors.jobs[jobIndex]?.componentDetail?.message}</p>}
            </div>

            <DerivedField
              label="Quantity"
              value={String(quantity)}
              derivation="Count of items in this job"
            />

            <DerivedField
              label="Net Weight (kg)"
              value={netWeight ? netWeight.toLocaleString() : '—'}
              derivation="Sum of item net weights"
            />
          </div>

          <JobItemsSection jobIndex={jobIndex} control={control} register={register} errors={errors} />
        </>
      )}
    </div>
  )
}


export function Step1Order() {
  const { register, control, setValue, formState: { errors } } = useFormContext<LogisticsDraft>()
  const { isFounding, isSplit } = useLogisticsBatch()
  const orderType = useWatch({ control, name: 'orderType' })
  const isExport = orderType === 'Export'
  const customerName = useWatch({ control, name: 'customerName' })
  const { rows: customers, loading: customersLoading } = useMasterOptions(fetchCustomers)

  const { fields, append, remove, replace: replaceJobs } = useFieldArray({ control, name: 'jobs' })

  const importedFromExcel = useWatch({ control, name: 'importedFromExcel' })
  const [importState, setImportState] = useState<'idle' | 'loading'>('idle')
  const [importError, setImportError] = useState<string | null>(null)
  const [importWarning, setImportWarning] = useState<string | null>(null)

  async function handleFileSelected(file: File) {
    setImportState('loading')
    setImportError(null)
    setImportWarning(null)
    try {
      const parsed = await parseLogisticsImportFile(file)

      const { exists } = await checkMoExists(parsed.moNo)
      if (exists) {
        setImportError(`MO ${parsed.moNo} already has an order — this looks like a duplicate file.`)
        setImportState('idle')   // re-enable — nothing was imported
        return
      }

      setValue('moNo', parsed.moNo, { shouldDirty: true })
      if (parsed.orderType) setValue('orderType', parsed.orderType as LogisticsDraft['orderType'], { shouldDirty: true })
      if (parsed.department) setValue('department', parsed.department as LogisticsDraft['department'], { shouldDirty: true })
      if (parsed.shipmentMode) setValue('shipmentMode', parsed.shipmentMode as LogisticsDraft['shipmentMode'], { shouldDirty: true })
      if (parsed.incoterm) setValue('incoterm', parsed.incoterm as LogisticsDraft['incoterm'], { shouldDirty: true })
      if (parsed.customerName) setValue('customerName', parsed.customerName, { shouldDirty: true })
      if (parsed.originCountry) setValue('originCountry', parsed.originCountry, { shouldDirty: true })
      if (parsed.originCity) setValue('originCity', parsed.originCity, { shouldDirty: true })
      replaceJobs(parsed.jobs.map((job) => ({
        ...emptyJob(`job-${uuid()}`),
        jobNo: job.jobNo ?? '',
        componentDetail: job.componentDetail ?? '',
        items: (job.items.length ? job.items : [{ itemName: null, quantity: null }]).map((item) => ({
          ...emptyJobItem(`jobitem-${uuid()}`),
          itemName: item.itemName ?? '',
          quantity: item.quantity ?? undefined,
        })),
      })))

      setValue('importedFromExcel', true, { shouldDirty: true })   // permanently disables the control below
      if (parsed.warnings.length > 0) setImportWarning(parsed.warnings.join(' '))
      setImportState('idle')
    } catch (err) {
      setImportError(
        err instanceof ExcelImportError || err instanceof ApiError
          ? err.message
          : 'Could not read this file.'
      )
      setImportState('idle')   // re-enable — nothing was imported, this was a parse/check failure
    }
  }

  return (
    <div className="space-y-5">
      {!isFounding && (
        <div className="rounded-lg border border-[var(--color-watch)]/30 bg-[var(--color-watch-bg)] px-3.5 py-2.5 text-sm text-[var(--color-watch)]">
          Order details, jobs and items are shared across every batch of this order.
          This step can be changed only from the founding batch{isSplit ? '' : ' once this order splits'}.
        </div>
      )}
      {/* order-level fields */}
      <section className="rounded-xl border border-line bg-surface">
        <h3 className="border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted">
          Order details — applies to the whole order
        </h3>
        <fieldset disabled={!isFounding} className="min-w-0">

        {/* Excel import — an ADDITIONAL way to fill this step, not a
            replacement for the form below. Every field it sets stays fully
            editable afterward. Importing a second file into an in-progress
            order isn't supported: once one succeeds, this control disables
            for the rest of the wizard session. */}
        <div className="flex flex-col gap-1.5 border-b border-line px-4 py-3">
          <div className="flex items-center gap-3">
            <input
              type="file"
              accept=".xlsx,.xls"
              id="logistics-import-file"
              className="hidden"
              disabled={importState === 'loading' || importedFromExcel}
              onChange={(e) => {
                const file = e.target.files?.[0]
                e.target.value = ''   // allow re-selecting the same filename after an error
                if (file) void handleFileSelected(file)
              }}
            />
            <label
              htmlFor="logistics-import-file"
              className={`rounded-lg border border-line px-3 py-1.5 text-xs ${
                importState === 'loading' || importedFromExcel
                  ? 'cursor-not-allowed opacity-50'
                  : 'cursor-pointer hover:border-muted'
              }`}
            >
              {importState === 'loading' ? 'Reading file…' : importedFromExcel ? 'Imported from Excel' : 'Import from Excel'}
            </label>
            <span className="text-[11px] text-muted">
              {importedFromExcel
                ? 'Fields below stay fully editable.'
                : 'Optional — fills the fields below from a file instead of typing them in.'}
            </span>
          </div>
          {importError && <p className="text-xs text-risk">{importError}</p>}
          {importWarning && (
            <p className="text-xs text-[var(--color-watch)]">Imported with warnings: {importWarning}</p>
          )}
        </div>

        <div className="grid gap-4 p-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="orderType">Order Type</Label>
            <select id="orderType" className={selectClass} {...register('orderType')}>
              {ORDER_TYPES.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
            {errors.orderType && <p className="text-xs text-risk">{errors.orderType.message}</p>}
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="department">Department</Label>
            <select id="department" className={selectClass} {...register('department')}>
              {DEPARTMENTS.map((d) => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
            {errors.department && <p className="text-xs text-risk">{errors.department.message}</p>}
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="shipmentMode">Shipment Mode</Label>
            <select id="shipmentMode" className={selectClass} {...register('shipmentMode')}>
              {SHIPMENT_MODES.map((m) => (
                <option key={m} value={m}>{m}</option>
              ))}
            </select>
            <p className="text-[11px] text-muted">EFS = Export Facilitation Scheme · Regular = duty-paid</p>
          </div>

          {/* Origin: country for exports; city + province for local. */}
          {isExport ? (
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="originCountry">Customer Origin — Country</Label>
              <Input id="originCountry" placeholder="e.g. United Arab Emirates" {...register('originCountry')} />
              {errors.originCountry && <p className="text-xs text-risk">{errors.originCountry.message}</p>}
            </div>
          ) : (
            <>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="originCity">Customer Origin — City</Label>
                <Input id="originCity" placeholder="e.g. Lahore" {...register('originCity')} />
                {errors.originCity && <p className="text-xs text-risk">{errors.originCity.message}</p>}
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="originProvince">Customer Origin — Province</Label>
                <Input id="originProvince" placeholder="e.g. Punjab" {...register('originProvince')} />
                {errors.originProvince && <p className="text-xs text-risk">{errors.originProvince.message}</p>}
              </div>
            </>
          )}

          <div className="flex flex-col gap-1.5">
            {/* Customer master, with FREE TEXT DELIBERATELY STILL ALLOWED —
                this is the field the whole "don't destroy legacy data" rule
                was written for. All 1,424 loaded orders carry only a
                customer_name; the master was seeded from those names later
                and 67 of them are still unverified duplicates-by-spelling
                ("CHERAT CEMENT" vs "CHERAT CEMENT LTD."), so an existing
                order can easily hold a name the master does not match.
                The order stores BOTH columns: the wizard keeps sending the
                NAME, and helpers.resolve_customer_id re-derives customer_id
                from it on create, update and revert — leaving it NULL rather
                than minting a master row from a typo. Restricting this field
                would make those orders unsaveable. */}
            <Label htmlFor="customerName">Customer Name</Label>
            <Controller
              control={control}
              name="customerName"
              render={({ field }) => (
                <SearchableSelect
                  id="customerName"
                  value={field.value ?? ''}
                  onChange={field.onChange}
                  options={toOptions(customers)}
                  allowFreeText
                  disabled={customersLoading}
                  placeholder={customersLoading ? 'Loading customers…' : 'Search or type a customer…'}
                  emptyMessage="No matching customer — it will be kept as typed"
                />
              )}
            />
            {!customersLoading && !isKnownMasterValue(customers, customerName) && (
              <NotInMasterNote master="customer master" stored="text" />
            )}
            {errors.customerName && <p className="text-xs text-risk">{errors.customerName.message}</p>}
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="moNo">MO No. <span className="font-normal text-muted">(optional)</span></Label>
            <Input id="moNo" placeholder="Marketing/Manufacturing Order no." {...register('moNo')} />
            <p className="text-xs text-muted">
              Shared by every batch of this order — the "Create New Batch" action on the
              list/detail page splits an order, not a matching MO number typed twice.
            </p>
          </div>

          <div className="flex flex-col gap-1.5">
            <Label htmlFor="incoterm">Incoterm <span className="font-normal text-muted">(optional)</span></Label>
            <select id="incoterm" className={selectClass} {...register('incoterm')}>
              <option value="">Select…</option>
              {INCOTERMS.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </div>
        </div>
        </fieldset>

        {/* Per BATCH — deliberately outside the founding-only fieldset. */}
        <div className="grid gap-4 border-t border-line p-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="firstRfdDate">First RFD Date</Label>
            <Input id="firstRfdDate" type="date" {...register('firstRfdDate')} />
            <p className="text-[11px] text-muted">
              The ready date first committed — packing and marketing delays are measured from it.
            </p>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="actualRfdDate">Actual RFD Date</Label>
            <Input id="actualRfdDate" type="date" {...register('actualRfdDate')} />
            <p className="text-[11px] text-muted">
              When it was actually ready.
            </p>
          </div>
          <p className="text-[11px] text-muted sm:col-span-2">
            Both are this batch's own — editable on every batch; changing them here never changes another batch.
          </p>
        </div>
      </section>

      <fieldset disabled={!isFounding} className="min-w-0 space-y-5">

      {/* jobs, each with its own nested items */}
      <section className="rounded-xl border border-line bg-surface">
        <h3 className="border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted">
          Jobs — each job can hold several items
        </h3>

        <div className="space-y-3 p-4">
          {fields.map((f, i) => (
            <JobBlock
              key={f.id}
              jobIndex={i}
              control={control}
              register={register}
              errors={errors}
              remove={remove}
              canRemove={fields.length > 1}
            />
          ))}

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => append({ ...emptyJob(`job-${uuid()}`), items: [emptyJobItem(`jobitem-${uuid()}`)] })}
              className="rounded-lg border border-line px-3 py-1.5 text-xs hover:border-muted"
            >
              + Add job
            </button>
            <span className="text-xs text-muted">{fields.length} job{fields.length === 1 ? '' : 's'}</span>
          </div>
        </div>
      </section>

      {/* customer note — its own section, separate from the header grid
          above since it's a single free-text field rather than another
          short attribute alongside department/customer/incoterm etc. */}
      <section className="rounded-xl border border-line bg-surface">
        <h3 className="border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted">
          Customer Note
        </h3>
        <div className="p-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="customerNote">Note <span className="font-normal text-muted">(optional)</span></Label>
            <textarea
              id="customerNote"
              rows={3}
              placeholder="Anything about this customer worth flagging for whoever handles this order next…"
              className="flex w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink outline-none focus-visible:ring-2 focus-visible:ring-brand/50"
              {...register('customerNote')}
            />
          </div>
        </div>
      </section>
      </fieldset>
    </div>
  )
}
