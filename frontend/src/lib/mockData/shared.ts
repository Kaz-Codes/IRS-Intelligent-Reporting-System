export function mulberry32(seed: number) {
  let s = seed
  return function random() {
    s |= 0
    s = (s + 0x6d2b79f5) | 0
    let t = Math.imul(s ^ (s >>> 15), 1 | s)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

export function randInt(rng: () => number, min: number, max: number): number {
  return Math.floor(rng() * (max - min + 1)) + min
}

export function choice<T>(rng: () => number, arr: readonly T[]): T {
  return arr[Math.floor(rng() * arr.length)]
}

export function recentDate(rng: () => number, maxDaysAgo = 120): Date {
  const d = new Date()
  d.setDate(d.getDate() - randInt(rng, 0, maxDaysAgo))
  return d
}

export const BRANCHES = ['Lahore', 'Karachi', 'Faisalabad', 'Multan'] as const
export const SUPPLIERS = ['Demo Supplier 1', 'Demo Supplier 2', 'Demo Supplier 3', 'Demo Supplier 4', 'Demo Supplier 5'] as const
export const ITEMS = [
  'Tap Handle 1/2"', 'Thread Gauge', 'Bolt Tensioner', 'Plain Washer M16', 'Three Jaws Chuck',
  'Round Bar', 'Hex Bar', 'Square Bar',
] as const
export const CUSTOMERS = ['Demo Customer 1', 'Demo Customer 2', 'Demo Customer 3', 'Demo Customer 4'] as const
export const ITEM_CATEGORIES = [
  'Fasteners', 'Tools', 'Bearings', 'Electricals', 'Consumables',
] as const
export const MODES_OF_PURCHASE = ['Local Purchase', 'Import', 'Direct Purchase', 'Tender'] as const
export const SOURCING_OFFICERS = ['Demo Sourcing Officer 1', 'Demo Sourcing Officer 2', 'Demo Sourcing Officer 3', 'Demo Sourcing Officer 4'] as const
