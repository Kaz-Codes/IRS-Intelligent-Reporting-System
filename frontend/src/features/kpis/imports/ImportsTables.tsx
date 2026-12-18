import { useState } from 'react'
import type { CardTone } from '@/components/cardTone'
import { count, dateDmy, days, pct } from '@/lib/kpiFormat'
import type { DelayedRow, KpisImportsResponse, SupplierRow } from '@/lib/api/kpisImports'
import { ImportsChartCard } from './ImportsChartCard'
import { FilterStatus, SortableTh, useTableView, type ColumnDef } from './tableView'

const TD = 'whitespace-nowrap px-2 py-1.5 text-sm tabular-nums text-ink'
const dash = (v: string | null | undefined) => (v ? v : '—')
const ITEMS_SHOWN = 3

const SUPPLIER_COLS: ColumnDef<SupplierRow>[] = [
  { key: 'supplier', label: 'Supplier', get: (r) => r.supplier, filter: 'options' },
  { key: 'arrivals', label: 'Arrivals', get: (r) => r.arrivals, align: 'right' },
  { key: 'measurable', label: 'Measurable', get: (r) => r.measurable, align: 'right' },
  { key: 'on_time_pct', label: 'On-time delivery %', get: (r) => r.on_time_pct, align: 'right' },
  { key: 'avg_delay', label: 'Avg delay (d)', get: (r) => r.avg_delay, align: 'right' },
  { key: 'delayed', label: 'Delayed', get: (r) => r.delayed, align: 'right' },
  { key: 'lead_time', label: 'Lead time (d)', get: (r) => r.lead_time, align: 'right' },
]

