import { useState } from 'react'


export interface UseStepNavigationOptions {

  currentStep: number
  totalSteps: number

  isDirty: boolean

  clearDirty: () => void

  navigateToStep: (step: number) => void

  saveAndNavigateToStep: (step: number) => Promise<void>
}

export function useStepNavigation({
  currentStep, totalSteps, isDirty, clearDirty, navigateToStep, saveAndNavigateToStep,
}: UseStepNavigationOptions) {
  const [pendingStep, setPendingStep] = useState<number | null>(null)

  function goToStep(nextStep: number) {
    const clamped = Math.min(Math.max(nextStep, 1), totalSteps)
    if (clamped === currentStep) return
    if (isDirty) {
      setPendingStep(clamped)
    } else {
      navigateToStep(clamped)
    }
  }

  async function saveThenMove() {
    const target = pendingStep
    setPendingStep(null)
    if (target != null) await saveAndNavigateToStep(target)
  }

  function moveWithoutSaving() {
    const target = pendingStep
    setPendingStep(null)
    clearDirty()
    if (target != null) navigateToStep(target)
  }

  function cancelMove() {
    setPendingStep(null)
  }

  return { goToStep, pendingStep, saveThenMove, moveWithoutSaving, cancelMove }
}
