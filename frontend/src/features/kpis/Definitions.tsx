import { useState } from 'react'
import { ChevronDown } from 'lucide-react'


export function Definitions({ title = 'Metric definitions', items }: {
  title?: string
  items: { term: string; text: string }[]
}) {
  const [open, setOpen] = useState(false)
  return (
    <div className="rounded-xl border border-line bg-surface">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open}
        className="flex w-full items-center justify-between px-4 py-3 text-sm font-semibold text-ink">
        {title}
        <ChevronDown size={16} className={open ? 'rotate-180 transition-transform' : 'transition-transform'} />
      </button>
      {open && (
        <dl className="space-y-2 border-t border-line px-4 py-3 text-sm">
          {items.map((i) => (
            <div key={i.term}>
              <dt className="font-semibold text-ink">{i.term}</dt>
              <dd className="text-muted">{i.text}</dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  )
}
