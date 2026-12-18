import { useFieldArray, useFormContext, useWatch } from 'react-hook-form'
import { Plus, Trash2, TriangleAlert } from 'lucide-react'
import { Label } from '@/components/ui/label'
import { Input } from '@/components/ui/input'
import {
  PAYMENT_TERMS,
  INVOICE_PAYMENT_STATUSES,
  fleetFreight,
  fleetRatePerKg,
  fleetSavings,
  type TruckingDraft,
} from '../../schema'

const selectClass =
  'flex h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink ' +
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50'

const money = (n: number | null) => (n === null ? '—' : n.toFixed(2))


function BillingStep({ name, label }: {
  name: 'billBuiltyStatus' | 'ledgerEntryStatus' | 'billClearanceStatus'
  label: string
}) {
  const { setValue } = useFormContext<TruckingDraft>()
  const value = useWatch<TruckingDraft>({ name }) as string | undefined
  const text = (value ?? '').trim()
  const done = text.toLowerCase() === 'yes'
  const unknown = text !== '' && !done

  return (
    <div className="flex flex-col gap-1">
      <label className="flex items-center gap-2 text-sm text-ink">
        <input
          type="checkbox"
          className="h-4 w-4 rounded border-line text-brand focus-visible:ring-2 focus-visible:ring-brand/50"
          checked={done}
          disabled={unknown}
          onChange={(e) => setValue(name, e.target.checked ? 'Yes' : undefined,
                                    { shouldDirty: true })}
        />
        {label}
      </label>
      {unknown && (
        <span className="flex items-start gap-1.5 pl-6 text-xs text-muted">
          <TriangleAlert size={12} className="mt-0.5 shrink-0 text-warn" aria-hidden />
          Recorded as &ldquo;{text}&rdquo;. Kept as it is — clear it here to tick the box.
        </span>
      )}
    </div>
  )
}

function Derived({ label, value, derivation }: { label: string; value: string; derivation: string }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs text-muted">{label}</span>
      <span className="text-sm font-medium tabular-nums text-ink">{value}</span>
      <span className="text-[10.5px] text-muted">{derivation}</span>
    </div>
  )
}

