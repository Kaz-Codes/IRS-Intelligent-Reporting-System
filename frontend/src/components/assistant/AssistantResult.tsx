import { AnswerFeedback } from '@/components/assistant/AnswerFeedback'
import { AssistantChart } from '@/components/assistant/AssistantChart'
import { AssistantDataTable } from '@/components/assistant/AssistantDataTable'
import { AssistantMarkdown } from '@/components/assistant/AssistantMarkdown'
import { ClarifyOptions } from '@/components/assistant/ClarifyOptions'
import { DevDetailsPanel } from '@/components/assistant/DevDetailsPanel'
import { PreferenceProposal } from '@/components/assistant/PreferenceProposal'
import type { AssistantMessage, ResultSet } from '@/lib/chatbot/types'

const drawable = (charts: ResultSet['charts'] | undefined) =>
  (charts ?? []).filter((c) => c && c.type && c.type !== 'none')


function ResultBlock({ result }: { result: ResultSet }) {
  const label = result.label || `Part ${result.part}`
  const rows = result.rows ?? []
  return (
    <section aria-label={label} className="flex flex-col gap-3">
      <h3 className="text-sm font-semibold text-ink">{label}</h3>
      {result.status === 'error' ? (
        <p className="text-sm text-risk">{result.error || 'This part could not be answered.'}</p>
      ) : rows.length === 0 ? (
        <p className="text-sm text-muted">No rows for this part.</p>
      ) : (
        <>
          {drawable(result.charts).map((spec, i) => (
            <AssistantChart key={i} spec={spec} rows={rows} />
          ))}
          <AssistantDataTable columns={result.columns} rows={rows} />
        </>
      )}
    </section>
  )
}

export function AssistantResult({
  message,
  onOptionClick,
  disabled,
}: {
  message: AssistantMessage
  onOptionClick: (option: string) => void
  disabled: boolean
}) {
  const { content, meta, rows = [], columns, charts = [], clarificationOptions = [] } = message
  const results = Array.isArray(message.results) ? message.results : []
  const multi = results.length > 1
  const hasData = rows.length > 0
  const chartList = hasData && !multi ? charts.filter((c) => c && c.type && c.type !== 'none') : []
  const computedTable =
    meta?.computationResult &&
    typeof meta.computationResult === 'object' &&
    (meta.computationResult as { kind?: string }).kind === 'table'
      ? (meta.computationResult as { columns?: string[]; rows?: Record<string, unknown>[] })
      : null

  return (
    <div className="flex flex-col gap-3">
      <AssistantMarkdown content={content} />

      <ClarifyOptions options={clarificationOptions} onPick={onOptionClick} disabled={disabled} />

      <PreferenceProposal message={message} />

      {chartList.map((spec, i) => (
        <AssistantChart key={i} spec={spec} rows={rows} />
      ))}

      {multi
        ? results.map((result, i) => <ResultBlock key={result.part ?? i} result={result} />)
        : hasData && <AssistantDataTable columns={columns} rows={rows} />}

      {computedTable && (
        <div>
          <p className="mb-1 text-xs font-medium text-muted">
            Computed result{meta?.computationExplanation ? ` — ${meta.computationExplanation}` : ''}
          </p>
          <AssistantDataTable columns={computedTable.columns} rows={computedTable.rows ?? []} />
        </div>
      )}

      {meta && <DevDetailsPanel meta={meta} />}

      <AnswerFeedback message={message} />
    </div>
  )
}
