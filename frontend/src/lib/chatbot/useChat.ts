import { useCallback, useRef, useState } from 'react'
import { confirmPreference, sendFeedback, streamMessage } from './api'
import { pendingProposal, replyFromDone } from './reply'
import type { AssistantMessage, FeedbackRating } from './types'

const THREAD_STORAGE_KEY = 'irs-chatbot-thread-id'

let messageSeq = 0
const nextId = () => `m${Date.now()}-${messageSeq++}`

function closeProposal(m: AssistantMessage): AssistantMessage {
  return m.preferenceProposal?.status === 'pending'
    ? { ...m, preferenceProposal: { ...m.preferenceProposal, status: 'closed' } }
    : m
}

export function useChatState() {
  const [messages, setMessages] = useState<AssistantMessage[]>([])
  const [threadId, setThreadId] = useState<string | null>(
    () => window.localStorage.getItem(THREAD_STORAGE_KEY) || null,
  )
  const [isSending, setIsSending] = useState(false)
  const [status, setStatus] = useState('')
  const [error, setError] = useState<string | null>(null)

  const abortRef = useRef<AbortController | null>(null)


  const send = useCallback(
    async (text: string) => {
      const trimmed = text.trim()
      if (!trimmed || isSending) return

      setError(null)
      abortRef.current?.abort()
      const controller = new AbortController()
      abortRef.current = controller

      const userMessage: AssistantMessage = { id: nextId(), role: 'user', content: trimmed }
      setMessages((prev) => [...prev.map(closeProposal), userMessage])
      setIsSending(true)

      const replyId = nextId()
      setMessages((prev) => [
        ...prev,
        { id: replyId, role: 'assistant', content: '', streaming: true },
      ])

      const patchReply = (patch: Partial<AssistantMessage>) =>
        setMessages((prev) => prev.map((m) => (m.id === replyId ? { ...m, ...patch } : m)))

      let streamedText = ''
      try {
        await streamMessage(
          trimmed,
          threadId,
          (ev) => {
            if (ev.type === 'start') {
              if (ev.thread_id && ev.thread_id !== threadId) {
                setThreadId(ev.thread_id)
                window.localStorage.setItem(THREAD_STORAGE_KEY, ev.thread_id)
              }
            } else if (ev.type === 'status') {
              setStatus(ev.label || '')
            } else if (ev.type === 'token') {
              streamedText += ev.text || ''
              patchReply({ content: streamedText })
            } else if (ev.type === 'preference_proposal') {
              patchReply({ preferenceProposal: pendingProposal(ev.proposal) })
            } else if (ev.type === 'error') {
              throw new Error(ev.message || 'Something went wrong.')
            } else if (ev.type === 'done') {
              setStatus('')
              patchReply(replyFromDone(ev, streamedText))
            }
          },
          { signal: controller.signal },
        )
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') return
        const message = err instanceof Error ? err.message : 'Something went wrong.'
        setError(message)
        patchReply({ streaming: false, failed: !streamedText })
      } finally {
        setStatus('')
        setIsSending(false)
      }
    },
    [threadId, isSending],
  )

  const rateAnswer = useCallback(
    async (messageId: string, rating: FeedbackRating, note?: string) => {
      const message = messages.find((m) => m.id === messageId)
      const turnId = message?.meta?.turnId
      if (!threadId || !turnId) throw new Error('This answer cannot be rated.')
      const saved = await sendFeedback(threadId, turnId, rating, note)
      setMessages((prev) =>
        prev.map((m) =>
          m.id === messageId
            ? { ...m, meta: { ...m.meta, feedback: { rating: saved.rating, note: saved.note } } }
            : m,
        ),
      )
    },
    [messages, threadId],
  )

  const answerProposal = useCallback(
    async (messageId: string, accept: boolean) => {
      const message = messages.find((m) => m.id === messageId)
      const proposal = message?.preferenceProposal
      if (!threadId || !proposal || proposal.status !== 'pending') {
        throw new Error('This proposal can no longer be answered.')
      }
      const result = await confirmPreference(threadId, proposal.id, accept)
      const status =
        result.outcome === 'saved' ? 'saved'
          : result.outcome === 'duplicate' ? 'duplicate'
            : result.outcome === 'dismissed' ? 'dismissed'
              : 'failed'
      setMessages((prev) =>
        prev.map((m) =>
          m.id === messageId && m.preferenceProposal
            ? { ...m, preferenceProposal: { ...m.preferenceProposal, status, message: result.message } }
            : m,
        ),
      )
    },
    [messages, threadId],
  )

  const restoreConversation = useCallback(
    (restoredThreadId: string, restored: AssistantMessage[]) => {
      setThreadId(restoredThreadId)
      window.localStorage.setItem(THREAD_STORAGE_KEY, restoredThreadId)
      setMessages(restored)
      setError(null)
      setStatus('')
    },
    [],
  )

  const resetConversation = useCallback(() => {
    abortRef.current?.abort()
    window.localStorage.removeItem(THREAD_STORAGE_KEY)
    setThreadId(null)
    setMessages([])
    setError(null)
    setStatus('')
    setIsSending(false)
  }, [])

  return {
    messages,
    isSending,
    status,
    error,
    threadId,
    send,
    rateAnswer,
    answerProposal,
    resetConversation,
    restoreConversation,
  }
}
