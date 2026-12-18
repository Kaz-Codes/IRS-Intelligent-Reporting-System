export type CardTone = 'info' | undefined

export function toneClasses(tone: CardTone): string {
  if (tone === 'info') return 'bg-info-bg border-info/40'
  return ''
}
