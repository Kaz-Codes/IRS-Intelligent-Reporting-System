const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


export const pkr = (v: number) => `PKR ${Math.round(v).toLocaleString('en-US')}`


export const fx = (v: number, code: string | undefined) =>
  `${code ?? ''} ${v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`.trim()


export const num = (v: number) => v.toLocaleString('en-US')


export function dateShort(input?: string | null): string {
  if (!input) return '—'
  const d = new Date(input)
  if (Number.isNaN(+d)) return '—'
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${String(d.getFullYear()).slice(2)}`
}


export const days = (n: number | null) =>
  n === null ? '—' : n <= 0 ? 'on time' : `+${n} d`


export function ordinal(n: number): string {
  const s = ['th', 'st', 'nd', 'rd']
  const v = n % 100
  return n + (s[(v - 20) % 10] || s[v] || s[0])
}


export function etaChain(history: string[], current: string | null | undefined): string {
  const all = [...history, ...(current ? [current] : [])]
  return all.map((d, i) => `${ordinal(i + 1)} ETA ${dateShort(d)}`).join(' → ')
}
