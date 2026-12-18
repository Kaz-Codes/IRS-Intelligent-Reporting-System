import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Pencil, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import {
  ChatbotApiError,
  deletePreference,
  fetchPreferences,
  updatePreference,
} from '@/lib/chatbot/api'
import {
  PREFERENCE_MAX_CHARS,
  PREFERENCE_MAX_PER_USER,
  type PreferenceCategory,
  type UserPreference,
} from '@/lib/chatbot/types'

const QUERY_KEY = ['assistant-preferences']

function errorText(err: unknown, fallback: string): string {
  if (err instanceof ChatbotApiError && err.status === 409) return 'You already have that preference.'
  if (err instanceof ChatbotApiError && err.status === 404) return 'That preference no longer exists.'
  return fallback
}

function PreferenceRow({
  preference,
  categories,
  maxChars,
  onDelete,
}: {
  preference: UserPreference
  categories: PreferenceCategory[]
  maxChars: number
  onDelete: (p: UserPreference) => void
}) {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const [text, setText] = useState(preference.text)
  const [category, setCategory] = useState(preference.category)
  const [error, setError] = useState('')

  const save = useMutation({
    mutationFn: () => updatePreference(preference.id, { category, text: text.trim() }),
    onSuccess: () => {
      setEditing(false)
      setError('')
      void queryClient.invalidateQueries({ queryKey: QUERY_KEY })
    },
    onError: (err) => setError(errorText(err, 'Could not save the change. Please try again.')),
  })

  if (!editing) {
    return (
      <li className="flex items-start justify-between gap-3 py-3">
        <div className="min-w-0">
          <p className="text-sm text-ink">{preference.text}</p>
          <p className="mt-0.5 text-xs text-muted">{preference.category_label}</p>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Edit "${preference.text}"`}
            onClick={() => {
              setText(preference.text)
              setCategory(preference.category)
              setError('')
              setEditing(true)
            }}
          >
            <Pencil size={14} />
          </Button>
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Delete "${preference.text}"`}
            onClick={() => onDelete(preference)}
            className="hover:text-risk"
          >
            <Trash2 size={14} />
          </Button>
        </div>
      </li>
    )
  }

  const trimmed = text.trim()
  return (
    <li className="py-3">
      <form
        className="flex flex-col gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          if (trimmed) save.mutate()
        }}
      >
        <label className="text-xs text-muted" htmlFor={`pref-text-${preference.id}`}>
          Preference
        </label>
        <input
          id={`pref-text-${preference.id}`}
          value={text}
          maxLength={maxChars}
          onChange={(e) => setText(e.target.value)}
          className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink"
          autoFocus
        />
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs text-muted" htmlFor={`pref-cat-${preference.id}`}>
            Kind
          </label>
          <select
            id={`pref-cat-${preference.id}`}
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-lg border border-line bg-surface px-2 py-1.5 text-sm text-ink"
          >
            {categories.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
          <span className="ml-auto text-xs text-muted">
            {text.length}/{maxChars}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <Button type="submit" size="sm" disabled={!trimmed || save.isPending}>
            {save.isPending ? 'Saving…' : 'Save'}
          </Button>
          <Button type="button" variant="ghost" size="sm" onClick={() => setEditing(false)}>
            Cancel
          </Button>
        </div>
        {error && <p className="text-xs text-risk">{error}</p>}
      </form>
    </li>
  )
}

export function AssistantPreferences() {
  const queryClient = useQueryClient()
  const { data, isLoading, isError } = useQuery({ queryKey: QUERY_KEY, queryFn: () => fetchPreferences() })
  const [toDelete, setToDelete] = useState<UserPreference | null>(null)
  const [deleteError, setDeleteError] = useState('')

  const remove = useMutation({
    mutationFn: (id: number) => deletePreference(id),
    onSuccess: () => {
      setToDelete(null)
      setDeleteError('')
      void queryClient.invalidateQueries({ queryKey: QUERY_KEY })
    },
    onError: (err) => {
      setToDelete(null)
      setDeleteError(errorText(err, 'Could not delete it. Please try again.'))
    },
  })

  const preferences = data?.preferences ?? []
  const maxPerUser = data?.max_per_user ?? PREFERENCE_MAX_PER_USER
  const maxChars = data?.max_chars ?? PREFERENCE_MAX_CHARS

  return (
    <div className="mx-auto w-full max-w-2xl">
      <Link
        to="/assistant"
        className="inline-flex items-center gap-1 text-xs font-medium text-muted hover:text-ink"
      >
        <ArrowLeft size={13} /> Back to the assistant
      </Link>
      <h1 className="mt-3 font-display text-2xl font-bold text-navy">My assistant preferences</h1>
      <p className="mt-1 text-sm text-muted">
        How you like the assistant's answers presented. To add one, tell the assistant, for example
        "always give amounts in millions", and answer Yes. They change presentation only, never which
        data is used, and every answer still shows its unit of measure and currency. Only you can see
        these.
      </p>

      <div className="mt-5 rounded-2xl border border-line bg-surface px-4">
        {isLoading ? (
          <p className="py-4 text-sm text-muted">Loading…</p>
        ) : isError ? (
          <p className="py-4 text-sm text-risk">Could not load your preferences. Please try again.</p>
        ) : preferences.length === 0 ? (
          <p className="py-4 text-sm text-muted">You have no saved preferences yet.</p>
        ) : (
          <ul className="divide-y divide-line">
            {preferences.map((p) => (
              <PreferenceRow
                key={`${p.id}-${p.updated_at}`}
                preference={p}
                categories={data?.categories ?? []}
                maxChars={maxChars}
                onDelete={setToDelete}
              />
            ))}
          </ul>
        )}
      </div>
      {!isLoading && !isError && (
        <p className="mt-2 text-xs text-muted">
          {preferences.length} of {maxPerUser} saved.
        </p>
      )}
      {deleteError && <p className="mt-2 text-xs text-risk">{deleteError}</p>}

      <ConfirmDialog
        open={toDelete !== null}
        title="Delete this preference?"
        description={toDelete ? `"${toDelete.text}" will no longer be applied to your answers.` : ''}
        confirmLabel="Delete"
        confirmingLabel="Deleting…"
        confirming={remove.isPending}
        onConfirm={() => toDelete && remove.mutate(toDelete.id)}
        onCancel={() => setToDelete(null)}
      />
    </div>
  )
}
