const group = (v: number, digits: number) =>
  v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })

export function money(v: number | null | undefined): string {
  if (v === null || v === undefined) return '—'
  if (Math.abs(v) >= 1_000_000) return `PKR ${group(v / 1_000_000, 1)}M`
  if (Math.abs(v) >= 1_000) return `PKR ${group(v / 1_000, 0)}k`
  return `PKR ${group(v, 0)}`
}

export const pct = (v: number | null | undefined) =>
  v === null || v === undefined ? '—' : `${group(v, 1)}%`

export const days = (v: number | null | undefined) =>
  v === null || v === undefined ? '—' : group(v, 1)


export function dateDmy(v: string | null | undefined): string {
  if (!v) return '—'
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(v)
  return m ? `${m[3]}-${m[2]}-${m[1]}` : v
}

export const count = (v: number | null | undefined) =>
  v === null || v === undefined ? '—' : group(Math.trunc(v), 0)


export function kpiValue(kind: string, v: number | null | undefined): string {
  if (v === null || v === undefined) return '—'
  switch (kind) {
    case 'x': return `${v.toFixed(1)}x`
    case 'days': return `${group(v, 1)} days`
    case 'pct': return pct(v)
    case 'pts': return `${v.toFixed(1)} pts`
    case 'lines': return `${group(Math.trunc(v), 0)} lines`
    case 'money': return money(v)
    case 'count': return count(v)
    default: return group(v, 0)
  }
}
