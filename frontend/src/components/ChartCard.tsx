import type { ReactNode } from 'react'
import { Card, CardContent } from './ui/card'
import { toneClasses, type CardTone } from './cardTone'
import { MetricInfo, type MetricHelp } from './MetricInfo'


export function ChartCard({ title, children, className, tone, help }: {
  title: string
  children: ReactNode
  className?: string

  tone?: CardTone

  help?: MetricHelp
}) {
  return (
    <Card className={[toneClasses(tone), className].filter(Boolean).join(' ')}>
      <CardContent className="p-5">
        <div className="mb-4 flex items-start justify-between gap-2">
          <p className="text-sm font-semibold text-ink">{title}</p>
          {help && <MetricInfo help={help} label={title} wide />}
        </div>
        {children}
      </CardContent>
    </Card>
  )
}
