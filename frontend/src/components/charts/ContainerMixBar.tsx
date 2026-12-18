import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { CHART_SEQUENCE } from '@/theme/tokens'


const MIX_PALETTE = [...CHART_SEQUENCE, '#6D4AA7', '#9B2D5B']

export interface ContainerMixRow {
  container_type: string

  containers: number
  share_pct: number
  batches: number
  costable: number

  weighed?: number

  tonnes: number | null
  cost_per_kg: number | null
}


const CARD_W = 156
const CARD_GAP = 10
const LEADER_H = 30
const STUB = 9


const CARD_ROW_H = 132


function declutter(desired: number[], width: number): number[] {
  const half = CARD_W / 2
  const out = [...desired]
  for (let i = 0; i < out.length; i++) {
    const floor = i === 0 ? half : out[i - 1] + CARD_W + CARD_GAP
    out[i] = Math.max(out[i], floor)
  }
  for (let i = out.length - 1; i >= 0; i--) {
    const ceiling = i === out.length - 1
      ? width - half
      : out[i + 1] - CARD_W - CARD_GAP
    out[i] = Math.min(out[i], ceiling)
  }
  for (let i = 0; i < out.length; i++) {
    out[i] = Math.max(out[i], half + i * (CARD_W + CARD_GAP))
  }
  return out
}

