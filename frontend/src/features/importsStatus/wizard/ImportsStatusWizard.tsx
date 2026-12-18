import { useCallback, useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import { FormProvider, useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import type { z } from 'zod'
import { PageHeader } from '@/components/PageHeader'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { useAuth } from '@/features/auth/AuthContext'
import { can } from '@/lib/roleAccess'
import { ApiError } from '@/lib/api/client'
import {
  getConsignment, createConsignment, updateConsignmentApi, submitConsignmentApi,
  type ConsignmentPayload,
} from '@/lib/api/imports'
import {
  draftToPayload, apiToDraft, syncItemBackendIds, syncPaymentBackendIds,
  syncAddendumBackendIds, type WizardMasters,
} from '@/lib/api/importsMap'
import {
  consignmentDraftSchema, DRAFT_DEFAULT_VALUES, WIZARD_STEPS, CLOSED_STATUS,
  type ConsignmentDraft, type ConsignmentItem, type Payment, type Addendum,
} from '../schema'
import { MastersProvider, useMasters } from './MastersContext'
import { BatchProvider } from './BatchContext'
import type { ApiConsignment } from '@/lib/api/imports'
import { WizardStepper } from '@/components/ui/WizardStepper'
import { useStepNavigation } from '@/lib/useStepNavigation'
import { Step1Consignment } from './steps/Step1Consignment'
import { Step2Finance } from './steps/Step2Finance'
import { Step3Shipping } from './steps/Step3Shipping'
import { Step4Payments } from './steps/Step4Payments'
import { Step5StatusRemarks } from './steps/Step5StatusRemarks'
import { Step6Clearance } from './steps/Step6Clearance'

const STEP_COMPONENTS = [
  Step1Consignment, Step2Finance, Step3Shipping, Step4Payments,
  Step5StatusRemarks, Step6Clearance,
]


export function ImportsStatusWizard() {
  return (
    <MastersProvider>
      <ImportsStatusWizardInner />
    </MastersProvider>
  )
}

function ImportsStatusWizardInner() {
  const { user } = useAuth()
  const { id, step } = useParams()
  const navigate = useNavigate()
  const isNew = !id
  const masters = useMasters()

  const currentStep = isNew ? 1 : Number(step) || 1
  const stepIndex = Math.min(Math.max(currentStep, 1), WIZARD_STEPS.length) - 1
  const stepDef = WIZARD_STEPS[stepIndex]
  const StepComponent = STEP_COMPONENTS[stepIndex]

  const methods = useForm<z.input<typeof consignmentDraftSchema>, unknown, ConsignmentDraft>({
    resolver: zodResolver(consignmentDraftSchema),
    defaultValues: DRAFT_DEFAULT_VALUES,
    mode: 'onBlur',
  })


  const [consignmentId, setConsignmentId] = useState<number | null>(id ? Number(id) : null)
  const [loadingRecord, setLoadingRecord] = useState(!!id)
  const [notFound, setNotFound] = useState(false)
  const [loadErrorMsg, setLoadErrorMsg] = useState<string | null>(null)
  const [isLocked, setIsLocked] = useState(false)
  const [originalStatus, setOriginalStatus] = useState('')
  const [record, setRecord] = useState<ApiConsignment | null>(null)
  const [batchReloadKey, setBatchReloadKey] = useState(0)

  const loadRecord = useCallback(() => {
    if (!id) return
    setLoadingRecord(true)
    setNotFound(false)
    setLoadErrorMsg(null)
    getConsignment(id)
      .then((c) => {
        setConsignmentId(c.id)
        setRecord(c)
        setIsLocked(c.is_locked)
        setOriginalStatus(c.current_status ?? '')
        methods.reset(apiToDraft(c))
      })
      .catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 404) setNotFound(true)
        else setLoadErrorMsg(err instanceof Error ? err.message : 'Could not load this consignment')
      })
      .finally(() => setLoadingRecord(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])

  useEffect(() => { loadRecord() }, [loadRecord])

  const [saving, setSaving] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [saveErrorMsg, setSaveErrorMsg] = useState<string | null>(null)
  const [justSaved, setJustSaved] = useState(false)

  const allowed = isNew
    ? can(user, 'enter', 'imports')
    : can(user, 'editAny', 'imports') || can(user, 'editOwnDraft', 'imports')
  if (!allowed) return <Navigate to="/imports-status" replace />

  function buildPayload(): ConsignmentPayload {
    const wizardMasters: WizardMasters = {
      branches: masters.branches, suppliers: masters.suppliers,
      agents: masters.agents,
    }
    return draftToPayload(methods.getValues() as ConsignmentDraft, wizardMasters)
  }

  const [pendingAction, setPendingAction] = useState<(() => void) | null>(null)

  const {
    goToStep, pendingStep, saveThenMove, moveWithoutSaving, cancelMove,
  } = useStepNavigation({
    currentStep: stepDef.step,
    totalSteps: WIZARD_STEPS.length,
    isDirty: methods.formState.isDirty,
    clearDirty: () => methods.reset(methods.getValues()),
    navigateToStep,
    saveAndNavigateToStep: saveAndNavigateToStepConfirmed,
  })


  function willClose(): boolean {
    const closing = methods.getValues('status') === CLOSED_STATUS
    return closing && originalStatus !== CLOSED_STATUS
  }


  function runWithCloseConfirm(action: () => void) {
    if (willClose()) setPendingAction(() => action)
    else action()
  }

  const pendingCancelRef = useRef<(() => void) | null>(null)

  function confirmClose() {
    const action = pendingAction
    setPendingAction(null)
    pendingCancelRef.current = null
    action?.()
  }

  function cancelClose() {
    setPendingAction(null)
    pendingCancelRef.current?.()
    pendingCancelRef.current = null
  }


  async function saveDraft(): Promise<{ id: number; isLocked: boolean } | null> {
    setSaving(true)
    setSaveErrorMsg(null)
    try {
      const payload = buildPayload()
      const response = consignmentId
        ? await updateConsignmentApi(consignmentId, payload)
        : await createConsignment(payload)

      if (!consignmentId) setConsignmentId(response.id)
      setOriginalStatus(response.current_status ?? '')
      setIsLocked(response.is_locked)

      const currentItems = (methods.getValues('items') ?? []) as ConsignmentItem[]
      const currentPayments = (methods.getValues('payments') ?? []) as Payment[]
      const currentAddenda = (methods.getValues('addenda') ?? []) as Addendum[]
      methods.setValue('items', syncItemBackendIds(currentItems, response.items), { shouldDirty: false })
      methods.setValue('payments', syncPaymentBackendIds(currentPayments, response.payments), { shouldDirty: false })
      methods.setValue('addenda', syncAddendumBackendIds(currentAddenda, response.addenda ?? []), { shouldDirty: false })

      setBatchReloadKey((k) => k + 1)
      return { id: response.id, isLocked: response.is_locked }
    } catch (err) {
      setSaveErrorMsg(err instanceof Error ? err.message : 'Could not save')
      return null
    } finally {
      setSaving(false)
    }
  }


  function requestSaveForBatch(): Promise<boolean> {
    if (!methods.formState.isDirty) return Promise.resolve(true)

    return new Promise<boolean>((resolve) => {
      runWithCloseConfirm(() => {
        pendingCancelRef.current = () => resolve(false)
        void (async () => {
          const saved = await saveDraft()
          resolve(saved !== null)
        })()
      })
    })
  }


  function navigateToStep(clamped: number) {
    if (isNew) {
      runWithCloseConfirm(() => void doGoToStep(clamped, true))
      return
    }
    navigate(`/imports-status/${consignmentId}/edit/${clamped}`)
  }

  async function doGoToStep(clamped: number, keepDirtyReset = false) {
    const saved = await saveDraft()
    if (saved === null) return // error is already shown; stay put
    if (keepDirtyReset) methods.reset(methods.getValues())
    navigate(saved.isLocked ? `/imports-status/${saved.id}` : `/imports-status/${saved.id}/edit/${clamped}`)
  }


  async function saveAndNavigateToStepConfirmed(clamped: number) {
    runWithCloseConfirm(() => void doGoToStep(clamped))
  }


  function handleSaveOnly() {
    runWithCloseConfirm(() => void doHandleSaveOnly())
  }

  async function doHandleSaveOnly() {
    const saved = await saveDraft()
    if (saved === null) return
    setJustSaved(true)
    setTimeout(() => setJustSaved(false), 2000)
    if (isNew) navigate(`/imports-status/${saved.id}/edit/${stepDef.step}`, { replace: true })
  }


  function handleSubmit() {
    runWithCloseConfirm(() => void doHandleSubmit())
  }

  async function doHandleSubmit() {
    const saved = await saveDraft()
    if (saved === null) return

    setSubmitting(true)
    try {
      await submitConsignmentApi(saved.id)
      navigate(`/imports-status/${saved.id}`)
    } catch (err) {
      setSaveErrorMsg(err instanceof Error ? err.message : 'Could not submit')
    } finally {
      setSubmitting(false)
    }
  }

  if (loadingRecord) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="Loading consignment…" module="importsStatus" />
      </div>
    )
  }

  if (notFound) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="Consignment not found" module="importsStatus" />
        <button onClick={() => navigate('/imports-status')} className="text-sm text-accent hover:underline">
          ← Back to consignments
        </button>
      </div>
    )
  }

  if (loadErrorMsg) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="Consignment" module="importsStatus" />
        <div className="flex items-center gap-3 rounded-lg bg-risk-bg px-3 py-2 text-sm text-risk">
          <span>{loadErrorMsg}</span>
          <button type="button" onClick={loadRecord} className="underline">Retry</button>
        </div>
      </div>
    )
  }

  const recordName = methods.getValues('consignmentNumber') || consignmentId || id

  if (isLocked) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title={`Consignment ${recordName}`} subtitle="Closed" module="importsStatus" />
        <div className="rounded-lg border border-line bg-canvas-alt px-3.5 py-2.5 text-sm text-muted">
          This consignment is closed. An admin must reopen it before it can be edited.
        </div>
        <button onClick={() => navigate(`/imports-status/${id}`)} className="text-sm text-accent hover:underline">
          ← View consignment
        </button>
      </div>
    )
  }

  const busy = saving || submitting
  const isLastStep = stepDef.step === WIZARD_STEPS.length


  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={isNew ? 'New Consignment' : `Edit Consignment ${recordName}`}
        subtitle={`Step ${stepDef.step} of ${WIZARD_STEPS.length} — ${stepDef.label}`}
        module="importsStatus"
      />

      <WizardStepper
        steps={WIZARD_STEPS}
        current={stepDef.step}
        onStepClick={busy ? undefined : goToStep}
      />

      <Card>
        <CardContent className="p-6">
          <BatchProvider record={record} reloadKey={batchReloadKey} onRequestSave={requestSaveForBatch}>
      <FormProvider {...methods}>
            <form onSubmit={(e) => e.preventDefault()}>
              <StepComponent />

              {saveErrorMsg && (
                <p className="mt-4 rounded-lg bg-risk-bg px-3 py-2 text-sm text-risk">{saveErrorMsg}</p>
              )}
              <div className="mt-6 flex items-center justify-between">
                <Button
                  type="button"
                  variant="outline"
                  disabled={stepDef.step === 1 || busy}
                  onClick={() => goToStep(stepDef.step - 1)}
                >
                  Back
                </Button>

                <div className="flex items-center gap-3">
                  {justSaved && <span className="text-xs text-[var(--color-healthy)]">Saved</span>}
                  {isLastStep ? (
                    <Button type="button" variant="outline" disabled={busy} onClick={handleSaveOnly}>
                      {saving ? 'Saving…' : 'Save'}
                    </Button>
                  ) : (
                    <Button type="button" variant="outline" disabled={busy} onClick={() => goToStep(stepDef.step + 1)}>
                      {saving ? 'Saving…' : 'Save and Next'}
                    </Button>
                  )}
                  {/* Never blocked. Submit means "I am finished editing this"
                      and nothing verifies the claim, so there is no state in
                      which it should refuse. */}
                  <Button
                    type="button"
                    disabled={busy}
                    onClick={handleSubmit}
                  >
                    {submitting ? 'Submitting…' : 'Submit'}
                  </Button>
                </div>
              </div>
            </form>
          </FormProvider>
      </BatchProvider>
        </CardContent>
      </Card>

      <ConfirmDialog
        open={pendingStep != null}
        title="Unsaved changes"
        description={
          <>
            You have unsaved changes on this step. Save them before moving, or move
            without saving and lose them?
          </>
        }
        confirmLabel="Save and move"
        confirmingLabel="Saving…"
        confirming={busy}
        onConfirm={() => void saveThenMove()}
        onCancel={cancelMove}
        secondaryLabel="Move without saving"
        onSecondary={moveWithoutSaving}
      />

      <ConfirmDialog
        open={!!pendingAction}
        title="Close this consignment?"
        description={
          <>
            Setting status to <span className="font-medium text-ink">"Arrived at Works"</span> closes this
            consignment. Once closed, no one but an admin can edit it (an admin can reopen it later).
          </>
        }
        confirmLabel="Yes, save and close it"
        confirmingLabel="Saving…"
        confirming={busy}
        onConfirm={confirmClose}
        onCancel={cancelClose}
      />
    </div>
  )
}
