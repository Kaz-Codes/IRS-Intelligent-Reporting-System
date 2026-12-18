import { useFormContext, useWatch } from 'react-hook-form'
import { Label } from '@/components/ui/label'
import { Input } from '@/components/ui/input'
import { packingSavings, seaFreightSavings, hubChargesFor, type LogisticsDraft } from '../../schema'

const EXPORT_COSTS: { name: keyof LogisticsDraft; label: string }[] = [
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

const LOCAL_COSTS: { name: keyof LogisticsDraft; label: string }[] = [
  { name: 'packingCost', label: 'Packing Cost' },
  { name: 'transportationCharges', label: 'Transportation Charges' },
  { name: 'containerDetention', label: 'Container Detention' },
  { name: 'fobCharges', label: 'FOB Charges' },
]

const rs = (v: number) => `Rs. ${v.toFixed(2)}`


function asNumber(value: unknown): number | null {
  if (value === null || value === undefined || value === '') return null
  const n = Number(value)
  return Number.isFinite(n) ? n : null
}


export function Step4Expenditures() {
  const { register, control, formState: { errors } } = useFormContext<LogisticsDraft>()
  const orderType = useWatch({ control, name: 'orderType' })
  const costs = orderType === 'Export' ? EXPORT_COSTS : LOCAL_COSTS

  const typedCosts = costs.filter((c) => c.name !== 'hubCharges')
  const values = useWatch({ control, name: typedCosts.map((c) => c.name) as (keyof LogisticsDraft)[] })
  const packages = useWatch({ control, name: 'packages' }) ?? []
  const jobs = useWatch({ control, name: 'jobs' }) ?? []
  const isExport = orderType === 'Export'
  const hub = isExport ? hubChargesFor(packages, jobs.flatMap((j) => j.items)) : undefined
  const total = (values as (number | undefined)[]).reduce<number>((s, v) => s + (Number(v) || 0), 0)
    + (hub ?? 0)

  const packingCost = useWatch({ control, name: 'packingCost' })
  const quotedPackingCost = useWatch({ control, name: 'quotedPackingCost' })
  const typedPacking = asNumber(packingCost)
  const typedQuoted = asNumber(quotedPackingCost)
  const savings = packingSavings({ quotedPackingCost, packingCost })

  const seaAirFreight = useWatch({ control, name: 'seaAirFreight' })
  const quotedSeaFreight = useWatch({ control, name: 'quotedSeaFreight' })
  const typedSeaAirFreight = asNumber(seaAirFreight)
  const seaFreightSaving = seaFreightSavings({ quotedSeaFreight, seaAirFreight })

  const otherCosts = costs.filter((c) => c.name !== 'packingCost' && c.name !== 'hubCharges')

  return (
    <div className="flex flex-col gap-4">
      {/* Packing — entered in the Packing step, shown here read-only. */}
      <section className="rounded-xl border border-line bg-surface">
        <h3 className="border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted">
          Packing cost
        </h3>
        <div className="grid gap-4 p-4 sm:grid-cols-3">
          <div className="flex flex-col gap-1.5">
            <Label>Packing Cost (Rs.)</Label>
            <div className="flex h-10 w-full items-center rounded-lg border border-line bg-canvas-alt px-3 text-sm tabular-nums text-muted">
              {typedPacking === null ? '—' : rs(typedPacking)}
            </div>
            <p className="text-xs text-muted">Entered in the Packing step (actual packing cost)</p>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label>Quoted (Rs.)</Label>
            <div className="flex h-10 w-full items-center rounded-lg border border-line bg-canvas-alt px-3 text-sm tabular-nums text-muted">
              {typedQuoted === null ? '—' : rs(typedQuoted)}
            </div>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label>{savings !== null && savings < 0 ? 'Overrun' : 'Savings'}</Label>
            <div className={`flex h-10 w-full items-center rounded-lg border border-line bg-canvas-alt px-3 text-sm tabular-nums ${
              savings === null ? 'text-muted' : savings < 0 ? 'text-[var(--color-risk)]' : 'text-[var(--color-healthy)]'}`}>
              {savings === null ? '—' : savings < 0 ? `Over by ${rs(Math.abs(savings))}` : `Saved ${rs(savings)}`}
            </div>
            <p className="text-xs text-muted">Quoted − actual; needs both</p>
          </div>
        </div>
      </section>

      <div className="grid gap-4 sm:grid-cols-2">
        {otherCosts.map(({ name, label }) => (
          <div key={name} className="flex flex-col gap-1.5">
            <Label htmlFor={name}>{label} (Rs.)</Label>
            <Input
              id={name}
              type="number"
              step="0.01"
              {...register(name as keyof LogisticsDraft, { valueAsNumber: true })}
            />
            {errors[name] && <p className="text-xs text-risk">{String(errors[name]?.message)}</p>}
          </div>
        ))}
      </div>

      {/* Quoted sea/air freight — compared against the Sea/Air Freight
          (Actual) row above, never summed into the total (a quote is a
          budget, not a spend). Export only, same as the actual figure
          itself. */}
      {isExport && (
        <section className="rounded-xl border border-line bg-surface">
          <h3 className="border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted">
            Sea/air freight — quoted vs. actual
          </h3>
          <div className="grid gap-4 p-4 sm:grid-cols-3">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="quotedSeaFreight">Quoted (Rs.)</Label>
              <Input id="quotedSeaFreight" type="number" step="0.01"
                {...register('quotedSeaFreight', { valueAsNumber: true })} />
              {errors.quotedSeaFreight && <p className="text-xs text-risk">{String(errors.quotedSeaFreight?.message)}</p>}
            </div>
            <div className="flex flex-col gap-1.5">
              <Label>Actual (Rs.)</Label>
              <div className="flex h-10 w-full items-center rounded-lg border border-line bg-canvas-alt px-3 text-sm tabular-nums text-muted">
                {typedSeaAirFreight === null ? '—' : rs(typedSeaAirFreight)}
              </div>
              <p className="text-xs text-muted">Entered as Sea/Air Freight (Actual) above</p>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label>{seaFreightSaving !== null && seaFreightSaving < 0 ? 'Overrun' : 'Savings'}</Label>
              <div className={`flex h-10 w-full items-center rounded-lg border border-line bg-canvas-alt px-3 text-sm tabular-nums ${
                seaFreightSaving === null ? 'text-muted' : seaFreightSaving < 0 ? 'text-[var(--color-risk)]' : 'text-[var(--color-healthy)]'}`}>
                {seaFreightSaving === null ? '—' : seaFreightSaving < 0 ? `Over by ${rs(Math.abs(seaFreightSaving))}` : `Saved ${rs(seaFreightSaving)}`}
              </div>
              <p className="text-xs text-muted">Quoted − actual; needs both</p>
            </div>
          </div>
        </section>
      )}

      {/* Not typed: HUB is calculated from the batch's gross weight. */}
      {isExport && (
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <Label>HUB Charges (Rs.)</Label>
            <div className="flex h-10 w-full items-center rounded-lg border border-line bg-canvas-alt px-3 text-sm tabular-nums text-muted">
              {hub === undefined ? '—' : rs(hub)}
            </div>
            <p className="text-xs text-muted">Batch gross weight × Rs 1 per kg — calculated</p>
          </div>
        </div>
      )}

      <div className="flex items-center justify-between rounded-lg border border-line bg-canvas-alt px-4 py-3">
        <span className="text-sm font-medium text-ink">Total Expenditure*</span>
        <span className="text-sm font-semibold tabular-nums text-ink">{rs(total)}</span>
      </div>
      <p className="-mt-2 text-xs text-muted">
        *Provisional — sums the {orderType === 'Export' ? 'export' : 'local'} cost lines entered so far,
        packing, HUB and FOB included.
      </p>
    </div>
  )
}
