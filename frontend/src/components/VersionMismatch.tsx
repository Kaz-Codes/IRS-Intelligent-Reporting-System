import { TriangleAlert } from 'lucide-react'


export function VersionMismatch() {
  return (
    <div role="alert" className="rounded-xl border border-line bg-surface p-5">
      <div className="flex items-start gap-3">
        <TriangleAlert size={20} className="mt-0.5 shrink-0 text-risk" aria-hidden />
        <div className="min-w-0">
          <p className="text-sm font-semibold text-ink">
            The server is running a different version of this page.
          </p>
          <p className="mt-1 text-sm text-muted">Restart the backend (start-all.bat) and reload.</p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="mt-3 rounded-lg border border-line bg-canvas-alt px-3 py-1.5 text-sm font-medium text-ink hover:bg-canvas"
          >
            Reload
          </button>
        </div>
      </div>
    </div>
  )
}
