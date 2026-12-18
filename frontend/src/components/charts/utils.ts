function hexToRgb(hex: string): [number, number, number] {
  const n = parseInt(hex.replace('#', ''), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}


export function lerpColor(hexA: string, hexB: string, t: number): string {
  const [ar, ag, ab] = hexToRgb(hexA)
  const [br, bg, bb] = hexToRgb(hexB)
  const r = Math.round(ar + (br - ar) * t)
  const g = Math.round(ag + (bg - ag) * t)
  const b = Math.round(ab + (bb - ab) * t)
  return `rgb(${r}, ${g}, ${b})`
}


export function compactNumber(value: number): string {
  const n = Number(value)
  if (!Number.isFinite(n)) return ''
  const abs = Math.abs(n)
  const sign = n < 0 ? '-' : ''
  if (abs >= 1e9) return `${sign}${trim(abs / 1e9)}B`
  if (abs >= 1e6) return `${sign}${trim(abs / 1e6)}M`
  if (abs >= 1e3) return `${sign}${trim(abs / 1e3)}K`
  return `${sign}${trim(abs)}`
}


function trim(n: number): string {
  return (Math.round(n * 10) / 10).toString()
}


export function axisLabel(unit: string | undefined, axis: 'x' | 'y', color: string) {
  if (!unit) return undefined
  return {
    value: unit,
    position: axis === 'y' ? ('insideLeft' as const) : ('insideBottom' as const),
    angle: axis === 'y' ? -90 : 0,
    offset: axis === 'y' ? 0 : -4,
    style: { fill: color, fontSize: 11, fontWeight: 600, textAnchor: 'middle' as const },
  }
}


export const tooltipStyle = {
  separator: '',
  contentStyle: {
    background: '#2A241B',
    border: 'none',
    borderRadius: 8,
    color: '#fff',
    fontSize: 12,
  },
  labelStyle: { color: '#fff', fontWeight: 600 },
  itemStyle: { color: '#fff' },
}
