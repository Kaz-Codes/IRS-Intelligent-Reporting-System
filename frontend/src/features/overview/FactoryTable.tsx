import { CircleCheck, TriangleAlert, type LucideIcon } from 'lucide-react'
import { MetricInfo } from '@/components/MetricInfo'
import { compactMoney } from '@/lib/format'
import { OVERVIEW_HELP, withStandard } from '@/lib/metricHelp'
import type { OverviewStores, FactoryCellStatus } from '@/lib/api/overviewDashboard'

const STATUS_STYLE: Record<FactoryCellStatus, { text: string; Icon: LucideIcon | null }> = {
  good: { text: 'text-healthy', Icon: CircleCheck },
  bad: { text: 'text-risk', Icon: TriangleAlert },
  normal: { text: 'text-ink', Icon: null },
}

function formatTurnover(value: number): string {
  const digits = value < 1 ? 2 : 1
  return `${value.toFixed(digits)}×/yr`
}

function formatCell(value: number | null, unit: string): string {
  if (value === null || value === undefined) return '—'
  if (unit === 'currency') return compactMoney(value)
  if (unit === 'days') return `${value.toFixed(1)}`
  if (unit === 'turnover') return formatTurnover(value)
  return String(value)
}


function sectionWindowNote(window: string, periodLabel: string | null): string {
  if (window === 'period') {
    return periodLabel
      ? `Follows the period above (${periodLabel}).`
      : 'Follows the period above.'
  }
  return 'Fixed 3- and 12-month windows — does not change with the period.'
}

export function FactoryTable({
  data,
  periodLabel,
}: {
  data: OverviewStores['by_factory']
  periodLabel: string | null
}) {
  const { columns, sections, standards } = data

  return (
    <div className="max-h-[32rem] overflow-auto">
      <table className="w-full min-w-[42rem] border-collapse text-sm tabular-nums">
        <thead className="sticky top-0 z-20">
          <tr className="bg-brand-soft">
            <th className="w-[11rem] min-w-[11rem] border-b-2 border-line px-3 py-2.5 text-left align-bottom text-xs font-semibold uppercase tracking-wide text-muted">
              Factory
            </th>
            {columns.map((col) => (
              <th
                key={col.code}
                className="min-w-[6rem] border-b-2 border-line px-3 py-2.5 text-right align-bottom"
              >
                <span className="block whitespace-nowrap text-base font-semibold leading-tight text-ink">
                  {col.code}
                </span>
                {/* The company name, because the codes do not read the way
                    they look. See the component docstring. */}
                <span className="mt-0.5 block text-xs font-normal leading-tight text-muted">
                  {col.company_name}
                </span>
              </th>
            ))}
          </tr>
        </thead>

        {sections.map((section, sectionIndex) => (
          <tbody key={section.key}>
            <tr>
              <th
                colSpan={columns.length + 1}
                className={[
                  'px-3 pb-1 text-left text-xs font-semibold text-ink',
                  sectionIndex === 0 ? 'pt-3' : 'border-t-2 border-line pt-4',
                ].join(' ')}
              >
                {section.label}
                <span className="ml-2 font-normal text-muted">
                  {sectionWindowNote(section.window, periodLabel)}
                </span>
              </th>
            </tr>

            {section.rows.map((row) => (
              <tr key={row.key} className="border-t border-line/60">
                <th scope="row" className="px-3 py-2 text-left font-medium text-ink">
                  <span className="inline-flex items-center gap-1">
                    {row.label}
                    {OVERVIEW_HELP[row.help_key] && (
                      <MetricInfo
                        help={withStandard(
                          OVERVIEW_HELP[row.help_key],
                          standards?.[row.key]?.rule,
                        )}
                        label={row.label}
                      />
                    )}
                  </span>
                </th>
                {row.values.map((value, i) => {
                  const status = row.status?.[i] ?? null
                  const detail = row.detail?.[i] ?? null
                  const style = status ? STATUS_STYLE[status] : null
                  const Icon = style?.Icon ?? null

                  return (
                    <td
                      key={columns[i]?.code ?? i}
                      className={`px-3 py-2 text-right ${style?.text ?? 'text-ink'}`}
                      title={detail ?? undefined}
                    >
                      <span className="inline-flex items-center justify-end gap-1.5">
                        {Icon && detail && (
                          <span
                            role="img"
                            aria-label={detail}
                            title={detail}
                            className="shrink-0 leading-none"
                          >
                            <Icon size={14} aria-hidden="true" />
                          </span>
                        )}
                        {formatCell(value, row.unit)}
                      </span>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        ))}
      </table>
    </div>
  )
}
