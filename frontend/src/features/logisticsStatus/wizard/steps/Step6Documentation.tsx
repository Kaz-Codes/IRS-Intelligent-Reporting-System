import { useFormContext } from 'react-hook-form'
import { Label } from '@/components/ui/label'
import { Input } from '@/components/ui/input'
import {
  DOCUMENT_ITEMS, DOCUMENT_STAGES, DOCUMENTATION_STATUSES, type LogisticsDraft,
} from '../../schema'


export function Step6Documentation() {
  const { register } = useFormContext<LogisticsDraft>()

  return (
    <div className="flex flex-col gap-4">
      <section className="rounded-xl border border-line bg-surface">
        <h3 className="border-b border-line px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-ink">
          Bank & payment
        </h3>
        <div className="grid gap-4 p-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="bankName">Bank Name</Label>
            <Input id="bankName" placeholder="e.g. AHB" {...register('bankName')} />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="paymentTerm">Payment Term</Label>
            <Input id="paymentTerm" placeholder="e.g. 100% Advance" {...register('paymentTerm')} />
          </div>
        </div>
      </section>

      {DOCUMENT_STAGES.map(({ stage, label }) => (
        <section key={stage} className="rounded-xl border border-line bg-surface">
          <h3 className="border-b border-line px-4 py-2.5 text-xs font-bold uppercase tracking-wide text-ink">
            {label}
          </h3>
          <div className="divide-y divide-line">
            {DOCUMENT_ITEMS.filter((d) => d.stage === stage).map((d) => (
              <div key={d.key} role="radiogroup" aria-label={d.label}
                className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 py-2.5">
                <span className="text-sm text-ink">{d.label}</span>
                <div className="flex flex-wrap gap-5">
                  {DOCUMENTATION_STATUSES.map((s) => (
                    <label key={s} className="flex cursor-pointer items-center gap-2 text-sm text-ink">
                      <input
                        type="radio"
                        value={s}
                        className="h-4 w-4 accent-brand"
                        {...register(d.key)}
                      />
                      {s}
                    </label>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  )
}
