import { useMemo, useState } from 'react'
import { useFormContext, useWatch } from 'react-hook-form'
import { createBatchApi, type BatchNumbering } from '@/lib/api/imports'
import { ApiError } from '@/lib/api/client'
import { Button } from '@/components/ui/button'
import { useBatchContext } from '../BatchContext'
import type { ConsignmentDraft } from '../../schema'

function n(v: string | number | null | undefined): number {
  if (v === null || v === undefined || v === '') return 0
  const x = typeof v === 'number' ? v : Number(v)
  return Number.isFinite(x) ? x : 0
}


function qty(v: string | number | null | undefined, unit: string | null): string {
  const s = n(v).toFixed(3).replace(/\.?0+$/, '')
  return unit ? `${s} ${unit}` : s
}

export function AllocationPanel() {
  const { watch, setValue, control } = useFormContext<ConsignmentDraft>()
  const draftItems = useWatch({ control, name: 'items' }) ?? []
  const ctx = useBatchContext()
  const [creating, setCreating] = useState(false)
  const [openingConfirm, setOpeningConfirm] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [confirm, setConfirm] = useState(false)
  const [result, setResult] = useState<BatchNumbering | null>(null)
  const [draftAlloc, setDraftAlloc] = useState<Record<number, string>>({})

  const number = watch('consignmentNumber') || 'this consignment'
  const systemId = watch('systemId')

  const rows = ctx.allocation

  const siblingAllocated = useMemo(() => {
    const totals: Record<number, number> = {}
    for (const batch of ctx.batches) {
      if (String(batch.id) === systemId) continue
      for (const item of batch.items ?? []) {
        if (item.is_deleted || item.order_item_id == null) continue
        totals[item.order_item_id] = (totals[item.order_item_id] ?? 0) + n(item.quantity)
      }
    }
    return totals
  }, [ctx.batches, systemId])

  const liveRows = useMemo(() => rows.map((r) => {
    const idx = draftItems.findIndex((it) => it?.orderItemId === r.order_item_id)
    const mine = idx >= 0 ? draftItems[idx] : null
    const ordered = n(mine?.orderedQuantity ?? r.ordered_quantity)
    const allocated = (siblingAllocated[r.order_item_id] ?? 0) + n(mine?.quantity)
    const outstanding = ordered - allocated
    return { r, idx, mine, ordered, allocated, outstanding }
  }), [rows, draftItems, siblingAllocated])

  const pending = useMemo(
    () => liveRows.filter((lr) => lr.outstanding > 1e-6),
    [liveRows],
  )

  const willRenumber = !ctx.isSplit && ctx.batches.length === 1
  const founding = ctx.batches[0]?.consignment_number ?? number
  const base = founding.split('-')[0]
  const nextSeq = ctx.batches.length + 1

  async function openBatchDialog() {
    setError(null)
    setResult(null)
    setOpeningConfirm(true)
    try {
      const ok = await ctx.requestSave()
      if (ok) setConfirm(true)
    } finally {
      setOpeningConfirm(false)
    }
  }

  async function create() {
    const allocations = pending
      .map((lr) => ({
        order_item_id: lr.r.order_item_id,
        quantity: Number(draftAlloc[lr.r.order_item_id] ?? lr.outstanding.toFixed(3)),
      }))
      .filter((a) => a.quantity > 0)

    if (allocations.length === 0) {
      setError('Enter a quantity for at least one item.')
      return
    }

    setCreating(true)
    setError(null)
    try {
      const res = await createBatchApi(watch('systemId'), allocations)
      setResult(res.numbering)
      setConfirm(false)
      setDraftAlloc({})
      ctx.refresh()

      const mine = res.numbering.batches.find(
        (b) => String(b.consignment_id) === String(watch('systemId')),
      )
      if (mine) setValue('consignmentNumber', mine.consignment_number, { shouldDirty: false })
    } catch (e) {
      setError(e instanceof ApiError ? e.message : 'Could not create the batch')
    } finally {
      setCreating(false)
    }
  }

  if (rows.length === 0) return null

  return (
    <section className="rounded-xl border border-line bg-surface">
      <h3 className="flex items-center justify-between border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted">
        <span>Allocation — what this order bought, and where it has gone</span>
        {pending.length > 0 && (
          <span className="rounded-full bg-[var(--color-watch)]/15 px-2 py-0.5 text-[11px] font-medium normal-case text-[var(--color-watch)]">
            {pending.length} item{pending.length > 1 ? 's' : ''} pending allocation
          </span>
        )}
      </h3>

      <p className="border-b border-line px-4 py-2 text-xs text-muted">
        <span className="font-medium text-ink">Ordered</span> is set on Step 1
        and is what the order is for. <span className="font-medium text-ink">This batch</span> is
        how much of it this shipment carries — lower it to leave the rest for a
        later arrival. <span className="font-medium text-ink">Allocated</span> and{' '}
        <span className="font-medium text-ink">Outstanding</span> update as you
        type, counting every other batch's own share plus this one.
      </p>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-sm">
          <thead className="bg-canvas-alt text-xs text-muted">
            <tr>
              <th className="px-3 py-2 text-left font-medium">Item</th>
              <th className="px-3 py-2 text-right font-medium">Ordered</th>
              <th className="px-3 py-2 text-right font-medium">This batch</th>
              <th className="px-3 py-2 text-right font-medium">Allocated</th>
              <th className="px-3 py-2 text-right font-medium">Outstanding</th>
            </tr>
          </thead>
          <tbody>
            {liveRows.map(({ r, idx, mine, ordered, allocated, outstanding }) => (
              <tr key={r.order_item_id} className="border-t border-line">
                <td className="px-3 py-2">
                  {r.item || <span className="text-muted">Unnamed item</span>}
                  {r.item_code && <div className="text-[11px] text-muted">{r.item_code}</div>}
                </td>
                <td className="px-3 py-2 text-right tabular-nums">
                  {/* LIVE: Step 1 is what edits `orderedQuantity` now
                      (Step1Consignment.tsx), so this reads the same form
                      field rather than waiting on a save+refetch. */}
                  {qty(ordered, r.unit_of_measurement)}
                </td>
                <td className="px-3 py-2 text-right">
                  {mine ? (
                    <input
                      type="number" min="0" step="any"
                      aria-label={`Quantity of ${r.item || 'this item'} in this batch`}
                      className="w-28 rounded border border-line bg-canvas px-2 py-1 text-right tabular-nums"
                      value={mine.quantity ?? ''}
                      onChange={(e) => {
                        const next = e.target.value === '' ? undefined : Number(e.target.value)
                        setValue(`items.${idx}.quantity`, next, { shouldDirty: true })
                      }}
                    />
                  ) : (
                    <span className="text-xs text-muted">not on this batch</span>
                  )}
                </td>
                {/* LIVE: every other batch's own quantity (from ctx.batches)
                    plus this batch's current, in-progress quantity — see the
                    module comment and `siblingAllocated` above. */}
                <td className="px-3 py-2 text-right tabular-nums">
                  {qty(allocated, r.unit_of_measurement)}
                </td>
                <td className={`px-3 py-2 text-right tabular-nums ${outstanding > 1e-6 ? 'font-semibold text-[var(--color-watch)]' : 'text-muted'}`}>
                  {qty(outstanding, r.unit_of_measurement)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* SIBLINGS. Read-only, and present even when there is only one, so the
          screen reads the same before and after a split. */}
      {ctx.batches.length > 0 && (
        <div className="border-t border-line px-4 py-3">
          <div className="mb-2 text-xs font-medium text-muted">Batches on this order</div>
          <div className="flex flex-wrap gap-2">
            {ctx.batches.map((b) => (
              <div
                key={b.id}
                className={`rounded-lg border px-3 py-2 text-xs ${
                  String(b.id) === watch('systemId')
                    ? 'border-brand bg-brand/5' : 'border-line'
                }`}
              >
                <div className="font-semibold tabular-nums">{b.consignment_number}</div>
                <div className="text-muted">{b.current_status || 'No status'}</div>
                <div className="text-muted">{b.etd ? `ETD ${b.etd}` : 'No ETD yet'}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3 border-t border-line px-4 py-3">
        <Button
          type="button"
          variant="outline"
          disabled={pending.length === 0 || creating || openingConfirm}
          onClick={() => void openBatchDialog()}
        >
          {openingConfirm ? 'Saving…' : 'Create next batch'}
        </Button>
        <span className="text-xs text-muted">
          {pending.length === 0
            ? 'Everything this order bought is allocated to a batch.'
            : 'The outstanding quantity becomes a new arrival on this order.'}
        </span>
      </div>

      {error && (
        <div className="border-t border-line px-4 py-3 text-sm text-[var(--color-late)]">{error}</div>
      )}

      {/* WHAT ACTUALLY HAPPENED, after the fact, from the API's own numbering
          block rather than from diffing two fetches (§3.5a). */}
      {result && (
        <div className="border-t border-line px-4 py-3 text-sm">
          <div className="font-medium text-ink">Batch created.</div>
          <ul className="mt-1 space-y-0.5 text-xs text-muted">
            {result.batches.map((b) => (
              <li key={b.consignment_id} className="tabular-nums">
                {b.previous_consignment_number
                  ? <>{b.previous_consignment_number} is now <span className="font-semibold text-ink">{b.consignment_number}</span></>
                  : <>{b.consignment_number} — new</>}
              </li>
            ))}
          </ul>
        </div>
      )}

      {confirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-lg rounded-xl border border-line bg-surface p-5 shadow-xl">
            <h4 className="text-base font-semibold text-ink">Create the next batch?</h4>

            {/* THE RENUMBERING WARNING, WITH THE NUMBERS IN IT.
                "Numbers may change" is a dialog people click through; showing
                177 becoming 177-1 is the thing that makes an operator stop and
                think about the paperwork they have already issued. */}
            {willRenumber ? (
              <p className="mt-2 rounded-lg bg-[var(--color-watch)]/10 px-3 py-2 text-sm text-ink">
                This renames the consignment you are looking at.
                <span className="mt-1 block font-semibold tabular-nums">
                  {base} → {base}-1
                </span>
                <span className="block text-xs text-muted">
                  The new batch will be {base}-{nextSeq}. Anything already issued
                  quoting {base} will need the suffix. Numbers are permanent —
                  deleting a batch later does not give {base} back.
                </span>
              </p>
            ) : (
              <p className="mt-2 text-sm text-muted">
                This order has already split, so no existing number changes. The
                new batch will be <span className="font-semibold tabular-nums text-ink">{base}-{nextSeq}</span>.
              </p>
            )}

            <div className="mt-3 space-y-2">
              <div className="text-xs font-medium text-muted">How much goes into it?</div>
              {pending.map(({ r, outstanding }) => (
                <label key={r.order_item_id} className="flex items-center justify-between gap-3 text-sm">
                  <span className="truncate">{r.item || `Order line ${r.order_item_id}`}</span>
                  <span className="flex items-center gap-2">
                    <input
                      type="number"
                      min="0"
                      step="any"
                      className="w-28 rounded border border-line bg-canvas px-2 py-1 text-right tabular-nums"
                      value={draftAlloc[r.order_item_id] ?? String(Number(outstanding.toFixed(3)))}
                      onChange={(e) => setDraftAlloc((d) => ({ ...d, [r.order_item_id]: e.target.value }))}
                    />
                    <span className="w-10 text-xs text-muted">{r.unit_of_measurement}</span>
                  </span>
                </label>
              ))}
              <div className="text-[11px] text-muted">
                Defaults to everything outstanding. The server refuses more than
                the order has left.
              </div>
            </div>

            {error && <div className="mt-3 text-sm text-[var(--color-late)]">{error}</div>}

            <div className="mt-4 flex justify-end gap-2">
              <Button type="button" variant="ghost" onClick={() => setConfirm(false)} disabled={creating}>
                Cancel
              </Button>
              <Button type="button" onClick={() => void create()} disabled={creating}>
                {creating ? 'Creating…' : willRenumber ? `Create ${base}-${nextSeq} and rename ${base}` : `Create ${base}-${nextSeq}`}
              </Button>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}
