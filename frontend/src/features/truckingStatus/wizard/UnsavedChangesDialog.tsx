import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import { Button } from '@/components/ui/button'


export function UnsavedChangesDialog({
  open,
  onSaveAndMove,
  onMoveWithout,
  onCancel,
}: {
  open: boolean
  onSaveAndMove: () => void
  onMoveWithout: () => void
  onCancel: () => void
}) {
  const panelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    panelRef.current?.focus()
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onCancel()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open, onCancel])

  if (!open) return null

  return createPortal(

    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      onClick={onCancel}
    >
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="unsaved-title"
        tabIndex={-1}
        className="w-full max-w-md rounded-xl border border-line bg-surface p-6 shadow-lg focus:outline-none"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 id="unsaved-title" className="text-base font-semibold text-ink">
          Unsaved changes
        </h2>
        <p className="mt-2 text-sm text-muted">
          You've edited this step. Save your changes before moving, or move without saving?
        </p>
        <div className="mt-6 flex flex-wrap justify-end gap-2">
          <Button type="button" variant="outline" onClick={onCancel}>
            Cancel
          </Button>
          <Button type="button" variant="outline" onClick={onMoveWithout}>
            Move without saving
          </Button>
          <Button type="button" onClick={onSaveAndMove}>
            Save and move
          </Button>
        </div>
      </div>
    </div>,
    document.body,
  )
}
