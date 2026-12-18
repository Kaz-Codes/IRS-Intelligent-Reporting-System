export interface SubmitRequirement {

  message: string

  step: number

  stepLabel: string
}


export function requirementsTooltip(
  requirements: SubmitRequirement[],
): string | undefined {
  if (requirements.length === 0) return undefined
  return `Still needed to submit:\n• ${requirements.map((r) => r.message).join('\n• ')}`
}
