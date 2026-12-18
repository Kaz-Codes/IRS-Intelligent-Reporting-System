import { useFieldArray, useFormContext } from 'react-hook-form'
import { Plus, Trash2 } from 'lucide-react'
import { Label } from '@/components/ui/label'
import { Input } from '@/components/ui/input'
import { Button } from '@/components/ui/button'
import { IRS_FACTORIES, type TruckingDraft } from '../schema'

const selectClass =
  'flex h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink ' +
  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand/50'


export function RouteStops({
  name, label, factoryMode,
}: {
  name: 'pickups' | 'destinations'
  label: string
  factoryMode: boolean
}) {
  const { control, register } = useFormContext<TruckingDraft>()
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const { fields, append, remove } = useFieldArray({ control, name: name as any })

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between">
        <Label>{label}</Label>
        <Button type="button" variant="outline" className="h-7 px-2 text-xs"
          onClick={() => append('' as never)}>
          <Plus size={13} /> Add
        </Button>
      </div>

      {fields.length === 0 && (
        <p className="text-xs text-muted">None yet — add the first stop.</p>
      )}

      <div className="flex flex-col gap-1.5">
        {fields.map((field, i) => (
          <div key={field.id} className="flex items-center gap-1.5">
            {factoryMode ? (
              <select className={selectClass} {...register(`${name}.${i}` as const)}>
                <option value="">Select…</option>
                {IRS_FACTORIES.map((f) => <option key={f} value={f}>{f}</option>)}
              </select>
            ) : (
              <Input {...register(`${name}.${i}` as const)} />
            )}
            <Button
              type="button"
              variant="ghost"
              className="h-9 px-2"
              onClick={() => remove(i)}
              aria-label={`Remove ${label} ${i + 1}`}
            >
              <Trash2 size={14} />
            </Button>
          </div>
        ))}
      </div>
    </div>
  )
}