export function SupplierTable({ data, rows, unit, shafts, tone }: {
  data: KpisImportsResponse; rows: SupplierRow[]; unit: string; shafts: boolean; tone: CardTone
}) {
  const v = useTableView(rows, SUPPLIER_COLS)
  const g = data.grace_days
  return (
    <ImportsChartCard title="Supplier delivery performance" tone={tone}
      help={{
        what: 'One row per supplier that had arrivals in the period, with how reliably and how fast they delivered.',
        how: `Arrivals and Measurable (has a required date) count ${unit}${shafts ? ', piece-weighted' : ''}. On-time delivery % = share of measurable arrivals not more than ${g} days past their required date. Avg delay = days past the required date, late arrivals only. Delayed = late arrivals plus open shipments overdue as of ${data.today}, shown with its late and overdue parts. Lead time = ETA Works minus demand date (no PO date exists in the data). Click a header to sort; the filter icons narrow the rows on this page only and change no figure.`,
        basis: `${count(rows.length)} suppliers; counts in ${unit}.`,
      }}>
      {rows.length === 0 ? <p className="py-6 text-center text-sm text-muted">No suppliers in this window.</p> : (
        <>
          <FilterStatus v={v} total={rows.length} />
          <div className="max-h-[360px] min-h-[200px] overflow-auto">
            <table className="w-full border-collapse">
              <caption className="sr-only">Supplier delivery performance, counts in {unit}</caption>
              <thead className="sticky top-0 z-10 bg-surface">
                <tr className="border-b border-line">
                  {SUPPLIER_COLS.map((c) => <SortableTh key={c.key} col={c} v={v} />)}
                </tr>
              </thead>
              <tbody>
                {v.view.map(({ row: r }) => (
                  <tr key={r.supplier} className="border-b border-line/60">
                    <th scope="row" className={`${TD} text-left font-medium`}>{r.supplier}</th>
                    <td className={`${TD} text-right`}>{count(r.arrivals)}</td>
                    <td className={`${TD} text-right`}>{count(r.measurable)}</td>
                    <td className={`${TD} text-right`}>{pct(r.on_time_pct)}</td>
                    <td className={`${TD} text-right`}>{days(r.avg_delay)}</td>
                    <td className={`${TD} text-right`}>
                      {count(r.delayed)} <span className="text-xs text-muted">({count(r.late)} late, {count(r.overdue)} overdue)</span>
                    </td>
                    <td className={`${TD} text-right`}>{days(r.lead_time)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </ImportsChartCard>
  )
}

function daysText(r: DelayedRow): string {
  return r.kind === 'late' ? `${count(r.days)} days late` : `${count(r.days)} days overdue (open)`
}

function ItemsCell({ items, open, onToggle }: { items: string[]; open: boolean; onToggle: () => void }) {
  if (items.length === 0) return <>—</>
  const shown = open ? items : items.slice(0, ITEMS_SHOWN)
  const more = items.length - ITEMS_SHOWN
  return (
    <div className="whitespace-normal">
      <ul className="min-w-[14rem] space-y-0.5 text-xs">
        {shown.map((it, i) => <li key={i}>{it}</li>)}
      </ul>
      {more > 0 && (
        <button type="button" onClick={onToggle} aria-expanded={open}
          className="mt-1 text-xs text-brand underline underline-offset-2">
          {open ? 'Show fewer' : `+${more} more`}
        </button>
      )}
    </div>
  )
}

export function RecentDelayedTable({ data, rows, shafts, shaftOnly, tone }: {
  data: KpisImportsResponse; rows: DelayedRow[]; shafts: boolean; shaftOnly: number | null; tone: CardTone
}) {
  const [all, setAll] = useState(false)
  const [expanded, setExpanded] = useState<Set<number>>(new Set())
  const cols: ColumnDef<DelayedRow>[] = [
    { key: 'reference', label: 'Reference', get: (r) => (r.number ? `${r.reference ?? ''} #${r.number}` : r.reference), filter: 'text' },
    { key: 'days', label: 'Days', get: (r) => r.days },
    { key: 'supplier', label: 'Supplier', get: (r) => r.supplier, filter: 'options' },
    { key: 'origin', label: 'Country', get: (r) => r.origin, filter: 'options' },
    { key: 'status', label: 'Status', get: (r) => r.status, filter: 'options' },
    { key: 'etd', label: 'ETD', get: (r) => r.etd },
    { key: 'required', label: 'Required date', get: (r) => r.required },
    { key: 'eta_works', label: 'ETA Works', get: (r) => r.eta_works },
    { key: 'items', label: 'Items', get: (r) => r.items.join(' | '), filter: 'text' },
    ...(shafts ? [{ key: 'weight', label: 'Pieces', get: (r: DelayedRow) => r.weight, align: 'right' as const }] : []),
  ]
  const v = useTableView(rows, cols)
  const shown = all || v.filtersOn || v.sort ? v.view : v.view.slice(0, 20)
  const g = data.grace_days
  const toggle = (i: number) => setExpanded((s) => {
    const next = new Set(s)
    if (next.has(i)) next.delete(i); else next.add(i)
    return next
  })

  return (
    <ImportsChartCard title="Recent delayed shipments" tone={tone}
      help={{
        what: 'The shipments behind the Delayed shipments tile: arrivals in the period that came in late, and open shipments that are already overdue.',
        how: `A "late" row arrived at works more than ${g} days after its required date. An "overdue (open)" row has not arrived and its required date + ${g} days is before ${data.today}; its days are counted to that date. ${shafts
          ? 'Shafts: lines sharing the same consignment number, supplier, ETD, required date and ETA Works are merged into one row, showing pieces and the distinct items.'
          : `All imports: one row per consignment, listing its non-shaft lines as item · specification · quantity. Shaft-only consignments are left out (${count(shaftOnly ?? 0)} here; they are on the Shafts tab); the Delayed shipments tile and its list still count them.`} Click a header to sort; the filter icons narrow the rows on this page only and change no figure.`,
        basis: `${count(rows.length)} rows, newest first.${shafts ? '' : ` ${count(rows.length)} delayed consignments shown; ${count(shaftOnly ?? 0)} shaft-only consignments are on the Shafts tab.`}`,
      }}>
      {rows.length === 0 ? <p className="py-6 text-center text-sm text-muted">No delayed shipments in this window.</p> : (
        <>
          <FilterStatus v={v} total={rows.length} />
          <div className="max-h-[480px] min-h-[220px] overflow-auto">
            <table className="w-full border-collapse">
              <caption className="sr-only">Recent delayed shipments, newest first</caption>
              <thead className="sticky top-0 z-10 bg-surface">
                <tr className="border-b border-line">
                  {cols.map((c) => <SortableTh key={c.key} col={c} v={v} />)}
                </tr>
              </thead>
              <tbody>
                {shown.map(({ row: r, i }) => (
                  <tr key={`${r.reference}-${r.number}-${i}`} className="border-b border-line/60 align-top">
                    <td className={TD}>
                      {dash(r.reference)}
                      {r.number && <span className="ml-1 text-xs text-muted">#{r.number}</span>}
                    </td>
                    <td className={TD}>
                      {r.kind === 'late'
                        ? <span className="font-medium text-[var(--color-risk)]">{daysText(r)}</span>
                        : <span className="font-medium italic text-[var(--color-watch)]">{daysText(r)}</span>}
                    </td>
                    <td className={TD}>{dash(r.supplier)}</td>
                    <td className={TD}>{dash(r.origin)}</td>
                    <td className={TD}>{dash(r.status)}</td>
                    <td className={TD}>{dateDmy(r.etd)}</td>
                    <td className={TD}>{dateDmy(r.required)}</td>
                    <td className={TD}>{dateDmy(r.eta_works)}</td>
                    <td className={`${TD} whitespace-normal`}>
                      <ItemsCell items={r.items} open={expanded.has(i)} onToggle={() => toggle(i)} />
                    </td>
                    {shafts && <td className={`${TD} text-right`}>{count(r.weight)}</td>}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {!shafts && (
            <p className="mt-3 text-xs text-muted">
              {count(rows.length)} delayed consignments shown; {count(shaftOnly ?? 0)} shaft-only consignments are on the Shafts tab
            </p>
          )}
          {!v.filtersOn && !v.sort && rows.length > 20 && (
            <button type="button" className="mt-3 text-xs underline underline-offset-2" onClick={() => setAll((a) => !a)}>
              {all ? 'Show first 20' : `Show all ${rows.length}`}
            </button>
          )}
        </>
      )}
    </ImportsChartCard>
  )
}
