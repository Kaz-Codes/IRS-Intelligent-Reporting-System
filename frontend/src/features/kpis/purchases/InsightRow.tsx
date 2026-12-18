import { Insight } from '@/features/kpis/Insight'


export function InsightRow({ items }: { items: string[] }) {
  if (!items.length) return null
  return (
    <section aria-label="Insights"
      className="rounded-xl border border-line bg-surface p-3
        [&>*:first-child]:mt-0 xl:col-span-2">
      {items.map((text) => <Insight key={text} text={text} />)}
    </section>
  )
}
