import { TriangleAlert } from 'lucide-react'
import { MetricInfo, type MetricHelp } from '@/components/MetricInfo'
import type { ShaftTableRow } from '@/lib/api/importsDashboard'


function day(value: string | null): string {
  if (!value) return '—'
  return new Date(value).toLocaleDateString('en-GB', {
    day: '2-digit', month: 'short', year: '2-digit',
  })
}


function qty(value: number | null): string {
  if (value === null || value === undefined) return '—'
  const n = Number(value)
  return Number.isInteger(n) ? n.toLocaleString() : n.toLocaleString(undefined, { maximumFractionDigits: 3 })
}


const COLUMN_HELP: Record<string, MetricHelp> = {
  'Quantity (pcs)': {
    what: 'How many shafts this line is for.',
    how: 'The line’s own quantity, which counts PIECES on every shaft line.',
    differs: 'The unit is in the header rather than the cells on purpose. The stored unit names the PRICING unit on some lines — 20 of them say “Ton” while the quantity still counts pieces — so printing it per row would contradict the totals above, which count pieces throughout.',
  },
  'Previous ETA': {
    what: 'What the port ETA was before it was last revised.',
    how: 'The most recent row in the consignment’s ETA revision history, port ETA only. It is a property of the CONSIGNMENT, not of this line, so every line of one consignment shows the same pair.',
    differs: 'Usually blank: an ETA has to have actually been changed for there to be a previous one, and most consignments have never been revised. A blank means "never revised", not "unknown".',
  },
  'Latest ETA': {
    what: 'The current port ETA — when the goods are expected to reach the port.',
    how: 'The consignment’s own `eta`. Per consignment, like Previous ETA, and the only ETA this system has ever recorded a revision of.',
    differs: 'ETA Works, the next column, is a different date: arrival at the factory. It is the date the delay figure and every reporting window on this screen are measured on.',
  },
  'ETA Works': {
    what: 'When this line is expected to arrive at the factory.',
    how: 'The line’s own ETA Works where it has one, otherwise its consignment’s. This is the date the delay below is measured from.',
    differs: 'Unlike the two ETA columns before it, this is PER LINE — the rows sharing a payment reference do not all arrive together.',
  },
  Remarks: {
    what: 'The note somebody left on this consignment.',
    how: 'The consignment’s own `remarks` field. There is no per-line remarks column anywhere in the system, so this repeats down every line of the same consignment.',
    differs: 'It is a note about the shipment, not about this shaft line specifically.',
  },
}

function Header({ label, align = 'left' }: { label: string; align?: 'left' | 'right' }) {
  const help = COLUMN_HELP[label]
  return (
    <th
      scope="col"
      className={`whitespace-nowrap px-3 py-2 font-semibold ${align === 'right' ? 'text-right' : 'text-left'}`}
    >
      <span className="inline-flex items-center gap-1">
        {label}
        {help && <MetricInfo help={help} label={label} />}
      </span>
    </th>
  )
}


export function ShaftTable({ rows, graceDays, tone }: {
  rows: ShaftTableRow[]
  graceDays: number
  tone?: 'info'
}) {
  if (rows.length === 0) {
    return (
      <p className="py-12 text-center text-sm text-muted">
        No open shaft lines — every shaft consignment has arrived or been cancelled.
      </p>
    )
  }

  return (
    <div className={`overflow-x-auto rounded-lg border ${tone === 'info' ? 'border-info/40' : 'border-line'}`}>
      <table className="w-full min-w-[68rem] border-collapse text-xs tabular-nums">
        <thead className="border-b border-line bg-canvas-alt text-muted">
          <tr>
            <Header label="Branch" />
            <Header label="Supplier" />
            <Header label="Item (shaft)" />
            <Header label="Specification" />
            <Header label="Quantity (pcs)" align="right" />
            <Header label="Previous ETA" />
            <Header label="Latest ETA" />
            <Header label="ETA Works" />
            <Header label="Remarks" />
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const note = row.delayed
              ? `${row.days_late} days past required date (grace ${graceDays})`
              : undefined
            return (
              <tr
                key={row.id}
                className={`border-b border-line/60 last:border-0 ${row.delayed ? 'bg-risk-bg' : ''}`}
              >
                <td className="whitespace-nowrap px-3 py-2 font-medium text-ink">
                  <span className="inline-flex items-center gap-1.5">
                    {row.delayed && (
                      <span role="img" aria-label={note} title={note} className="inline-flex">
                        <TriangleAlert size={13} className="shrink-0 text-risk" aria-hidden />
                      </span>
                    )}
                    {row.branch ?? '—'}
                  </span>
                </td>
                <td className="px-3 py-2 text-ink">{row.supplier ?? '—'}</td>
                <td className="px-3 py-2 text-ink">{row.item_name ?? '—'}</td>
                <td className="px-3 py-2 text-muted">{row.specification ?? '—'}</td>
                <td className="whitespace-nowrap px-3 py-2 text-right text-ink">
                  {qty(row.quantity)}
                </td>
                <td className="whitespace-nowrap px-3 py-2 text-muted">{day(row.previous_eta)}</td>
                <td className="whitespace-nowrap px-3 py-2 text-ink">{day(row.latest_eta)}</td>
                <td className="whitespace-nowrap px-3 py-2 text-ink" title={note}>
                  <span className={row.delayed ? 'font-semibold text-risk' : undefined}>
                    {day(row.eta_works)}
                  </span>
                </td>
                <td className="max-w-[18rem] px-3 py-2 text-muted" title={row.remarks ?? undefined}>
                  <span className="line-clamp-2">{row.remarks ?? '—'}</span>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
