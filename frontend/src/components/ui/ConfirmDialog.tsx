import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'
import { Button } from '@/components/ui/button'


export function ConfirmDialog({
  open, title, description, confirmLabel, confirmingLabel, confirming, danger, onConfirm, onCancel,
  secondaryLabel, onSecondary,
}: {
  open: boolean
  title: string
  description: React.ReactNode
  confirmLabel: string
  confirmingLabel?: string
  confirming?: boolean

  danger?: boolean
  onConfirm: () => void
  onCancel: () => void

  secondaryLabel?: string
  onSecondary?: () => void
}) {
  const panelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    panelRef.current?.focus()
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onCancel()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [open, onCancel])

  if (!open) return null

  return createPortal(
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={onCancel}
    >
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="confirm-dialog-title"
        aria-describedby="confirm-dialog-desc"
        tabIndex={-1}
        className="w-full max-w-sm rounded-xl border border-line bg-surface p-5 shadow-lg focus:outline-none"
        onClick={(e) => e.stopPropagation()}
      >
        <h2 id="confirm-dialog-title" className="font-display text-base font-bold text-navy">
          {title}
        </h2>
        <p id="confirm-dialog-desc" className="mt-1.5 text-sm text-muted">
          {description}
        </p>
        <div className="mt-5 flex flex-col gap-2">
          <Button
            onClick={onConfirm}
            disabled={confirming}
            className={danger === false ? undefined : 'border-[var(--color-risk)] bg-[var(--color-risk)] text-white hover:bg-[var(--color-risk)]/90'}
          >
            {confirming ? (confirmingLabel ?? 'Working…') : confirmLabel}
          </Button>
          {secondaryLabel && onSecondary && (
            <Button variant="outline" onClick={onSecondary} disabled={confirming}>{secondaryLabel}</Button>
          )}
          <Button variant="ghost" onClick={onCancel} disabled={confirming}>Cancel</Button>
        </div>
      </div>
    </div>,
    document.body,
  )
}
