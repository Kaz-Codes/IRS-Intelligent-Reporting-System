import type { PackingOutstandingItem, PackingProgress } from '@/lib/api/logisticsMap'


export const PACKING_PROGRESS_OPTIONS: PackingProgress[] = ['Not started', 'Partly packed', 'Fully packed']

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`


function outstandingTitle(items: PackingOutstandingItem[]): string {
  return items
    .map((it) => {
      const job = [it.jobNo, it.component].filter(Boolean).join(' · ')
      return `${job ? `${job} — ` : ''}${it.itemName || 'Unnamed item'}: ${it.remaining} of ${it.quantity} left`
    })
    .join('\n')
}


export function PackingProgressTag({
  progress, unallocatedItems, unallocatedJobs, outstanding, onClick,
}: {
  progress: PackingProgress
  unallocatedItems: number
  unallocatedJobs: number
  outstanding: PackingOutstandingItem[]
  onClick?: () => void
}) {
  if (progress === 'Fully packed') return null

  const base = 'inline-block rounded px-1.5 py-0.5 text-[10.5px] font-medium'
  const clickable = onClick ? ' cursor-pointer hover:underline' : ''
  const handle = onClick ? (e: React.MouseEvent) => { e.stopPropagation(); onClick() } : undefined

  if (progress === 'Not started') {
    return (
      <span className={`${base} bg-canvas-alt text-muted${clickable}`} onClick={handle}
        title="No package has been added to any batch of this order yet">
        Packing not started yet
      </span>
    )
  }

  return (
    <span className={`${base} bg-[var(--color-watch-bg)] text-[var(--color-watch)]${clickable}`} onClick={handle}
      title={outstandingTitle(outstanding)}>
      {plural(unallocatedJobs, 'job', 'jobs')} · {plural(unallocatedItems, 'item', 'items')} not packed
    </span>
  )
}
