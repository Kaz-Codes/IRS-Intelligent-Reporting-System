import { Lightbulb } from 'lucide-react'


export function Insight({ text }: { text?: string | null }) {
  if (!text) return null
  return (
    <div className="mt-2 flex gap-1.5 rounded-md border border-line/70 bg-canvas-alt
      px-2.5 py-1.5 text-xs leading-relaxed text-ink">
      <Lightbulb size={13} className="mt-[2px] shrink-0 text-brand" aria-hidden />
      <p>
        <span className="mr-1 font-semibold">Insight.</span>
        {text}
      </p>
    </div>
  )
}
