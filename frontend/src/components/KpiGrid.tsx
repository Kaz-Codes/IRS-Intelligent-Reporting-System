import { Children, type ReactNode } from 'react'
import { cn } from '@/lib/utils'


const PER_ROW = 3

export function KpiGrid({ children, className }: { children: ReactNode; className?: string }) {
  const tiles = Children.toArray(children)
  const remainder = tiles.length % PER_ROW

  return (
    <div className={cn('grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-6', className)}>
      {tiles.map((tile, i) => {
        const inLastRow = remainder !== 0 && i >= tiles.length - remainder
        return (
          <div
            key={i}
            className={cn(
              'min-w-0 [&>*]:h-full',
              tiles.length % 2 === 1 && i === tiles.length - 1 && 'sm:col-span-2',
              inLastRow
                ? remainder === 1 ? 'lg:col-span-6' : 'lg:col-span-3'
                : 'lg:col-span-2',
            )}
          >
            {tile}
          </div>
        )
      })}
    </div>
  )
}
