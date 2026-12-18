import type {
  ChatHistory, ChatResponse, ConfirmPreferenceResult, ConversationDetail, ConversationSummary,
  FeedbackRating, HealthResponse, PreferenceList, StreamEvent, UserPreference,
} from './types'

const CHATBOT_BASE_URL = (
  import.meta.env.VITE_CHATBOT_API_BASE_URL ??
  `${(import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000').replace(/\/$/, '')}/chatbot`
).replace(/\/$/, '')

export class ChatbotApiError extends Error {
  status: number
  constructor(message: string, status = 0) {
    super(message)
    this.name = 'ChatbotApiError'
    this.status = status
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${CHATBOT_BASE_URL}${path}`, {
      ...init,
      credentials: 'include',
      headers: init.body ? { 'Content-Type': 'application/json', ...init.headers } : init.headers,
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err
    throw new ChatbotApiError('Cannot reach the assistant. Is the chatbot backend running?')
  }

  if (!response.ok) {
    let detail = ''
    try {
      const data = await response.json()
      detail = data?.detail ?? ''
    } catch {
      /* body was not JSON */
    }
    throw new ChatbotApiError(detail || `Request failed (${response.status})`, response.status)
  }

  return response.json() as Promise<T>
}


export function sendMessage(
  message: string,
  threadId: string | null,
  opts: { signal?: AbortSignal } = {},
): Promise<ChatResponse> {
  return request('/chat', {
    method: 'POST',
    body: JSON.stringify({ message, thread_id: threadId || undefined }),
    signal: opts.signal,
  })
}


export async function streamMessage(
  message: string,
  threadId: string | null,
  onEvent: (event: StreamEvent) => void,
  opts: { signal?: AbortSignal } = {},
): Promise<void> {
  let response: Response
  try {
    response = await fetch(`${CHATBOT_BASE_URL}/chat/stream`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, thread_id: threadId || undefined }),
      signal: opts.signal,
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err
    throw new ChatbotApiError('Cannot reach the assistant. Is the chatbot backend running?')
  }

  if (!response.ok || !response.body) {
    throw new ChatbotApiError(`Request failed (${response.status})`, response.status)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    const frames = buffer.split('\n\n')
    buffer = frames.pop() ?? ''

    for (const frame of frames) {
      const line = frame.split('\n').find((l) => l.startsWith('data: '))
      if (!line) continue
      let event: StreamEvent
      try {
        event = JSON.parse(line.slice(6)) as StreamEvent
      } catch {
        continue // ignore a malformed frame rather than killing the stream
      }
      onEvent(event)
    }
  }
}


export function sendFeedback(
  threadId: string,
  turnId: string,
  rating: FeedbackRating,
  note?: string,
): Promise<{ turn_id: string; rating: FeedbackRating; note: string | null }> {
  return request('/chat/feedback', {
    method: 'POST',
    body: JSON.stringify({ thread_id: threadId, turn_id: turnId, rating, note: note || undefined }),
  })
}


export function fetchPreferences(opts: { signal?: AbortSignal } = {}): Promise<PreferenceList> {
  return request('/chat/preferences', { signal: opts.signal })
}


export function updatePreference(
  id: number,
  body: { category: string; text: string },
): Promise<UserPreference> {
  return request(`/chat/preferences/${id}`, { method: 'PUT', body: JSON.stringify(body) })
}

export function deletePreference(id: number): Promise<{ deleted: boolean }> {
  return request(`/chat/preferences/${id}`, { method: 'DELETE' })
}


export function confirmPreference(
  threadId: string,
  proposalId: string,
  accept: boolean,
): Promise<ConfirmPreferenceResult> {
  return request('/chat/preferences/confirm', {
    method: 'POST',
    body: JSON.stringify({ thread_id: threadId, proposal_id: proposalId, accept }),
  })
}


export function fetchChatHistory(
  threadId: string,
  opts: { signal?: AbortSignal } = {},
): Promise<ChatHistory> {
  return request(`/chat/${encodeURIComponent(threadId)}/history`, { signal: opts.signal })
}


export function fetchChatHealth(opts: { signal?: AbortSignal } = {}): Promise<HealthResponse> {
  return request('/health', { signal: opts.signal })
}

export async function saveConversation(
  threadId: string,
  messages: unknown[],
): Promise<{ saved: boolean }> {
  return request('/conversation', {
    method: 'PUT',
    body: JSON.stringify({ thread_id: threadId, messages }),
  })
}


export async function fetchConversations(
  opts: { signal?: AbortSignal } = {},
): Promise<{ conversations: ConversationSummary[] }> {
  return request('/conversations', { signal: opts.signal })
}


export async function fetchConversationById(
  threadId: string,
  opts: { signal?: AbortSignal } = {},
): Promise<ConversationDetail> {
  return request(`/conversations/${encodeURIComponent(threadId)}`, { signal: opts.signal })
}

/* fetchConversation() - the restore-latest call - USED TO BE HERE. It fetched
 * "the user's most recent conversation" on load, which is what made every
 * sign-in resume mid-conversation. Replaced by fetchConversations (the sidebar
 * list) and fetchConversationById (opening the one the user picked); the
 * backend route it called has been removed too. */


export async function deleteConversation(threadId: string): Promise<{ deleted: boolean }> {
  return request(`/conversation/${encodeURIComponent(threadId)}`, { method: 'DELETE' })
}
