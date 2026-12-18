import type { AssistantMessage, PreferenceProposal, StreamEvent } from './types'

export function pendingProposal(
  proposal: PreferenceProposal | null | undefined,
): AssistantMessage['preferenceProposal'] {
  return proposal ? { ...proposal, status: 'pending' } : undefined
}


export function replyFromDone(
  ev: Extract<StreamEvent, { type: 'done' }>,
  streamedText: string,
): Partial<AssistantMessage> {
  return {
    streaming: false,
    content: ev.streamed && streamedText ? streamedText : ev.answer || '(no answer)',
    clarificationOptions: ev.clarification_options || [],
    preferenceProposal: pendingProposal(ev.preference_proposal),
    columns: ev.columns || [],
    rows: ev.rows || [],
    charts: ev.charts || [],
    ...(Array.isArray(ev.results) ? { results: ev.results } : {}),
    meta: {
      route: ev.route,
      domain: ev.domain,
      intent: ev.intent,
      rowCount: ev.row_count,
      sql: ev.sql,
      tablesUsed: ev.tables_used,
      knowledgeInferred: ev.knowledge_inferred,
      analysisType: ev.analysis_type,
      forecast: ev.forecast,
      computationCode: ev.computation_code,
      computationExplanation: ev.computation_explanation,
      computationResult: ev.computation_result,
      error: ev.error,
      turnId: ev.turn_id || undefined,
    },
  }
}