function InvoiceRow({ index, onRemove, vehicles }: {
  index: number
  onRemove: () => void
  vehicles: TruckingDraft['vehicles']
}) {
  const { register, control, setValue } = useFormContext<TruckingDraft>()
  const picked = useWatch({ control, name: `invoices.${index}.vehicleIds` }) ?? []

  const toggle = (id: string) => {
    const next = picked.includes(id) ? picked.filter((v) => v !== id) : [...picked, id]
    setValue(`invoices.${index}.vehicleIds`, next, { shouldDirty: true })
  }

  return (
    <div className="rounded-lg border border-line bg-canvas-alt/40 p-3">
      <div className="mb-2 flex items-center justify-between">
        <span className="text-xs font-semibold text-muted">Invoice {index + 1}</span>
        <button type="button" onClick={onRemove}
          className="flex items-center gap-1 text-xs text-muted hover:text-risk"
          aria-label={`Remove invoice ${index + 1}`}>
          <Trash2 size={13} aria-hidden /> Remove
        </button>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="flex flex-col gap-1">
          <Label htmlFor={`inv-no-${index}`}>Invoice #</Label>
          <Input id={`inv-no-${index}`} {...register(`invoices.${index}.invoiceNo`)} />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor={`inv-gen-${index}`}>Bill generated</Label>
          <Input id={`inv-gen-${index}`} type="date"
            {...register(`invoices.${index}.billGenerationDate`)} />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor={`inv-sub-${index}`}>Bill submitted</Label>
          <Input id={`inv-sub-${index}`} type="date"
            {...register(`invoices.${index}.billSubmission`)} />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor={`inv-paid-${index}`}>Payment date</Label>
          <Input id={`inv-paid-${index}`} type="date"
            {...register(`invoices.${index}.paymentDate`)} />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor={`inv-by-${index}`}>Payment by</Label>
          <Input id={`inv-by-${index}`} placeholder="BF, DCL, NBL-II…"
            {...register(`invoices.${index}.paymentBy`)} />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor={`inv-amt-${index}`}>Amount (Rs.)</Label>
          <Input id={`inv-amt-${index}`} type="number" step="0.01"
            {...register(`invoices.${index}.amount`, { valueAsNumber: true })} />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor={`inv-st-${index}`}>Payment status</Label>
          <select id={`inv-st-${index}`} className={selectClass}
            {...register(`invoices.${index}.paymentStatus`)}>
            <option value="">Not recorded</option>
            {INVOICE_PAYMENT_STATUSES.map((v) => <option key={v} value={v}>{v}</option>)}
          </select>
        </div>
      </div>

      <div className="mt-3">
        <Label>Vehicles on this invoice</Label>
        {vehicles.length === 0 ? (
          <p className="mt-1 text-xs text-muted">Add a vehicle in Step 2 first.</p>
        ) : (
          <div className="mt-1 flex flex-wrap gap-2">
            {vehicles.map((v) => {
              const id = v.id
              const saved = !!id && /-\d+$/.test(id)
              const on = !!id && picked.includes(id)
              return (
                <button key={id ?? v.vehicleNumber} type="button"
                  disabled={!saved}
                  onClick={() => id && toggle(id)}
                  title={saved ? undefined : 'Save the trip first — this truck has no id yet'}
                  className={[
                    'rounded-full border px-2.5 py-1 text-xs',
                    !saved ? 'cursor-not-allowed border-line text-muted opacity-60'
                      : on ? 'border-brand bg-brand text-on-brand'
                        : 'border-line text-ink hover:border-brand',
                  ].join(' ')}>
                  {v.vehicleNumber || 'Unnamed truck'}
                </button>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}

export function Step3Freight() {
  const { register, control, formState: { errors } } = useFormContext<TruckingDraft>()
  const [vehicles, invoices] = useWatch({ control, name: ['vehicles', 'invoices'] })
  const { fields, append, remove } = useFieldArray({ control, name: 'invoices' })

  const quoted = fleetFreight(vehicles, 'quotedFreight')
  const actual = fleetFreight(vehicles, 'actualFreight')
  const savings = fleetSavings(vehicles)
  const { rate, basis, of } = fleetRatePerKg(vehicles)

  const invoiced = (invoices ?? []).reduce((n, i) => n + (i.amount ?? 0), 0)
  const unpaid = (invoices ?? [])
    .filter((i) => i.paymentStatus === 'Un-Paid')
    .reduce((n, i) => n + (i.amount ?? 0), 0)
  const notInvoiced = actual == null ? null : actual - invoiced

  return (
    <div className="flex flex-col gap-5">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          {/* WHO PAYS, not whether it has been paid. The two were one
              misnamed field until the transporter ledger arrived; whether a
              bill is settled now lives on the invoice below. */}
          <Label htmlFor="paymentTerm">Payment Term</Label>
          <select id="paymentTerm" className={selectClass} {...register('paymentTerm')}>
            {PAYMENT_TERMS.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
          {errors.paymentTerm && <p className="text-xs text-risk">{errors.paymentTerm.message}</p>}
        </div>

        <div className="flex flex-col gap-1.5">
          <Label htmlFor="detention">Detention (Rs.)</Label>
          <Input id="detention" type="number" step="0.01" {...register('detention', { valueAsNumber: true })} />
          {errors.detention && <p className="text-xs text-risk">{errors.detention.message}</p>}
        </div>
      </div>

      <div className="rounded-lg border border-line bg-surface p-4">
        <div className="mb-1 flex items-center justify-between">
          <span className="text-sm font-medium text-ink">Invoices</span>
          <button type="button"
            onClick={() => append({ vehicleIds: [] })}
            className="flex items-center gap-1 rounded-lg border border-line px-2.5 py-1 text-xs text-ink hover:border-brand">
            <Plus size={13} aria-hidden /> Add invoice
          </button>
        </div>
        <p className="mb-3 text-xs text-muted">
          One bill can cover several of this trip&rsquo;s trucks, and one truck can
          carry several bills. Amounts here feed the transporter payment-cycle KPI.
        </p>
        {fields.length === 0 ? (
          <p className="text-xs text-muted">No invoices yet.</p>
        ) : (
          <div className="flex flex-col gap-3">
            {fields.map((f, i) => (
              <InvoiceRow key={f.id} index={i} onRemove={() => remove(i)}
                vehicles={vehicles ?? []} />
            ))}
          </div>
        )}
      </div>

      <div className="rounded-lg border border-line bg-surface p-4">
        <div className="mb-1 flex items-center justify-between">
          <span className="text-sm font-medium text-ink">Billing paperwork</span>
          <span className="text-xs text-muted">Trips IRS pays for</span>
        </div>
        <p className="mb-3 text-xs text-muted">
          Bilty, then the transporter ledger, then clearance for payment. A step left
          unticked counts as outstanding, so a trip billed later reads low until it
          catches up.
        </p>
        <div className="grid gap-3 sm:grid-cols-3">
          <BillingStep name="billBuiltyStatus" label="Bilty received" />
          <BillingStep name="ledgerEntryStatus" label="Ledger entry done" />
          <BillingStep name="billClearanceStatus" label="Bill cleared" />
        </div>
      </div>

      <div className="rounded-lg border border-dashed border-line bg-canvas-alt/40 p-4">
        <div className="mb-3 flex items-center justify-between">
          <span className="text-sm font-medium text-ink">Freight on this trip</span>
          <span className="text-xs text-muted">
            From the {of === 1 ? 'vehicle' : 'vehicles'} in Step 2 · System-generated
          </span>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Derived label="Quoted Freight (Rs.)" value={money(quoted)}
            derivation="Summed over this trip's vehicles" />
          <Derived label="Actual Freight (Rs.)" value={money(actual)}
            derivation="Summed over this trip's vehicles" />
          <Derived label="Savings (Rs.)" value={money(savings)}
            derivation="Quoted − actual, over vehicles carrying both" />
          <Derived
            label="Rate per Kg (Rs.)"
            value={rate === null ? '—' : rate.toFixed(2)}
            derivation={basis && basis < of
              ? `Actual freight ÷ gross weight, over ${basis} of ${of} vehicles`
              : 'Actual freight ÷ gross weight'}
          />
          {/* TWO FIGURES, NAMED APART. One "Outstanding" would have to
              answer two questions, and KPI T14 already uses the word for
              the second — so the trip page and the tile would disagree. */}
          <Derived label="Not invoiced (Rs.)" value={money(notInvoiced)}
            derivation="Actual freight − everything invoiced below" />
          <Derived label="Unpaid (Rs.)" value={money(unpaid)}
            derivation="Amounts on invoices marked Un-Paid" />
        </div>

        <p className="mt-3 text-[10.5px] text-muted">
          A truck is hired once however many jobs ride it, so freight is entered on the
          vehicle. Where a truck carries more than one job, this trip's share is its gross
          weight on that truck over the truck's total.
        </p>
      </div>
    </div>
  )
}
