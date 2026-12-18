import { useEffect, useMemo, useState } from 'react'
import { useFormContext, useWatch } from 'react-hook-form'
import { Label } from '@/components/ui/label'
import { getOpenRequests, type ApiOpenRequest } from '@/lib/api/trucking'
import { composeReference, type TruckingDraft } from '../../schema'

function Allocation({ request }: { request: ApiOpenRequest }) {
  const a = request.allocation
  if (!a || a.packages === 0) return null

  if (a.blocked > 0) {
    return (
      <span className="text-[10.5px] text-[var(--color-watch)]">
        {a.blocked} of {a.packages} cannot be loaded — no gross weight recorded in logistics
      </span>
    )
  }

  if (a.loaded > 0) {
    return (
      <span className="text-[10.5px] text-muted">
        {a.loaded} of {a.packages} already on {a.taken_by.join(', ') || 'another trip'}
        {' · '}{a.outstanding} still to load
      </span>
    )
  }

  return <span className="text-[10.5px] text-muted">{a.packages} packages</span>
}

const GROUPS = [
  {
    source: 'from-logistics',
    heading: 'Logistics orders',
    blurb: 'Export orders handed over for trucking — these carry packages off a packing list.',
  },
  {
    source: 'from-import-fob',
    heading: 'Import FOB consignments',
    blurb: 'Consignments imports sent over — these carry items with their own quantities and weights.',
  },
] as const

export function Step0Orders() {
  const { control, setValue, getValues } = useFormContext<TruckingDraft>()
  const sources = useWatch({ control, name: 'sources' }) ?? []
  const movementType = useWatch({ control, name: 'movementType' })

  const [requests, setRequests] = useState<ApiOpenRequest[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    getOpenRequests()
      .then((r) => { if (!cancelled) setRequests(r) })
      .catch(() => { if (!cancelled) setRequests([]) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [])

  const picked = useMemo(
    () => new Set(sources.map((s) => `${s.source}|${s.sourceRef}`)),
    [sources],
  )

  const rows = useMemo(() => {
    const seen = new Set(requests.map((r) => `${r.source}|${r.source_ref}`))
    const mine = sources
      .filter((s) => !seen.has(`${s.source}|${s.sourceRef}`))
      .map((s) => ({
        source: s.source,
        source_ref: s.sourceRef,
        label: `${s.sourceRef}`,
        movement_type: null,
        snapshot: [],
      } as unknown as ApiOpenRequest))
    return [...requests, ...mine]
  }, [requests, sources])

  function toggle(request: ApiOpenRequest, on: boolean) {
    const key = `${request.source}|${request.source_ref}`
    const next = on
      ? [...sources, {
          source: request.source,
          sourceRef: request.source_ref,
          sourceLabel: request.source_label ?? undefined,
        }]
      : sources.filter((s) => `${s.source}|${s.sourceRef}` !== key)
    setValue('sources', next, { shouldDirty: true })

    const current = (getValues('referenceNo') ?? '').trim()
    if (!current || current === composeReference(sources)) {
      setValue('referenceNo', composeReference(next), { shouldDirty: true })
    }

    if (on && !movementType) {
      setValue('movementType', request.source === 'from-import-fob' ? 'Inbound' : 'Outbound',
        { shouldDirty: true })
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <div>
        <Label>Orders on this trip</Label>
        <p className="mt-1 text-xs text-muted">
          One run can carry several orders — the transporter is paid once for it. Pick
          none for a plain trucking trip and enter what it carries in the next step.
        </p>
      </div>

      {loading && <p className="text-xs text-muted">Loading open requests…</p>}

      {!loading && rows.length === 0 && (
        <p className="rounded-lg border border-dashed border-line bg-canvas-alt/40 px-3 py-2 text-xs text-muted">
          Nothing is waiting for trucking. This trip can still be created — enter what it
          carries in the next step.
        </p>
      )}

      {/* TWO KINDS OF REQUEST, LABELLED. They arrive in one queue and are
          picked the same way, but they are not the same thing: a logistics
          order hands over PACKAGES off a packing list, an import FOB
          consignment hands over ITEMS with their own quantities and
          weights. Which one a row is decides what the vehicle step will
          offer for it, so an unlabelled mixed list made the next step look
          arbitrary. A heading is omitted when that side is empty rather
          than printing an empty section. */}
      {GROUPS.map(({ source, heading, blurb }) => {
        const group = rows.filter((r) => r.source === source)
        if (group.length === 0) return null
        return (
          <div key={source} className="flex flex-col gap-1.5">
            <div>
              <h4 className="text-[11px] font-semibold uppercase tracking-wide text-muted">
                {heading} <span className="font-normal normal-case">({group.length})</span>
              </h4>
              <p className="text-[10.5px] text-muted">{blurb}</p>
            </div>
            {group.map((r) => {
              const key = `${r.source}|${r.source_ref}`
              const on = picked.has(key)
              return (
                <label
                  key={key}
                  className={`flex flex-wrap items-center gap-2 rounded-lg border px-3 py-2 text-sm ${
                    on ? 'border-brand/40 bg-brand-soft' : 'border-line bg-surface'}`}
                >
                  <input type="checkbox" checked={on} onChange={(e) => toggle(r, e.target.checked)} />
                  <span className="font-medium text-ink">{r.source_label || r.source_ref}</span>
                  <span className="text-xs text-muted">{r.label}</span>
                  {r.customer && <span className="text-xs text-muted">· {r.customer}</span>}
                  <span className="ml-auto"><Allocation request={r} /></span>
                </label>
              )
            })}
          </div>
        )
      })}

      {/* A source the groups above do not name still has to be reachable,
          or adding one server-side would silently hide its requests. */}
      {rows.some((r) => !GROUPS.some((g) => g.source === r.source)) && (
        <p className="text-[10.5px] text-[var(--color-watch)]">
          Some requests have an unrecognised source and are not shown. Tell the developer.
        </p>
      )}

      {sources.length > 1 && (
        <p className="text-[10.5px] text-muted">
          {sources.length} orders on one hire. Each keeps its own packages in the vehicles
          step, and its own share of the freight.
        </p>
      )}
    </div>
  )
}
