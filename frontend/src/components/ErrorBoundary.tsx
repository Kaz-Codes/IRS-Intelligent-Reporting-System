import { Component, type ErrorInfo, type ReactNode } from 'react'
import { TriangleAlert } from 'lucide-react'


interface Props {
  children: ReactNode

  resetKey?: string | number

  what?: string
}

interface State {
  error: Error | null
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: unknown): State {
    return { error: error instanceof Error ? error : new Error(String(error)) }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('ErrorBoundary caught a render error:', error, info.componentStack)
  }

  componentDidUpdate(prev: Props) {
    if (this.state.error && prev.resetKey !== this.props.resetKey) {
      this.setState({ error: null })
    }
  }

  render() {
    const { error } = this.state
    if (!error) return this.props.children
    const what = this.props.what ?? 'This page'
    return (
      <div role="alert" className="rounded-xl border border-line bg-surface p-5">
        <div className="flex items-start gap-3">
          <TriangleAlert size={20} className="mt-0.5 shrink-0 text-risk" aria-hidden />
          <div className="min-w-0">
            <p className="text-sm font-semibold text-ink">{what} could not be displayed</p>
            <p className="mt-1 break-words text-sm text-muted">{error.message || 'Unknown error'}</p>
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
}


export function CrashProbe() {
  if (import.meta.env?.DEV && new URLSearchParams(window.location.search).has('__crash')) {
    throw new Error('Forced crash (?__crash) to exercise the error boundary')
  }
  return null
}
