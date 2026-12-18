import type { ReactNode } from 'react'
import { ArrowUpRight, ArrowDownRight, type LucideIcon } from 'lucide-react'
import { Card, CardContent } from './ui/card'
import { TrendLine } from './charts/TrendLine'
import { ReferenceList, type ReferenceSet, type ReferencePager } from './ReferenceList'
import { useTheme } from '@/theme/ThemeContext'
import { toneClasses, type CardTone } from './cardTone'

interface Props {
  label: string
  value: string
  delta?: string
  direction?: 'up' | 'down' | null
  icon?: LucideIcon
  trendData: Record<string, unknown>[]
  trendX: string
  trendY: string
  caption?: string
  trendHeight?: number

  header?: ReactNode

  trendUnit?: string

  refs?: ReferenceSet

  fetchRefs?: ReferencePager

  subject?: string

  tone?: CardTone
}


export function HeroStat({
  label, value, delta, direction = 'up', trendData, trendX, trendY, caption,
  trendHeight = 200, header, trendUnit, refs, fetchRefs, subject, tone,
}: Props) {
  const { colors } = useTheme()
  const DeltaIcon = direction === 'down' ? ArrowDownRight : ArrowUpRight
  const deltaColor = direction === 'down' ? colors.risk : colors.healthy
  const deltaBg = direction === 'down' ? colors.riskBg : colors.healthyBg

  return (
    <Card className={`relative overflow-hidden ${toneClasses(tone)}`}>
      <CardContent className="relative p-6 lg:p-8">
        {header && (
          <>
            {header}
            <div className="my-6 h-px bg-line" />
          </>
        )}
        <div className="flex items-start justify-between">
          <div>
            <div className="flex items-center gap-1">
              <p className="text-sm font-medium text-muted">{label}</p>
              <ReferenceList label={label} refs={refs} fetchPage={fetchRefs} />
            </div>
            {subject && (
              <p className={`mt-0.5 text-base font-semibold ${
                tone === 'info' ? 'text-info' : 'text-brand'}`}>
                {subject}
              </p>
            )}
            <p className="font-display mt-1 text-5xl font-extrabold tracking-tight text-navy">{value}</p>
            {delta && (
              <span
                className="mt-3 inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold"
                style={{ backgroundColor: deltaBg, color: deltaColor }}
              >
                <DeltaIcon size={12} />
                {delta}
              </span>
            )}
          </div>
          {/* The decorative glyph that used to sit here is gone. It was pure
              ornament in the top-right of a chart card — it carried no
              information, and on a screen whose whole point is that every mark
              means something, a symbol that means nothing is noise. */}
        </div>
        <div className="mt-2">
          <TrendLine data={trendData} x={trendX} y={trendY} height={trendHeight} unit={trendUnit} />
        </div>
        {caption && <p className="mt-1 text-xs text-muted">{caption}</p>}
      </CardContent>
    </Card>
  )
}
