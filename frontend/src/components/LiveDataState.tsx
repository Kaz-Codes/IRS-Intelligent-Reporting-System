import { ShieldAlert } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import { ApiError } from '@/lib/api/auth'

function Bar({ className = '' }: { className?: string }) {
  return <div className={`animate-pulse rounded bg-line/70 motion-reduce:animate-none ${className}`} />
}


function DashboardSkeleton() {
  return (
    <div className="flex flex-col gap-6" aria-hidden>
      <Card>
        <CardContent className="p-6">
          <Bar className="h-3.5 w-24" />
          <Bar className="mt-3 h-9 w-56" />
          <Bar className="mt-5 h-[180px] w-full" />
        </CardContent>
      </Card>

      <div className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] gap-4">
        {Array.from({ length: 5 }).map((_, i) => (
          <Card key={i}>
            <CardContent className="p-5">
              <Bar className="h-3 w-20" />
              <Bar className="mt-3 h-7 w-16" />
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardContent className="p-5">
            <Bar className="h-3.5 w-28" />
            <Bar className="mt-4 h-[300px] w-full" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-5">
            <Bar className="h-3.5 w-28" />
            <Bar className="mt-4 h-[300px] w-full" />
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

export function LiveDataState({ isLoading, isFetching = false, isError, error, skeleton = 'panel' }: {
  isLoading: boolean

  isFetching?: boolean
  isError: boolean
  error: unknown

  skeleton?: 'dashboard' | 'panel'
}) {
  if (isLoading || isFetching) {
    if (skeleton === 'dashboard') return <DashboardSkeleton />
    return (
      <Card>
        <CardContent className="p-8 text-center text-sm text-muted">Loading live data…</CardContent>
      </Card>
    )
  }
  if (!isError) return null
  return (
    <Card>
      <CardContent className="flex items-start gap-2 p-5 text-sm text-risk">
        <ShieldAlert size={16} className="mt-0.5 shrink-0" />
        <span>
          {error instanceof ApiError && error.status === 401
            ? 'Signed in, but not with an account the backend recognizes yet — only the seeded admin account has live access right now.'
            : error instanceof ApiError && error.status === 403
              ? "Signed in, but this account doesn't have permission to use this feature."
              : 'Could not reach the backend — is it running?'}
        </span>
      </CardContent>
    </Card>
  )
}
