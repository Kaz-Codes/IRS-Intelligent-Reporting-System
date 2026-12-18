import { useEffect, useRef, useState } from 'react'

import { Button } from './ui/button'
import { Input } from './ui/input'
import { Label } from './ui/label'

export interface Period {
  from: string
  to: string

  all?: boolean
}

export const EMPTY_PERIOD: Period = { from: '', to: '' }


function iso(d: Date) {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

function monthsBack(months: number): Period {
  const to = new Date()
  const from = new Date()
  from.setMonth(from.getMonth() - months)
  return { from: iso(from), to: iso(to) }
}

function thisYear(): Period {
  const now = new Date()
  return { from: `${now.getFullYear()}-01-01`, to: iso(now) }
}

function lastMonth(): Period {
  const now = new Date()
  const first = new Date(now.getFullYear(), now.getMonth() - 1, 1)
  const last = new Date(now.getFullYear(), now.getMonth(), 0)
  return { from: iso(first), to: iso(last) }
}


function presets(range?: { earliest: string | null; latest: string | null }, allData=false) {
  return [
    { label: 'This month', value: () => EMPTY_PERIOD },
    { label: 'Last month', value: () => lastMonth() },
    { label: 'Last 3 months', value: () => monthsBack(3) },
    { label: 'Last 12 months', value: () => monthsBack(12) },
    { label: 'This year', value: () => thisYear() },
    {
      label: 'All data',
      value: (): Period => allData
        ? { from: '', to: '', all: true }
        : {
            from: range?.earliest ?? '2000-01-01',
            to: range?.latest ?? iso(new Date()),
          },
    },
  ]
}


export function PeriodFilter({
  period, onChange, label = 'Period', range, allData = false,
}: {
  period: Period
  onChange: (p: Period) => void
  label?: string

  range?: { earliest: string | null; latest: string | null }

  allData?: boolean
}) {
  const isThisMonth = !period.from && !period.to && !period.all
  const PRESETS = presets(range, allData)

  const [selected, setSelected] = useState<string | null>(null)

  const matches = (p: { value: () => Period }) => {
    const v = p.value()
    return !v.from && !v.to ? isThisMonth
      : !isThisMonth && period.from === v.from && period.to === v.to
  }

  const remembered = PRESETS.find((p) => p.label === selected)
  const activeLabel = remembered && matches(remembered)
    ? selected
    : (PRESETS.find(matches)?.label ?? null)

  const sent = useRef<string>('')
  useEffect(() => {
    if (!selected) return
    const p = PRESETS.find((x) => x.label === selected)
    if (!p) return
    const next = p.value()
    const key = `${selected}|${next.from}|${next.to}`
    if (next.from === period.from && next.to === period.to) {
      sent.current = key
      return
    }
    if (sent.current === key) return
    sent.current = key
    onChange(next)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [range?.earliest, range?.latest, selected])

  return (
    <div className="flex flex-wrap items-end gap-3">
      <div className="flex flex-col gap-1.5">
        <Label>{label}</Label>
        <div className="flex flex-wrap gap-1.5">
          {PRESETS.map((p) => {
            const next = p.value()
            const active = activeLabel === p.label
            return (
              <Button
                key={p.label}
                type="button"
                variant={active ? 'default' : 'outline'}
                className="h-8 px-2.5 text-xs"
                onClick={() => {
                  setSelected(p.label)
                  sent.current = `${p.label}|${next.from}|${next.to}`
                  onChange(next)
                }}
              >
                {p.label}
              </Button>
            )
          })}
        </div>
      </div>

      <div className="flex items-end gap-2">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="period-from" className="text-xs">From</Label>
          <Input
            id="period-from"
            type="date"
            className="h-8 w-36"
            value={period.from}
            onChange={(e) => {
              setSelected(null)
              onChange({ ...period, from: e.target.value })
            }}
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor="period-to" className="text-xs">To</Label>
          <Input
            id="period-to"
            type="date"
            className="h-8 w-36"
            value={period.to}
            onChange={(e) => {
              setSelected(null)
              onChange({ ...period, to: e.target.value })
            }}
          />
        </div>
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------------- */

export interface Coverage {
  date_field: string
  earliest: string | null
  latest: string | null
  rows_in_period: number
  rows_total: number

  rows_dated?: number
  is_empty: boolean
  latest_month: string | null
}

export interface ResolvedPeriod {
  from: string | null
  to: string | null
  kind: string
  label: string
}


export function PeriodSummary({
  period, coverage, onJumpToLatest,
}: {
  period: ResolvedPeriod
  coverage: Coverage
  onJumpToLatest?: (p: Period) => void
}) {
  if (coverage.is_empty) {
    return (
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1 rounded-lg border border-[var(--color-watch)]/30 bg-[var(--color-watch-bg)] px-3 py-2 text-xs text-[var(--color-watch)]">
        <span className="font-semibold">No data in {period.label}.</span>
        <span>
          This source holds {coverage.rows_total.toLocaleString()} records by{' '}
          {coverage.date_field}
          {coverage.earliest && coverage.latest
            ? `, from ${coverage.earliest} to ${coverage.latest}`
            : ''}
          .
        </span>
        {coverage.latest_month && coverage.latest && onJumpToLatest && (
          <button
            className="underline underline-offset-2"
            onClick={() => onJumpToLatest({ from: coverage.latest_month!, to: coverage.latest! })}
          >
            Show the latest month with data
          </button>
        )}
      </div>
    )
  }

  if (period.kind === 'all_data') {
    const undated = coverage.rows_dated == null ? 0 : coverage.rows_total - coverage.rows_dated
    return (
      <p className="text-xs text-muted">
        Showing <span className="font-medium text-ink">All data</span> —{' '}
        {coverage.rows_total.toLocaleString()} records
        {undated > 0 && <>, including {undated.toLocaleString()} with no {coverage.date_field}</>}.
        {coverage.latest && <> Data available to {coverage.latest}.</>}
      </p>
    )
  }

  return (
    <p className="text-xs text-muted">
      Showing <span className="font-medium text-ink">{period.label}</span> —{' '}
      {coverage.rows_in_period.toLocaleString()} of{' '}
      {coverage.rows_total.toLocaleString()} records, by {coverage.date_field}.
      {coverage.latest && <> Data available to {coverage.latest}.</>}
    </p>
  )
}
