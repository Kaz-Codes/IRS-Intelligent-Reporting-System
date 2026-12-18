const PALETTE = [
  '#B87F09',  // gold
  '#0F766E',  // teal
  '#B4531A',  // burnt orange
  '#3E6E9E',  // blue
  '#7A4E9B',  // violet
  '#3B4654',  // slate
  '#8C3A5A',  // wine
  '#8A6E2F',  // olive — spare
]


export function branchColours(order: string[]): (branch: string) => string {
  const index = new Map(order.map((name, i) => [name, i]))
  return (branch: string) => {
    const i = index.get(branch)
    return i === undefined || i >= PALETTE.length
      ? PALETTE[PALETTE.length - 1]
      : PALETTE[i]
  }
}

export const BRANCH_PALETTE_SIZE = PALETTE.length
