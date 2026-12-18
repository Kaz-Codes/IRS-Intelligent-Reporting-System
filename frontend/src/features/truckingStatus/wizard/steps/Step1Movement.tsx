import { useFormContext, useFieldArray, useWatch, Controller } from 'react-hook-form'
import { Label } from '@/components/ui/label'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { fetchTransporters } from '@/lib/api/masters'
import { useMasterOptions, toOptions, isKnownMasterValue } from '@/lib/api/useMasterOptions'
import { SearchableSelect, NotInMasterNote } from '@/components/ui/SearchableSelect'
import { RouteStops } from '../RouteStops'
import {
  MOVEMENT_TYPES,
  SHIFTING_TYPES,
  usesFactoryDropdowns,
  referenceLabel,
  emptyTruckItem,
  TRUCK_UNITS,
  type TruckingDraft,
} from '../../schema'

const selectClass =
  'flex h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink ' +
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50'

export function Step1Movement() {
  const { register, control, formState: { errors } } = useFormContext<TruckingDraft>()
  const movementType = useWatch({ control, name: 'movementType' })
  const factoryMode = usesFactoryDropdowns(movementType)
  const { rows: transporters, loading: transportersLoading } = useMasterOptions(fetchTransporters)
  const transporterName = useWatch({ control, name: 'transporterName' })
  const sourceRef = useWatch({ control, name: 'sourceRef' })

  const hasOrders = (useWatch({ control, name: 'sources' }) ?? []).length > 0
  const takenAt = useWatch({ control, name: 'takenAt' })
  const { fields: itemFields, append: appendItem, remove: removeItem } = useFieldArray({
    control, name: 'items',
  })

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {sourceRef && (
        <div className="rounded-lg border border-line bg-canvas-alt px-4 py-3 text-sm text-muted sm:col-span-2">
          Taken from {sourceRef}{takenAt ? ` on ${new Date(takenAt).toLocaleString()}` : ''} — fields below are
          pre-filled from that record; this trip is now independent of it.
        </div>
      )}

      <div className="flex flex-col gap-1.5">
        <Label htmlFor="movementType">Movement Type</Label>
        <select id="movementType" className={selectClass} {...register('movementType')}>
          {MOVEMENT_TYPES.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
        <p className="text-xs text-muted">
          {movementType === 'Intrafactory'
            ? 'Movement between IRS factories.'
            : movementType === 'Outbound'
              ? 'Export & local deliveries to customers.'
              : 'Import FOB — clearance managed in-house from supplier origin.'}
        </p>
        {errors.movementType && <p className="text-xs text-risk">{errors.movementType.message}</p>}
      </div>

      <div className="flex flex-col gap-1.5">
        <Label htmlFor="executionDate">Execution Date</Label>
        <Input id="executionDate" type="date" {...register('executionDate')} />
        {errors.executionDate && <p className="text-xs text-risk">{errors.executionDate.message}</p>}
      </div>

      {/* Transporter master, but FREE TEXT IS STILL ALLOWED ON PURPOSE. The
          job stores transporter_name alongside transporter_id, so a name with
          no master row behind it is kept exactly as typed and simply left
          unlinked (helpers.resolve_transporter_id sets the id to NULL rather
          than inventing a master row from a typo). Legacy jobs predate the
          Transporter master entirely, and must keep opening and saving. */}
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="transporterName">Transporter Name</Label>
        <Controller
          control={control}
          name="transporterName"
          render={({ field }) => (
            <SearchableSelect
              id="transporterName"
              value={field.value ?? ''}
              onChange={field.onChange}
              options={toOptions(transporters)}
              allowFreeText
              disabled={transportersLoading}
              placeholder={transportersLoading ? 'Loading transporters…' : 'Search or type a transporter…'}
              emptyMessage="No matching transporter — it will be kept as typed"
            />
          )}
        />
        {!transportersLoading && !isKnownMasterValue(transporters, transporterName) && (
          <NotInMasterNote master="transporter master" stored="text" />
        )}
        {errors.transporterName && <p className="text-xs text-risk">{errors.transporterName.message}</p>}
      </div>

      {/* THE ROUTE, in the header. Several pickups and several destinations:
          one run can collect at two factories and drop at two sites. A
          vehicle shows the union across the jobs riding it. */}
      <RouteStops name="pickups" label="Pickup points" factoryMode={factoryMode} />
      <RouteStops name="destinations" label="Destinations" factoryMode={factoryMode} />

      {/* ONE REFERENCE PER JOB, in the header. It used to sit on each item
          line, where every row of a job repeated the same value. Called a
          BILTY on an intrafactory move — same column, different word, because
          "shipment reference / IDM" is an imports-and-exports term and a move
          between Northstar factories is neither. */}
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="referenceNo">{referenceLabel(movementType)}</Label>
        <Input id="referenceNo" {...register('referenceNo')} />
        {errors.referenceNo && <p className="text-xs text-risk">{errors.referenceNo.message}</p>}
      </div>

      <div className="flex flex-col gap-1.5">
        <Label htmlFor="shiftingType">Shifting Type</Label>
        <select id="shiftingType" className={selectClass} {...register('shiftingType')}>
          {SHIFTING_TYPES.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
        {errors.shiftingType && <p className="text-xs text-risk">{errors.shiftingType.message}</p>}
      </div>

      {/* A JOB FROM LOGISTICS ENTERS NO ITEMS. What it carries follows from
          which packages are loaded onto which truck in Step 2, and each
          package already records its own contents and quantities — a second
          list here would be the same fact, free to disagree. */}
      {/* Repeatable item lines — one job can carry several items, each with
          its own details/quantity/UoM (weight is captured per vehicle in
          Step 2, since one item can split across trucks). Item[0] mirrors
          onto the legacy singular fields at the map layer. */}
      <div className="flex flex-col gap-2 sm:col-span-2">
        <div className="flex items-center justify-between">
          <Label>{hasOrders ? 'Other items on this run' : 'Items'}</Label>
          <Button
            type="button"
            variant="outline"
            onClick={() => appendItem(emptyTruckItem())}
          >
            + Add item
          </Button>
        </div>
        {itemFields.map((field, i) => (
          <div key={field.id} className="grid gap-3 rounded-lg border border-line p-3 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5 sm:col-span-2">
              <Label htmlFor={`items.${i}.itemDetails`}>Item Details</Label>
              <Input id={`items.${i}.itemDetails`} {...register(`items.${i}.itemDetails`)} />
              {errors.items?.[i]?.itemDetails && (
                <p className="text-xs text-risk">{errors.items[i]?.itemDetails?.message}</p>
              )}
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`items.${i}.quantity`}>Quantity</Label>
              <Input
                id={`items.${i}.quantity`}
                type="number"
                min="0"
                step="any"
                {...register(`items.${i}.quantity`, { valueAsNumber: true })}
              />
              {errors.items?.[i]?.quantity && (
                <p className="text-xs text-risk">{errors.items[i]?.quantity?.message}</p>
              )}
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor={`items.${i}.uom`}>Unit</Label>
              <select id={`items.${i}.uom`} className={selectClass} {...register(`items.${i}.uom`)}>
                <option value="">Select…</option>
                {TRUCK_UNITS.map((u) => <option key={u} value={u}>{u}</option>)}
              </select>
            </div>

            {/* Pickup and destination moved to the HEADER: they describe
                the trip's route, and every line of a job repeated the same
                pair. items[].pickup/destination stay in the stored JSON so
                older jobs round-trip, but are no longer edited. */}

            {/* The reference moved to the HEADER above — it identifies the
                JOB, not a line of it, and every item on a job shares it.
                items[].referenceNo still exists in the stored JSON so older
                jobs round-trip without losing what they recorded; it is
                simply no longer edited here. */}

            {itemFields.length > 1 && (
              <div className="sm:col-span-2">
                <Button type="button" variant="outline" onClick={() => removeItem(i)}>
                  Remove
                </Button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
