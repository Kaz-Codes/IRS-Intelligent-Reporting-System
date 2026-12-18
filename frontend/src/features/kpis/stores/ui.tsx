import type { ReactNode } from 'react'
import { CircleCheck, CircleX, Minus } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import { MetricInfo, type MetricHelp } from '@/components/MetricInfo'
import type { KpiStatus } from '@/lib/api/kpisStores'


export function Block({ title, info, actions, children }: {
  title: string
  info?: MetricHelp
  actions?: ReactNode
  children: ReactNode
}) {
  return (
    <Card>
      <CardContent className="p-5">
        <div className="flex items-start justify-between gap-2">
          <div className="flex min-w-0 items-center gap-1.5">
            <h3 className="font-display text-sm font-semibold text-ink">{title}</h3>
            {info && <MetricInfo help={info} label={title} />}
          </div>
          {actions && <span className="flex shrink-0 items-center gap-1.5">{actions}</span>}
        </div>
        <div className="mt-3">{children}</div>
      </CardContent>
    </Card>
  )
}


export function TableWrap({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="overflow-x-auto" role="region" aria-label={label} tabIndex={0}>
      <table className="w-full min-w-max border-collapse text-sm">{children}</table>
    </div>
  )
}

export const TH = 'whitespace-nowrap border-b border-line px-3 py-2 text-left text-xs font-semibold text-muted'
export const THR = `${TH} text-right`
export const TD = 'border-b border-line/60 px-3 py-2 align-top text-ink'
export const TDR = `${TD} text-right tabular-nums`

export function Muted({ children }: { children: ReactNode }) {
  return <p className="text-xs text-muted">{children}</p>
}


export function StatusBadge({ status }: { status: KpiStatus | null }) {
  if (status === 'on_target') {
    return (
      <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-healthy-bg px-2 py-0.5 text-xs font-semibold text-healthy">
        <CircleCheck size={12} aria-hidden /> On target
      </span>
    )
  }
  if (status === 'off_target') {
    return (
      <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-risk-bg px-2 py-0.5 text-xs font-semibold text-risk">
        <CircleX size={12} aria-hidden /> Off target
      </span>
    )
  }
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap text-xs text-muted">
      <Minus size={12} aria-hidden /> No status
    </span>
  )
}
