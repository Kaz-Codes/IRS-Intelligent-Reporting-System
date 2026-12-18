import { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react'
import { ChevronDown } from 'lucide-react'
import { Input } from './input'
import { cn } from '@/lib/utils'

export function NotInMasterNote({ master, stored }: { master: string; stored: 'text' | 'none' }) {
  return (
    <p className="text-xs text-[var(--color-watch)]">
      {stored === 'text'
        ? `Not in the ${master} — saved as typed, but not linked to a master record.`
        : `Not in the ${master} — this will NOT be saved. Pick an existing one, or add it under Masters first.`}
    </p>
  )
}

export interface SearchableOption<T = unknown> {

  value: string

  label: string

  hint?: string

  data?: T
}

const DEBOUNCE_MS = 250

export function SearchableSelect<T = unknown>({
  value,
  onChange,
  options,
  loadOptions,
  onSelectOption,
  allowFreeText = false,
  placeholder,
  disabled,
  id,
  className,
  emptyMessage = 'No matches',
}: {
  value: string
  onChange: (value: string) => void
  options?: SearchableOption<T>[]
  loadOptions?: (query: string) => Promise<SearchableOption<T>[]>
  onSelectOption?: (option: SearchableOption<T>) => void
  allowFreeText?: boolean
  placeholder?: string
  disabled?: boolean
  id?: string
  className?: string
  emptyMessage?: string
}) {
  const reactId = useId()
  const listId = `${id ?? reactId}-listbox`

  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState(value ?? '')
  const [highlight, setHighlight] = useState(0)
  const [loaded, setLoaded] = useState<SearchableOption<T>[]>([])
  const [loading, setLoading] = useState(false)

  const wrapRef = useRef<HTMLDivElement>(null)
  const focusedRef = useRef(false)

  useEffect(() => {
    if (!focusedRef.current) setQuery(value ?? '')
  }, [value])

  useEffect(() => {
    if (!loadOptions || !open) return

    let cancelled = false
    setLoading(true)

    const timer = setTimeout(() => {
      loadOptions(query)
        .then((res) => { if (!cancelled) setLoaded(res) })
        .catch(() => { if (!cancelled) setLoaded([]) })
        .finally(() => { if (!cancelled) setLoading(false) })
    }, DEBOUNCE_MS)

    return () => { cancelled = true; clearTimeout(timer) }
  }, [query, open, loadOptions])

  const visible = useMemo(() => {
    if (loadOptions) return loaded

    const needle = query.trim().toLowerCase()
    const all = options ?? []
    if (!needle) return all

    return all.filter((o) =>
      o.label.toLowerCase().includes(needle)
      || o.value.toLowerCase().includes(needle)
      || (o.hint ?? '').toLowerCase().includes(needle))
  }, [options, loadOptions, loaded, query])

  useEffect(() => { setHighlight(0) }, [query, open])

  const commit = useCallback((option: SearchableOption<T>) => {
    focusedRef.current = false
    setQuery(option.label)
    setOpen(false)
    onChange(option.value)
    onSelectOption?.(option)
  }, [onChange, onSelectOption])

  function handleKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      if (!open) { setOpen(true); return }
      if (visible.length === 0) return
      setHighlight((h) => {
        const next = e.key === 'ArrowDown' ? h + 1 : h - 1
        return (next + visible.length) % visible.length
      })
      return
    }

    if (e.key === 'Enter') {
      if (open && visible[highlight]) {
        e.preventDefault()
        commit(visible[highlight])
      }
      return
    }

    if (e.key === 'Escape') {
      if (!open) return
      e.preventDefault()
      setOpen(false)
      if (!allowFreeText) setQuery(value ?? '')
    }
  }

  function handleBlur() {
    focusedRef.current = false
    setOpen(false)
    if (!allowFreeText) setQuery(value ?? '')
  }

  return (
    <div ref={wrapRef} className={cn('relative', className)}>
      <div className="relative">
        <Input
          id={id}
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={open && visible[highlight] ? `${listId}-${highlight}` : undefined}
          autoComplete="off"
          disabled={disabled}
          placeholder={placeholder}
          value={query}
          className="pr-8"
          onFocus={() => { focusedRef.current = true; setOpen(true) }}
          onBlur={handleBlur}
          onKeyDown={handleKeyDown}
          onChange={(e) => {
            focusedRef.current = true
            setQuery(e.target.value)
            setOpen(true)
            if (allowFreeText) onChange(e.target.value)
          }}
        />
        <ChevronDown
          size={16}
          aria-hidden
          className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-muted"
        />
      </div>

      {open && !disabled && (
        <ul
          id={listId}
          role="listbox"
          onMouseDown={(e) => e.preventDefault()}
          className="absolute z-30 mt-1 max-h-56 w-full overflow-auto rounded-lg border border-line bg-surface py-1 shadow-lg"
        >
          {loading && visible.length === 0 && (
            <li className="px-3 py-2 text-sm text-muted">Searching…</li>
          )}

          {!loading && visible.length === 0 && (
            <li className="px-3 py-2 text-sm text-muted">{emptyMessage}</li>
          )}

          {visible.map((o, i) => (
            <li
              key={`${o.value}-${i}`}
              id={`${listId}-${i}`}
              role="option"
              aria-selected={i === highlight}
              onMouseEnter={() => setHighlight(i)}
              onClick={() => commit(o)}
              className={cn(
                'flex cursor-pointer items-center justify-between gap-3 px-3 py-1.5 text-sm',
                i === highlight ? 'bg-canvas-alt text-ink' : 'text-ink',
              )}
            >
              <span className="truncate">{o.label}</span>
              {o.hint && <span className="shrink-0 truncate text-xs text-muted">{o.hint}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
