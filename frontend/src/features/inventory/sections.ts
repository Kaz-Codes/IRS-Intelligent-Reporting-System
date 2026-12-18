export type Band = 'foundry' | 'machine_shop'

export interface StoresSection {
  band: Band

  code: string

  branch: string
  fullName: string

  shortLabel: string

  possessive: string
}

export const BAND_META: Record<Band, { title: string; accent: string; tint: string }> = {
  foundry: {
    title: 'Foundries',
    accent: 'var(--section-foundry-accent)',
    tint: 'var(--section-foundry-tint)',
  },
  machine_shop: {
    title: 'Machine Shops',
    accent: 'var(--section-machine-accent)',
    tint: 'var(--section-machine-tint)',
  },
}

export const STORES_SECTIONS: StoresSection[] = [
  {
    band: 'foundry',
    code: 'DCL',
    branch: 'DemoCast (Pvt) Ltd.',
    fullName: 'DemoCast',
    shortLabel: 'DCL',
    possessive: "DemoCast's",
  },
  {
    band: 'foundry',
    code: 'NBL2',
    branch: 'Northstar Brothers (Pvt.) Ltd. (Unit-II)',
    fullName: 'Northstar Brothers Unit II',
    shortLabel: 'NBL-II',
    possessive: "Northstar Brothers Unit II's",
  },
  {
    band: 'machine_shop',
    code: 'BF',
    branch: 'Blueforge Engineering (Pvt) Ltd.',
    fullName: 'Blueforge Engineering',
    shortLabel: 'BF',
    possessive: "Blueforge Engineering's",
  },
  {
    band: 'machine_shop',
    code: 'NEN',
    branch: 'Northstar Engineering (Pvt) Ltd.',
    fullName: 'Northstar Engineering',
    shortLabel: 'NEN',
    possessive: "Northstar Engineering's",
  },
  {
    band: 'machine_shop',
    code: 'BF2',
    branch: 'Blueforge Engineering (Pvt) Ltd. (Unit-II)',
    fullName: 'Blueforge Engineering Unit II',
    shortLabel: 'BF-II',
    possessive: "Blueforge Engineering Unit II's",
  },
]

export const BANDS: Band[] = ['foundry', 'machine_shop']

export const sectionsIn = (band: Band) =>
  STORES_SECTIONS.filter((s) => s.band === band)
