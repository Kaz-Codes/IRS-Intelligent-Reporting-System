import { useCallback, useEffect, useState } from 'react'
import { Navigate, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { FormProvider, useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import type { z } from 'zod'
import { PageHeader } from '@/components/PageHeader'
import { Card, CardContent } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { useAuth } from '@/features/auth/AuthContext'
import { can } from '@/lib/roleAccess'
import {
  DRAFT_DEFAULT_VALUES,
  WIZARD_STEPS,
  truckingDraftSchema,
  submitRequirements,
  type TruckingDraft,
  jobDisplayName,
} from '../schema'
import { SubmitRequirements } from '@/components/SubmitRequirements'
import { requirementsTooltip } from '@/lib/submitRequirements'
import { ApiError } from '@/lib/api/client'
import {
  getTruckingJob, createTruckingJob, updateTruckingJob, submitTruckingJob,
  getOpenRequests, parseSubmitErrors, type TruckingPayload,
} from '@/lib/api/trucking'
import {
  apiToDraft, draftToPayload, remapNewVehicleIds, snapshotToDraft,
} from '@/lib/api/truckingMap'
import { WizardStepper } from '@/components/ui/WizardStepper'
import { useStepNavigation } from '@/lib/useStepNavigation'
import { Step0Orders } from './steps/Step0Orders'
import { Step1Movement } from './steps/Step1Movement'
import { Step2Vehicles } from './steps/Step2Vehicles'
import { Step3Freight } from './steps/Step3Freight'
import { Step4Tracking } from './steps/Step4Tracking'

const STEP_COMPONENTS = [Step0Orders, Step1Movement, Step2Vehicles, Step3Freight, Step4Tracking]


export function TruckingStatusWizard() {
  const { user } = useAuth()
  const { id, step } = useParams()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()

  const currentStep = id ? Number(step) || 1 : 1
  const stepIndex = Math.min(Math.max(currentStep, 1), WIZARD_STEPS.length) - 1
  const stepDef = WIZARD_STEPS[stepIndex]
  const StepComponent = STEP_COMPONENTS[stepIndex]

  const [initialValues] = useState<TruckingDraft>(() => {
    const source = searchParams.get('source')
    const sourceRef = searchParams.get('source_ref')
    if (!source || !sourceRef) return DRAFT_DEFAULT_VALUES
    return {
      ...DRAFT_DEFAULT_VALUES,
      source: source as TruckingDraft['source'],
      sourceRef,
      sources: [{ source, sourceRef }],   // sourceLabel filled by the seed below
      movementType: source === 'from-import-fob' ? 'Inbound' : 'Outbound',
    }
  })

  const methods = useForm<z.input<typeof truckingDraftSchema>, unknown, TruckingDraft>({
    resolver: zodResolver(truckingDraftSchema),
    defaultValues: initialValues,
    mode: 'onBlur',
  })

  const [jobId, setJobId] = useState<number | null>(id ? Number(id) : null)
  const [loadingRecord, setLoadingRecord] = useState(!!id)
  const [notFound, setNotFound] = useState(false)
  const [loadErrorMsg, setLoadErrorMsg] = useState<string | null>(null)
  const [isLocked, setIsLocked] = useState(false)
  const [recordState, setRecordState] = useState('draft')

  useEffect(() => {
    if (id) return
    const source = initialValues.source
    const sourceRef = initialValues.sourceRef
    if (!source || !sourceRef) return

    let cancelled = false
    getOpenRequests()
      .then((rows) => {
        if (cancelled) return
        const match = rows.find((r) => r.source === source && r.source_ref === sourceRef)
        if (!match) return

        if (match.snapshot?.length) {
          methods.setValue('takenSnapshot', snapshotToDraft(match.snapshot), { shouldDirty: false })
        }

        if (match.source_label) {
          methods.setValue('referenceNo', match.source_label, { shouldDirty: false })
          methods.setValue(
            'sources', [{ source, sourceRef, sourceLabel: match.source_label }],
            { shouldDirty: false })
        }
      })
      .catch(() => { /* the checklist stays empty; the save still derives it */ })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])

  const loadRecord = useCallback(() => {
    if (!id) return
    setLoadingRecord(true)
    setNotFound(false)
    setLoadErrorMsg(null)
    getTruckingJob(id)
      .then((j) => {
        setJobId(j.id)
        setIsLocked(j.is_locked)
        setRecordState(j.record_state ?? 'draft')
        methods.reset(apiToDraft(j))
      })
      .catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 404) setNotFound(true)
        else setLoadErrorMsg(err instanceof Error ? err.message : 'Could not load this trip')
      })
      .finally(() => setLoadingRecord(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])

  useEffect(() => { loadRecord() }, [loadRecord])

  const [saving, setSaving] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [saveErrorMsg, setSaveErrorMsg] = useState<string | null>(null)
  const [submitErrors, setSubmitErrors] = useState<string[] | null>(null)
  const [justSaved, setJustSaved] = useState(false)
  const [pendingAction, setPendingAction] = useState<(() => void) | null>(null)

  const {
    goToStep, pendingStep, saveThenMove, moveWithoutSaving, cancelMove,
  } = useStepNavigation({
    currentStep: stepDef.step,
    totalSteps: WIZARD_STEPS.length,
    isDirty: methods.formState.isDirty,
    clearDirty: () => methods.reset(methods.getValues()),
    navigateToStep,
    saveAndNavigateToStep: (step) => doGoToStep(step),
  })

  const isNew = !jobId
  const allowed = isNew ? can(user, 'enter') : can(user, 'editAny') || can(user, 'editOwnDraft')
  if (!allowed) return <Navigate to="/trucking-status" replace />

  function buildPayload(): TruckingPayload {
    return draftToPayload(methods.getValues() as TruckingDraft)
  }

  async function saveDraft(): Promise<{ id: number; isLocked: boolean } | null> {
    setSaving(true)
    setSaveErrorMsg(null)
    setSubmitErrors(null)
    try {
      const payload = buildPayload()
      const response = jobId
        ? await updateTruckingJob(jobId, payload)
        : await createTruckingJob(payload)

      if (!jobId) setJobId(response.id)
      setRecordState(response.record_state ?? 'draft')
      setIsLocked(response.is_locked)

      const current = methods.getValues() as TruckingDraft
      const remapped = remapNewVehicleIds(current, response)
      if (remapped !== current) {
        methods.setValue('vehicles', remapped.vehicles, { shouldDirty: false })
      }

      const serverSnapshot = snapshotToDraft(response.taken_snapshot)
      if (serverSnapshot.length && !current.takenSnapshot?.length) {
        methods.setValue('takenSnapshot', serverSnapshot, { shouldDirty: false })
      }

      return { id: response.id, isLocked: response.is_locked }
    } catch (err) {
      setSaveErrorMsg(err instanceof Error ? err.message : 'Could not save')
      return null
    } finally {
      setSaving(false)
    }
  }


  function willClose(isSubmitAction: boolean): boolean {
    if (!isSubmitAction) return false
    const vehicles = (methods.getValues('vehicles') ?? []) as TruckingDraft['vehicles']
    const allDelivered = vehicles.length > 0
      && vehicles.every((v) => v.trackingStatus === 'Delivered')
    const alreadyClosed = recordState === 'submitted' && isLocked
    return allDelivered && !alreadyClosed
  }

  function runWithCloseConfirm(action: () => void, opts: { isSubmit?: boolean } = {}) {
    if (willClose(!!opts.isSubmit)) setPendingAction(() => action)
    else action()
  }

  function confirmClose() {
    const action = pendingAction
    setPendingAction(null)
    action?.()
  }


  function navigateToStep(clamped: number) {
    if (isNew || id == null) {
      void doGoToStep(clamped, true)
      return
    }
    navigate(`/trucking-status/${id}/edit/${clamped}`)
  }

  async function doGoToStep(clamped: number, keepDirtyReset = false) {
    const saved = await saveDraft()
    if (saved === null) return // error is already shown; stay put
    if (keepDirtyReset) methods.reset(methods.getValues())
    navigate(saved.isLocked
      ? `/trucking-status/${saved.id}`
      : `/trucking-status/${saved.id}/edit/${clamped}`)
  }

  async function handleSaveOnly() {
    const saved = await saveDraft()
    if (saved === null) return
    setJustSaved(true)
    setTimeout(() => setJustSaved(false), 2000)
    if (isNew) navigate(`/trucking-status/${saved.id}/edit/${stepDef.step}`, { replace: true })
  }

  function handleSubmit() {
    runWithCloseConfirm(() => void doHandleSubmit(), { isSubmit: true })
  }

  async function doHandleSubmit() {
    const saved = await saveDraft()
    if (saved === null) return

    setSubmitting(true)
    setSubmitErrors(null)
    try {
      await submitTruckingJob(saved.id)
      navigate(`/trucking-status/${saved.id}`)
    } catch (err) {
      if (err instanceof ApiError) {
        const parsed = parseSubmitErrors(err.detail)
        if (parsed) { setSubmitErrors(parsed.errors); return }
      }
      setSaveErrorMsg(err instanceof Error ? err.message : 'Could not submit')
    } finally {
      setSubmitting(false)
    }
  }

  /* ---- render ---- */

  if (loadingRecord) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="Loading trip…" module="truckingStatus" />
      </div>
    )
  }

  if (notFound) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="Trucking trip not found" module="truckingStatus" />
        <button onClick={() => navigate('/trucking-status')} className="text-sm text-accent hover:underline">
          ← Back to trucking
        </button>
      </div>
    )
  }

  if (loadErrorMsg) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title="Trucking trip" module="truckingStatus" />
        <div className="flex items-center gap-3 rounded-lg bg-risk-bg px-3 py-2 text-sm text-risk">
          <span>{loadErrorMsg}</span>
          <button type="button" onClick={loadRecord} className="underline">Retry</button>
        </div>
      </div>
    )
  }

  if (isLocked) {
    return (
      <div className="flex flex-col gap-6">
        <PageHeader
          title={`Trucking trip ${jobDisplayName(methods.getValues(), id).name}`}
          subtitle="Closed" module="truckingStatus" />
        <div className="rounded-lg border border-line bg-canvas-alt px-3.5 py-2.5 text-sm text-muted">
          This trip is closed. An admin must reopen it before it can be edited.
        </div>
        <button onClick={() => navigate(`/trucking-status/${id}`)} className="text-sm text-accent hover:underline">
          ← View job
        </button>
      </div>
    )
  }

  const busy = saving || submitting
  const isLastStep = stepDef.step === WIZARD_STEPS.length

  const draft = methods.watch()
  const outstanding = submitRequirements(draft)
  const blocked = outstanding.length > 0

  const naming = jobDisplayName(draft, jobId ?? id)

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={isNew && naming.isFallback ? 'New Trucking Trip' : `Edit ${naming.name}`}
        subtitle={`Step ${stepDef.step} of ${WIZARD_STEPS.length} — ${stepDef.label}`}
        module="truckingStatus"
      />

      {/* A fallback name needs its reason beside it, or the id reads as the
          reference rather than as the absence of one. Not shown on a new
          job, where there is nothing to have forgotten yet. */}
      {!isNew && naming.isFallback && (
        <p className="-mt-3 text-xs text-muted">{naming.note}</p>
      )}

      <WizardStepper steps={WIZARD_STEPS} current={stepDef.step} onStepClick={busy ? undefined : goToStep} />

      <Card>
        <CardContent className="p-6">
          <FormProvider {...methods}>
            <form onSubmit={(e) => e.preventDefault()}>
              <StepComponent />

              {saveErrorMsg && (
                <p className="mt-4 rounded-lg bg-risk-bg px-3 py-2 text-sm text-risk">{saveErrorMsg}</p>
              )}
              {submitErrors && submitErrors.length > 0 && (
                <div className="mt-4 rounded-lg bg-risk-bg px-3 py-2.5 text-sm text-risk">
                  <p className="font-medium">This trip can’t be submitted yet:</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-5">
                    {submitErrors.map((e, i) => <li key={i}>{e}</li>)}
                  </ul>
                </div>
              )}

              {/* Shown on EVERY step, so a step 1 gap is visible while the
                  user is on step 5 rather than only after they hit Submit. */}
              <SubmitRequirements
                requirements={outstanding}
                currentStep={stepDef.step}
                onGoToStep={goToStep}
              />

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
                  {/* DISABLED WITH A REASON, never hidden — the same
                      principle as the FOB send buttons. The tooltip names
                      exactly what is outstanding, so the button explains
                      itself without the banner having to be open. */}
                  <Button
                    type="button"
                    disabled={busy || blocked}
                    title={requirementsTooltip(outstanding)}
                    onClick={handleSubmit}
                  >
                    {submitting ? 'Submitting…' : 'Submit'}
                  </Button>
                </div>
              </div>
            </form>
          </FormProvider>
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
        title="Close this trip?"
        description={
          <>
            Every vehicle on this trip is marked <span className="font-medium text-ink">Delivered</span>, so
            submitting closes it. Once closed, no one but an admin can edit it (an admin can reopen it later).
          </>
        }
        confirmLabel="Yes, submit and close it"
        confirmingLabel="Submitting…"
        confirming={busy}
        onConfirm={confirmClose}
        onCancel={() => setPendingAction(null)}
      />
    </div>
  )
}
