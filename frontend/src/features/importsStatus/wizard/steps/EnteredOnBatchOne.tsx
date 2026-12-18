import type { ReactNode } from 'react'
import { useBatchContext } from '../BatchContext'


export function EnteredOnBatchOne({ what, children }: { what: string; children: ReactNode }) {
  const ctx = useBatchContext()
  const readOnly = ctx.isSplit && !ctx.isFoundingBatch
  const first = ctx.batches[0]?.consignment_number

  if (!readOnly) return <>{children}</>

  return (
    <div className="space-y-5">
      <div className="rounded-lg border border-line bg-canvas-alt px-3.5 py-2.5 text-sm">
        <span className="font-medium text-ink">{what} is entered once, on the order.</span>{' '}
        <span className="text-muted">
          These values were set on batch{first ? ` ${first}` : ' 1'} and are shared by every
          batch of this order, so they are shown here rather than re-entered.
          {first && <> To change them, open batch <span className="font-medium text-ink">{first}</span>.</>}
        </span>
      </div>
      {/* One attribute disables every control inside, including ones added
          later — which is the property that keeps this correct as the step
          grows. */}
      <fieldset disabled className="space-y-5 opacity-90">
        {children}
      </fieldset>
    </div>
  )
}
