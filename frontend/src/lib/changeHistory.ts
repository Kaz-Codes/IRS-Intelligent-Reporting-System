export interface FieldDiff {
  field: string
  label: string
  oldValue: string
  newValue: string
}

export interface HistorySection {
  key: string
  label: string
  fields: FieldDiff[]
}


export interface ChildDiffRow {
  id: string
  label: string
  changes: FieldDiff[]
}


export interface ChildSummaryRow {
  id: string
  label: string
  summary: string
}

export interface ChildCollectionDiff {
  key: string
  label: string
  updated: ChildDiffRow[]
  added: ChildSummaryRow[]
  removed: ChildSummaryRow[]
}

export interface ChangeHistoryEntry {
  id: string
  recordId: string
  changeType: 'Update' | 'Delete'
  changedBy: string
  changedById: string
  changedAt: string // ISO datetime
  isReverted: boolean
  revertedBy?: string
  revertedAt?: string

  isRevert: boolean
  sections: HistorySection[]
  collections: ChildCollectionDiff[]
}


export function hasVisibleChanges(entry: ChangeHistoryEntry): boolean {
  return (
    entry.sections.some((s) => s.fields.length > 0) ||
    entry.collections.some((c) => c.updated.length || c.added.length || c.removed.length)
  )
}


export function isRevertable(entries: ChangeHistoryEntry[], entry: ChangeHistoryEntry): boolean {
  if (entry.isReverted) return false
  const newestActive = entries.find((e) => !e.isReverted)
  return newestActive?.id === entry.id
}


export function mulberry32(seed: number) {
  return () => {
    seed |= 0
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}


export function seedFrom(text: string): number {
  let h = 0
  for (let i = 0; i < text.length; i++) h = (Math.imul(h, 31) + text.charCodeAt(i)) | 0
  return h || 1
}

const STAFF = ['Demo Staff 1', 'Demo Staff 2', 'Demo Staff 3', 'Demo Staff 4', 'Demo Staff 5'] as const

export interface FieldSpec {
  key: string
  label: string
  kind: 'text' | 'date' | 'number' | 'money'

  options?: readonly string[]
}

export interface SectionSpec {
  key: string
  label: string
  fields: FieldSpec[]
}

export interface CollectionSpec {
  key: string
  label: string

  rowNoun: string
  fields: FieldSpec[]
}

function randomValue(rng: () => number, spec: FieldSpec): string {
  if (spec.kind === 'date') {
    const base = new Date('2026-01-01').getTime()
    const d = new Date(base + Math.floor(rng() * 200) * 86_400_000)
    return d.toISOString().slice(0, 10)
  }
  if (spec.kind === 'number') return String(Math.floor(rng() * 500) + 1)
  if (spec.kind === 'money') return String(Math.floor(rng() * 50_000) + 500)
  if (spec.options?.length) return spec.options[Math.floor(rng() * spec.options.length)]
  return `Value ${Math.floor(rng() * 900) + 100}`
}


function randomFieldDiff(rng: () => number, spec: FieldSpec): FieldDiff {
  let oldValue = randomValue(rng, spec)
  let newValue = randomValue(rng, spec)
  let guard = 0
  while (newValue === oldValue && guard++ < 5) newValue = randomValue(rng, spec)
  return { field: spec.key, label: spec.label, oldValue, newValue }
}


export function buildMockHistory(
  recordId: string,
  sections: SectionSpec[],
  collections: CollectionSpec[],
): ChangeHistoryEntry[] {
  const rng = mulberry32(seedFrom(recordId))
  const entryCount = Math.floor(rng() * 5) // 0–4 entries; many records have none

  const entries: ChangeHistoryEntry[] = []
  let cursor = new Date('2026-08-01T09:00:00Z').getTime() - entryCount * 3 * 86_400_000

  for (let i = 0; i < entryCount; i++) {
    cursor += Math.floor(rng() * 3 + 1) * 86_400_000
    const changedBy = STAFF[Math.floor(rng() * STAFF.length)]

    const entrySections: HistorySection[] = sections.map((s) => {
      const touched = s.fields.filter(() => rng() < 0.35)
      return { key: s.key, label: s.label, fields: touched.map((f) => randomFieldDiff(rng, f)) }
    })

    const entryCollections: ChildCollectionDiff[] = collections.map((c) => {
      const updated: ChildDiffRow[] = []
      const added: ChildSummaryRow[] = []
      const removed: ChildSummaryRow[] = []

      const roll = rng()
      if (roll < 0.18) {
        const rowLabel = `${c.rowNoun} ${Math.floor(rng() * 3) + 1}`
        const touched = c.fields.filter(() => rng() < 0.5)
        if (touched.length) {
          updated.push({
            id: `${recordId}-${c.key}-${i}`,
            label: rowLabel,
            changes: touched.map((f) => randomFieldDiff(rng, f)),
          })
        }
      } else if (roll < 0.26) {
        added.push({
          id: `${recordId}-${c.key}-add-${i}`,
          label: `${c.rowNoun} ${Math.floor(rng() * 3) + 3}`,
          summary: randomValue(rng, c.fields[0]),
        })
      } else if (roll < 0.32) {
        removed.push({
          id: `${recordId}-${c.key}-rm-${i}`,
          label: `${c.rowNoun} ${Math.floor(rng() * 3) + 1}`,
          summary: randomValue(rng, c.fields[0]),
        })
      }

      return { key: c.key, label: c.label, updated, added, removed }
    })

    entries.push({
      id: `${recordId}-h${i}`,
      recordId,
      changeType: 'Update',
      changedBy,
      changedById: changedBy,
      changedAt: new Date(cursor).toISOString(),
      isReverted: false,
      isRevert: false,
      sections: entrySections,
      collections: entryCollections,
    })
  }

  const withChanges = entries.filter(hasVisibleChanges)

  if (withChanges.length > 1 && rng() < 0.3) {
    const idx = 1 + Math.floor(rng() * (withChanges.length - 1))
    const target = withChanges[idx]
    target.isReverted = true
    target.revertedBy = STAFF[Math.floor(rng() * STAFF.length)]
    target.revertedAt = new Date(+new Date(target.changedAt) + 86_400_000).toISOString()
  }

  return withChanges.slice().reverse()
}
