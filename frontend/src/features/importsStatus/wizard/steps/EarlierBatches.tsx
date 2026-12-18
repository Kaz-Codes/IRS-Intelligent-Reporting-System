import type { ApiConsignment } from '@/lib/api/imports'
import { useBatchContext } from '../BatchContext'

export interface BatchColumn {
  label: string
  value: (b: ApiConsignment) => string
}

const dash = (v: unknown) => (v === null || v === undefined || v === '' ? '—' : String(v))

export const SHIPPING_COLUMNS: BatchColumn[] = [
  { label: 'Route', value: (b) => [b.loading_port?.name, b.delivery_port?.name].filter(Boolean).join(' → ') || '—' },
  { label: 'Mode', value: (b) => dash(b.mode_of_shipment) },
  { label: 'ETD / ETA', value: (b) => [b.etd, b.eta].filter(Boolean).join(' → ') || '—' },
  { label: 'Status', value: (b) => dash(b.current_status) },
]

export const CLEARANCE_COLUMNS: BatchColumn[] = [
  { label: 'GD number', value: (b) => dash(b.gd_number) },
  { label: 'Clearing agent', value: (b) => dash(b.clearing_agent?.name) },
  { label: 'Gate out', value: (b) => dash(b.gate_out_date) },
  { label: 'Free days', value: (b) => dash(b.free_days_allowed) },
]

export function EarlierBatches({ title, columns }: { title: string; columns: BatchColumn[] }) {
  const ctx = useBatchContext()
  const mine = ctx.batchSequence ?? 0

  const earlier = ctx.batches.filter((b) => (b.batch_sequence ?? 0) < mine)

  if (!ctx.isSplit || earlier.length === 0) return null

  return (
    <section className="rounded-xl border border-line bg-canvas-alt">
      <h3 className="border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted">
        {title} — read-only
      </h3>
      <div className="divide-y divide-line">
        {earlier.map((b) => (
          <div key={b.id} className="grid gap-3 px-4 py-3 text-sm sm:grid-cols-5">
            <div>
              <div className="text-[11px] text-muted">Batch</div>
              <div className="font-semibold tabular-nums">{b.consignment_number}</div>
            </div>
            {columns.map((c) => (
              <div key={c.label}>
                <div className="text-[11px] text-muted">{c.label}</div>
                <div>{c.value(b)}</div>
              </div>
            ))}
          </div>
        ))}
      </div>
    </section>
  )
}
