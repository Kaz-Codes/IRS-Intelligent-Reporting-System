import type { PageKey } from '@/theme/tokens'
import { PageHeader } from '@/components/PageHeader'


export function KpisWip({ title, module }: { title: string; module: PageKey }) {
  return (
    <div>
      <PageHeader title={title} module={module} />
      <p className="text-sm text-muted">Work in progress.</p>
    </div>
  )
}
