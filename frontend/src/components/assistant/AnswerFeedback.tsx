import { useState } from 'react'
import { ThumbsDown, ThumbsUp } from 'lucide-react'
import { useChat } from '@/lib/chatbot/ChatProvider'
import { FEEDBACK_NOTE_MAX_CHARS, type AssistantMessage, type FeedbackRating } from '@/lib/chatbot/types'
import { cn } from '@/lib/utils'

export function AnswerFeedback({ message }: { message: AssistantMessage }) {
  const { rateAnswer } = useChat()
  const saved = message.meta?.feedback
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [noteOpen, setNoteOpen] = useState(false)
  const [note, setNote] = useState(saved?.note ?? '')

  if (!message.meta?.turnId || message.streaming || message.failed) return null

  async function rate(rating: FeedbackRating, withNote?: string) {
    setSaving(true)
    setError('')
    try {
      await rateAnswer(message.id, rating, withNote)
      setNoteOpen(rating === -1 && withNote === undefined)
    } catch {
      setError('Could not save your rating. Please try again.')
    } finally {
      setSaving(false)
    }
  }

  const button = (rating: FeedbackRating, label: string, Icon: typeof ThumbsUp) => {
    const chosen = saved?.rating === rating
    return (
      <button
        type="button"
        onClick={() => {
          if (rating === -1) setNote('')
          void rate(rating)
        }}
        disabled={saving}
        aria-label={label}
        aria-pressed={chosen}
        title={label}
        className={cn(
          'inline-flex h-7 w-7 items-center justify-center rounded-md border transition-colors disabled:opacity-50',
          chosen
            ? rating === 1
              ? 'border-healthy/40 bg-healthy-bg text-healthy'
              : 'border-risk/40 bg-risk-bg text-risk'
            : 'border-transparent text-muted hover:border-line hover:bg-canvas-alt',
        )}
      >
        <Icon size={14} fill={chosen ? 'currentColor' : 'none'} />
      </button>
    )
  }

  return (
    <div className="flex flex-col gap-2 pt-1">
      <div className="flex items-center gap-1">
        {button(1, 'Good answer', ThumbsUp)}
        {button(-1, 'Bad answer', ThumbsDown)}
        {saved && !noteOpen && (
          <span className="ml-1 text-xs text-muted">
            {saved.rating === 1 ? 'Thanks for the feedback.' : saved.note ? `Noted: ${saved.note}` : 'Thanks, noted.'}
          </span>
        )}
      </div>
      {noteOpen && saved?.rating === -1 && (
        <form
          className="flex flex-col gap-1.5"
          onSubmit={(e) => {
            e.preventDefault()
            void rate(-1, note.trim())
          }}
        >
          <label className="text-xs text-muted" htmlFor={`note-${message.id}`}>
            What was wrong? (optional)
          </label>
          <textarea
            id={`note-${message.id}`}
            value={note}
            maxLength={FEEDBACK_NOTE_MAX_CHARS}
            rows={2}
            onChange={(e) => setNote(e.target.value)}
            className="w-full resize-none rounded-lg border border-line bg-surface px-2.5 py-1.5 text-sm"
          />
          <div className="flex items-center gap-2">
            <button
              type="submit"
              disabled={saving || !note.trim()}
              className="rounded-md bg-brand px-2.5 py-1 text-xs font-medium text-on-brand disabled:opacity-50"
            >
              Send note
            </button>
            <button
              type="button"
              onClick={() => setNoteOpen(false)}
              className="rounded-md px-2.5 py-1 text-xs text-muted hover:bg-canvas-alt"
            >
              Skip
            </button>
            <span className="ml-auto text-xs text-muted">
              {note.length}/{FEEDBACK_NOTE_MAX_CHARS}
            </span>
          </div>
        </form>
      )}
      {error && <p className="text-xs text-risk">{error}</p>}
    </div>
  )
}