function Callout({ row, colour }: { row: ContainerMixRow; colour: string }) {
  const tonnes = row.tonnes ?? null
  const rate = row.cost_per_kg ?? null
  const batches = row.batches ?? null
  const costable = row.costable ?? null
  const weighed = row.weighed ?? null

  return (
    <div className="w-[156px] overflow-hidden rounded-lg border border-line bg-surface shadow-sm">
      <div className="flex items-center gap-1.5 border-b border-line px-2 py-1.5"
        style={{ borderLeft: `3px solid ${colour}` }}>
        <span className="truncate text-xs font-semibold text-ink"
          title={row.container_type}>{row.container_type}</span>
        <span className="ml-auto shrink-0 text-xs font-semibold tabular-nums"
          style={{ color: colour }}>{row.share_pct}%</span>
      </div>
      <table className="w-full text-[11px] tabular-nums">
        <tbody>
          {/* NO "Containers" ROW, by instruction. The count is still what
              sizes the segment and what the share in the header is a share
              OF, and it is in the segment's own tooltip — it just does not
              need a line of its own in the table. */}
          <tr>
            <td className="px-2 py-0.5 text-muted">Shipments</td>
            <td className="px-2 py-0.5 text-right font-medium text-ink">
              {batches ?? '—'}</td>
          </tr>
          <tr>
            <td className="px-2 py-0.5 text-muted">Tonnes</td>
            <td className="px-2 py-0.5 text-right font-medium text-ink">
              {tonnes === null ? '—' : tonnes.toLocaleString()}</td>
          </tr>
          <tr className="border-t border-line/70">
            {/* NULL IS NOT ZERO. A type nothing has been costed against has
                no rate; printing 0 would say it ships free. */}
            <td className="px-2 py-0.5 text-muted">Rs / kg</td>
            <td className="px-2 py-0.5 text-right font-semibold text-ink">
              {rate === null ? 'not costed' : rate.toLocaleString()}</td>
          </tr>
          {/* EACH FIGURE'S OWN BASIS, where it is narrower than the row's.
              A figure resting on fewer shipments than the row counts has to
              say so on the row, not in a footnote — and the two bases are
              now genuinely different: freight is recorded on about a third
              of the shipments that carry a weight, so a card routinely
              reports a real tonnage beside an uncosted rate. */}
          {weighed !== null && batches !== null && weighed < batches && (
            <tr>
              <td className="px-2 pt-0.5 text-[10px] text-muted" colSpan={2}>
                {tonnes === null
                  ? `none of the ${batches} weighed`
                  : `tonnes over ${weighed} of ${batches}`}
              </td>
            </tr>
          )}
          {rate !== null && costable !== null && batches !== null
            && costable < batches && (
            <tr>
              <td className="px-2 pb-1 text-[10px] text-muted" colSpan={2}>
                rate over {costable} of {batches}
              </td>
            </tr>
          )}
          {/* WHY A REAL TONNAGE CAN SIT BESIDE "not costed", said once on
              the card rather than left to look like a contradiction. */}
          {rate === null && tonnes !== null && (
            <tr>
              <td className="px-2 pb-1 text-[10px] text-muted" colSpan={2}>
                no freight recorded yet
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

export function ContainerMixBar({ rows }: { rows: ContainerMixRow[] }) {
  const ref = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)

  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    setWidth(el.clientWidth)
  }, [])

  useEffect(() => {
    const el = ref.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  if (!rows.length) return null

  const colourOf = (i: number) => MIX_PALETTE[i % MIX_PALETTE.length]

  let run = 0
  const anchors = rows.map((r) => {
    const centre = run + r.share_pct / 2
    run += r.share_pct
    return centre / 100
  })

  const top = rows.map((_, i) => i).filter((i) => i % 2 === 0)
  const bottom = rows.map((_, i) => i).filter((i) => i % 2 === 1)

  const needed = Math.max(top.length, bottom.length) * (CARD_W + CARD_GAP)
  const roomy = width >= needed && width > 0

  const place = (side: number[]) =>
    declutter(side.map((i) => anchors[i] * width), width)

  const topX = roomy ? place(top) : []
  const bottomX = roomy ? place(bottom) : []

  const bar = (
    <div className="flex h-[42px] w-full overflow-hidden rounded-lg"
      role="img"
      aria-label={`Container mix: ${rows.map((r) => `${r.container_type} ${r.share_pct}%`).join(', ')}.`}>
      {rows.map((r, i) => (
        <div key={r.container_type}
          className="flex items-center justify-center"
          style={{ width: `${r.share_pct}%`, background: colourOf(i) }}
          title={`${r.container_type} — ${r.containers} containers, ${r.share_pct}%`}>
          {/* The share is printed INSIDE the segment only where it fits.
              Below about 7% the text would be clipped mid-digit, and the
              callout carries the same number anyway. */}
          {r.share_pct >= 7 && (
            <span className="px-1 text-[11px] font-semibold tabular-nums text-white/95">
              {r.share_pct}%
            </span>
          )}
        </div>
      ))}
    </div>
  )


  const leader = (i: number, cardX: number, dir: -1 | 1) => {
    const ax = anchors[i] * width
    const y0 = dir === -1 ? LEADER_H : 0
    const y1 = dir === -1 ? 0 : LEADER_H
    const stub = dir === -1 ? LEADER_H - STUB : STUB
    return (
      <g key={i}>
        <circle cx={ax} cy={y0} r={2.5} fill={colourOf(i)} />
        <polyline
          points={`${ax},${y0} ${ax},${stub} ${cardX},${y1}`}
          fill="none" stroke={colourOf(i)} strokeWidth={1.5}
          strokeLinecap="round" strokeLinejoin="round" />
      </g>
    )
  }

  if (!roomy) {
    return (
      <div ref={ref} className="w-full">
        {bar}
        <div className="mt-4 grid grid-cols-[repeat(auto-fill,minmax(156px,1fr))] gap-2">
          {rows.map((r, i) => (
            <Callout key={r.container_type} row={r} colour={colourOf(i)} />
          ))}
        </div>
      </div>
    )
  }

  return (
    <div ref={ref} className="w-full">
      {/* TOP: cards, then the lines that reach down to the bar. */}
      <div className="relative" style={{ height: CARD_ROW_H }}>
        {top.map((i, n) => (
          <div key={i} className="absolute bottom-0"
            style={{ left: topX[n] - CARD_W / 2 }}>
            <Callout row={rows[i]} colour={colourOf(i)} />
          </div>
        ))}
      </div>
      <svg width={width} height={LEADER_H} className="block"
        aria-hidden="true">
        {top.map((i, n) => leader(i, topX[n], -1))}
      </svg>

      {bar}

      <svg width={width} height={LEADER_H} className="block"
        aria-hidden="true">
        {bottom.map((i, n) => leader(i, bottomX[n], 1))}
      </svg>
      <div className="relative" style={{ height: CARD_ROW_H }}>
        {bottom.map((i, n) => (
          <div key={i} className="absolute top-0"
            style={{ left: bottomX[n] - CARD_W / 2 }}>
            <Callout row={rows[i]} colour={colourOf(i)} />
          </div>
        ))}
      </div>
    </div>
  )
}
