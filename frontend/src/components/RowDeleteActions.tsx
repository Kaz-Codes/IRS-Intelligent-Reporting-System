import { useState } from 'react'
import { Trash2, Undo2, Loader2 } from 'lucide-react'

export function RowDeleteActions({
  isDeleted, busy, label, onDelete, onUndo,
}: {
  isDeleted: boolean

  busy?: boolean

  label: string
  onDelete: () => void
  onUndo: () => void
}) {
  const [confirming, setConfirming] = useState(false)

  if (busy) {
    return (
      <span className="inline-flex h-7 w-7 items-center justify-center text-muted">
        <Loader2 size={14} className="animate-spin" />
      </span>
    )
  }

  if (isDeleted) {
    return (
      <button
        type="button"
        onClick={onUndo}
        title={`Restore ${label}`}
        aria-label={`Restore ${label}`}
        className="inline-flex h-7 w-7 items-center justify-center rounded border border-[var(--color-healthy)] text-[var(--color-healthy)] transition-colors hover:bg-[var(--color-healthy-bg)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50"
      >
        <Undo2 size={14} />
      </button>
    )
  }

  if (confirming) {
    return (
      <span className="inline-flex items-center gap-1">
        <button
          type="button"
          onClick={() => { setConfirming(false); onDelete() }}
          className="rounded border border-[var(--color-risk)] bg-[var(--color-risk-bg)] px-2 py-1 text-[11px] font-semibold text-[var(--color-risk)]"
        >
          Delete?
        </button>
        <button
          type="button"
          onClick={() => setConfirming(false)}
          className="rounded border border-line px-2 py-1 text-[11px] text-muted hover:border-muted"
        >
          No
        </button>
      </span>
    )
  }

  return (
    <button
      type="button"
      onClick={() => setConfirming(true)}
      title={`Delete ${label}`}
      aria-label={`Delete ${label}`}
      className="inline-flex h-7 w-7 items-center justify-center rounded border border-line text-muted transition-colors hover:border-[var(--color-risk)] hover:text-[var(--color-risk)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50"
    >
      <Trash2 size={14} />
    </button>
  )
}


export const DELETED_ROW_CLASS = 'opacity-55 line-through decoration-[var(--color-risk)]/60'
