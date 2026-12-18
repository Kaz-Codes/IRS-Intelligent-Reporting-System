import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Check, X } from 'lucide-react'
import { ChatbotApiError } from '@/lib/chatbot/api'
import { useChat } from '@/lib/chatbot/ChatProvider'
import type { AssistantMessage } from '@/lib/chatbot/types'

export function PreferenceProposal({ message }: { message: AssistantMessage }) {
  const { answerProposal, isSending } = useChat()
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const proposal = message.preferenceProposal

  if (!proposal || proposal.status === 'closed' || message.streaming) return null

  async function answer(accept: boolean) {
    setSaving(true)
    setError('')
    try {
      await answerProposal(message.id, accept)
    } catch (err) {
      setError(
        err instanceof ChatbotApiError && err.status === 404
          ? 'This question has expired. Tell me again if you still want it remembered.'
          : 'Could not save your answer. Please try again.',
      )
    } finally {
      setSaving(false)
    }
  }

  if (proposal.status && proposal.status !== 'pending') {
    return (
      <p className="text-xs text-muted">
        {proposal.message ||
          (proposal.status === 'dismissed' ? 'Not saved.' : 'Saved.')}{' '}
        {(proposal.status === 'saved' || proposal.status === 'duplicate') && (
          <Link to="/assistant/preferences" className="font-medium text-brand hover:underline">
            My assistant preferences
          </Link>
        )}
      </p>
    )
  }

  const busy = saving || isSending
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => void answer(true)}
          disabled={busy}
          className="inline-flex items-center gap-1 rounded-full border border-healthy/40 bg-healthy-bg px-3 py-1.5 text-xs font-medium text-healthy transition-colors disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Check size={13} /> Yes, remember it
        </button>
        <button
          type="button"
          onClick={() => void answer(false)}
          disabled={busy}
          className="inline-flex items-center gap-1 rounded-full border border-line bg-surface px-3 py-1.5 text-xs font-medium text-muted transition-colors hover:bg-canvas-alt disabled:cursor-not-allowed disabled:opacity-50"
        >
          <X size={13} /> No
        </button>
      </div>
      {error && <p className="text-xs text-risk">{error}</p>}
    </div>
  )
}
