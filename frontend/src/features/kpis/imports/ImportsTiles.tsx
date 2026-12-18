import { Clock, Hourglass, PackageCheck, Route, TimerOff, TriangleAlert, Wallet } from 'lucide-react'
import { KpiCard } from '@/components/KpiCard'
import { Card, CardContent } from '@/components/ui/card'
import { MetricInfo } from '@/components/MetricInfo'
import type { CardTone } from '@/components/cardTone'
import { toneClasses } from '@/components/cardTone'
import { count, days, pct } from '@/lib/kpiFormat'
import type { ImportsRefKey, ImportsTab, KpisImportsResponse } from '@/lib/api/kpisImports'
import type { RefBinder } from './refBinding'

export const NOT_ROLLOVER = 'Not yet measurable: no vessel or ETD history is recorded.'
export const NOT_ADVANCE = 'Not yet measurable: no advance due date is recorded.'

function NotMeasurable({ label, text, help, icon: Icon, tone }: {
  label: string
  text: string
  help: { what: string; how: string }
  icon: typeof Clock
  tone: CardTone
}) {
  return (
    <Card className={`border-l-4 border-l-line ${toneClasses(tone)}`} aria-label={label}>
      <CardContent className="p-5">
        <div className="flex items-center justify-between">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-canvas-alt text-muted">
            <Icon size={16} aria-hidden />
          </span>
          <MetricInfo help={help} label={label} />
        </div>
        <p className="mt-3 text-sm font-medium text-muted">{label}</p>
        <p className="mt-1 text-sm text-ink">{text}</p>
      </CardContent>
    </Card>
  )
}

export function ImportsTiles({ data, tab, shafts, bind }: {
  data: KpisImportsResponse; tab: ImportsTab; shafts: boolean; bind: RefBinder
}) {
  const m = tab.metrics
  const noun = shafts ? 'pieces' : 'consignments'
  const one = shafts ? 'piece' : 'consignment'
  const tone: CardTone = shafts ? 'info' : undefined
  const g = data.grace_days
  const n = (v: number) => `${count(v)} ${v === 1 ? one : noun}`
  const pieceNote = shafts ? ' Piece-weighted: each shaft piece counts once.' : ''
  const r = (key: ImportsRefKey) => {
    const b = bind(key)
    return { refs: b.refs, fetchRefs: b.fetchPage, lazyRefs: true }
  }
  const onTimeLabel = shafts ? 'Shafts on-time delivery' : 'On-time delivery %'

  return (
    <section aria-label="Imports KPIs" className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <KpiCard tone={tone} icon={PackageCheck} label={onTimeLabel} value={pct(m.on_time_pct)}
        {...r('on_time')}
        valueAside={(
          <span className="flex flex-wrap gap-x-2 text-sm font-semibold">
            <span className="text-[var(--color-healthy)]">{count(m.on_time)} on time</span>
            <span className="text-[var(--color-risk)]">{count(m.late)} late</span>
          </span>
        )}
        sub={`Against required date. ${n(m.measurable)} measurable; ${n(m.not_measurable)} not measurable (no required date).`}
        help={{
          what: `The share of ${noun} arriving in the period that reached works on or before their required date plus the grace days${shafts ? ' (shaft pieces only)' : ''}. Measured against the required date.`,
          how: `Late = ETA Works minus required date is more than ${g} days: ${g} days late is on time, ${g + 1} is late. Only arrivals with a required date are measurable. "${count(m.on_time)} on time" and "${count(m.late)} late" are the arrivals in the period that came in on time or late; late does not include open shipments that are overdue (those are in Delayed shipments).${pieceNote}`,
          basis: `${count(m.measurable)} measurable of ${count(m.arrivals)} ${noun} arrived; ${count(m.not_measurable)} not measurable.`,
        }} />
      <KpiCard tone={tone} icon={Clock} label="Average delay (days)" value={days(m.avg_delay)}
        {...r('avg_delay')}
        sub="Late arrivals only."
        help={{
          what: 'How many days after the required date the late arrivals reached works.',
          how: `Average of ETA Works minus required date across late arrivals only (more than ${g} days past the required date); shipments delivered on time are not in it.${pieceNote}`,
          basis: `${count(m.late)} late ${noun}.`,
        }} />
      <KpiCard tone={tone} icon={TriangleAlert} label="Delayed shipments" value={count(m.delayed.total)}
        {...r('delayed')}
        sub={`${count(m.delayed.late)} arrived late in the period; ${count(m.delayed.overdue)} still open and past required date + ${g} days as of ${data.today}. Unit: ${noun}.`}
        help={{
          what: 'Shipments that are late or going to be: those that already arrived late plus those still open and overdue.',
          how: `Late arrivals in the period, plus open shipments whose required date + ${g} grace days is before ${data.today}.`,
          differs: 'Late and overdue are different groups; the tile shows the total and both parts.',
          basis: `${count(m.delayed.late)} late + ${count(m.delayed.overdue)} overdue open = ${count(m.delayed.total)} ${noun}.`,
        }} />
      <NotMeasurable tone={tone} icon={Route} label="ETD / Vessel rollover rate" text={NOT_ROLLOVER}
        help={{ what: 'How often a shipment ETD or vessel is pushed back.', how: NOT_ROLLOVER }} />
      <KpiCard tone={tone} icon={Route} label="Average transit time (days)" value={days(m.avg_transit)}
        {...r('transit')}
        sub={`ETA Works − ETD. n=${count(m.transit_n)}.`}
        help={{
          what: 'Days from the supplier departure to arrival at works.',
          how: `ETA Works minus ETD, averaged over arrivals that have both dates.${pieceNote}`,
          basis: `n=${count(m.transit_n)} of ${count(m.arrivals)} ${noun} arrived.`,
        }} />
      <KpiCard tone={tone} icon={Hourglass} label="Customs clearance (estimate)" value={days(m.customs)}
        {...r('customs')}
        sub={`The final port ETA stands in for the actual port arrival. n=${count(m.customs_n)}; ${count(m.customs_excluded)} negative result${m.customs_excluded === 1 ? '' : 's'} excluded from the average.`}
        help={{
          what: 'An estimate of days spent clearing customs.',
          how: `Gate-out minus the final port ETA, which stands in for the actual port arrival (not recorded). Negative results are excluded from the average.${pieceNote}`,
          basis: `n=${count(m.customs_n)}, ${count(m.customs_excluded)} excluded.`,
        }} />
      <KpiCard tone={tone} icon={Wallet} label="Total import lead time" value={days(m.lead_time)}
        {...r('lead_time')}
        sub={`ETA Works − demand date; there is no PO date in the data. n=${count(m.lead_n)}.`}
        help={{
          what: 'Days from the demand being raised to arrival at works.',
          how: `ETA Works minus the demand (requisition) date, averaged over arrivals that have both. There is no PO date in the data, so this is not PO-to-Works.${pieceNote}`,
          basis: `n=${count(m.lead_n)} of ${count(m.arrivals)} ${noun} arrived.`,
        }} />
      <NotMeasurable tone={tone} icon={TimerOff} label="Advance Payment Timeliness" text={NOT_ADVANCE}
        help={{ what: 'Whether advance payments were made by their due date.', how: NOT_ADVANCE }} />
    </section>
  )
}
