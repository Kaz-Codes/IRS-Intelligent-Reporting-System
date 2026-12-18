export interface ChartSpec {
  type: 'bar' | 'line' | 'pie' | 'none' | string
  x?: string
  y?: string[]
  title?: string

  data?: Record<string, unknown>[]
}

export interface ForecastResult {
  ok?: boolean
  method?: string
  direction?: string
  confidence?: string
  r_squared?: number
  projections?: unknown
  [key: string]: unknown
}


export interface ResultSet {
  part: number
  label: string
  columns: string[]
  rows: Record<string, unknown>[]
  row_count: number
  truncated: boolean
  charts: ChartSpec[]
  scope: Record<string, unknown>
  status: 'ok' | 'empty' | 'error'
  error: string | null
}

export interface ChatResponse {
  thread_id: string

  turn_id?: string
  answer: string
  route: string
  intent: string
  domain: string
  clarification_options: string[]
  columns: string[]
  rows: Record<string, unknown>[]
  row_count: number
  charts: ChartSpec[]
  sql: string
  tables_used: string[]
  knowledge_inferred: boolean
  analysis_type: string
  forecast: ForecastResult | null
  forecast_skipped_reason: string
  computation_code: string
  computation_explanation: string
  computation_result: unknown

  preference_proposal?: PreferenceProposal | null
  error: string

  results?: ResultSet[]
}

export type StreamEvent =
  | { type: 'start'; thread_id: string }
  | { type: 'status'; node: string; label: string }
  | { type: 'token'; text: string }
  | { type: 'error'; message: string }
  | { type: 'preference_proposal'; proposal: PreferenceProposal }
  | ({ type: 'done'; streamed: boolean } & ChatResponse)

export interface ChatHistoryMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface ChatHistory {
  thread_id: string
  messages: ChatHistoryMessage[]
}

export interface HealthResponse {
  status: string
  database: 'up' | 'down' | string
  warm: boolean
}


export interface AssistantMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  streaming?: boolean
  failed?: boolean
  clarificationOptions?: string[]

  preferenceProposal?: PreferenceProposal & { status?: ProposalStatus; message?: string }
  columns?: string[]
  rows?: Record<string, unknown>[]
  charts?: ChartSpec[]

  results?: ResultSet[]
  meta?: {
    route?: string
    domain?: string
    intent?: string
    rowCount?: number
    sql?: string
    tablesUsed?: string[]
    knowledgeInferred?: boolean
    analysisType?: string
    forecast?: ForecastResult | null
    computationCode?: string
    computationExplanation?: string
    computationResult?: unknown
    error?: string

    turnId?: string

    feedback?: AnswerFeedback
  }
}

export type FeedbackRating = 1 | -1

export interface AnswerFeedback {
  rating: FeedbackRating
  note?: string | null
}


export const FEEDBACK_NOTE_MAX_CHARS = 500

export interface ConversationSummary {
  thread_id: string
  title: string
  message_count: number
  updated_at: string
  created_at: string
}


export interface ConversationDetail {
  thread_id: string
  title: string
  messages: AssistantMessage[]
  updated_at: string
  created_at: string
}

export const PREFERENCE_MAX_CHARS = 200
export const PREFERENCE_MAX_PER_USER = 20

export interface PreferenceCategory {
  value: string
  label: string
}


export interface PreferenceProposal {
  id: string
  category: string
  text: string
}


export type ProposalStatus = 'pending' | 'saved' | 'duplicate' | 'dismissed' | 'closed' | 'failed'

export interface UserPreference {
  id: number
  category: string
  category_label: string
  text: string
  created_at: string
  updated_at: string
}

export interface PreferenceList {
  preferences: UserPreference[]
  categories: PreferenceCategory[]
  max_per_user: number
  max_chars: number
}

export interface ConfirmPreferenceResult {
  proposal_id: string
  outcome: string
  message: string
  preference: UserPreference | null
}
