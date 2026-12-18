import type { ReactNode } from 'react'
import { Card, CardContent } from '@/components/ui/card'
import { MetricInfo, type MetricHelp } from '@/components/MetricInfo'
import { ReferenceList, type ReferencePager, type ReferenceSet } from '@/components/ReferenceList'
import { toneClasses, type CardTone } from '@/components/cardTone'


export function ImportsChartCard({ title, help, refs, fetchPage, tone, children, className }: {
  title: string
  help: MetricHelp
  refs?: ReferenceSet
  fetchPage?: ReferencePager
  tone?: CardTone
  children: ReactNode
  className?: string
}) {
  return (
    <Card className={[toneClasses(tone), className].filter(Boolean).join(' ')}>
      <CardContent className="p-5">
        <div className="mb-4 flex items-start justify-between gap-2">
          <p className="text-sm font-semibold text-ink">{title}</p>
          <span className="flex shrink-0 items-center gap-1.5">
            {refs && <ReferenceList label={title} refs={refs} fetchPage={fetchPage} lazy />}
            <MetricInfo help={help} label={title} />
          </span>
        </div>
        {children}
      </CardContent>
    </Card>
  )
}
