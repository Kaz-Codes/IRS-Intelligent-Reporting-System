import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  AlertCircle, Ban, BellOff, CheckCheck, ChevronDown, ExternalLink, Layers,
  Loader2, X,
} from 'lucide-react'

import {
  type ApiNotification,
  type EntityAvailability,
  type NotificationSeverity,
  checkEntityAvailable,
  dayGroupLabel,
  entityPath,
  moduleLabel,
  relativeTime,
  toSeverity,
} from '@/lib/api/notifications'
import {
  useMarkAllRead,
  useMarkRead,
  useNotificationList,
} from '@/lib/api/useNotifications'
import { cn } from '@/lib/utils'


const SEVERITY: Record<
  NotificationSeverity,
  { label: string; bar: string; chip: string }
> = {
  critical: {
    label: 'Critical',
    bar: 'bg-risk',
    chip: 'bg-risk-bg text-risk',
  },
  important: {
    label: 'Important',
    bar: 'bg-watch',
    chip: 'bg-watch-bg text-watch',
  },
  info: {
    label: 'Info',
    bar: 'bg-info',
    chip: 'bg-info-bg text-info',
  },
}


interface OpenFailure {
  message: string
  retryable: boolean
}

const OPEN_FAILURE: Record<Exclude<EntityAvailability, 'ok'>, OpenFailure> = {
  missing: { message: 'This record no longer exists', retryable: false },
  forbidden: { message: 'You no longer have access to this record', retryable: false },
  error: { message: 'Could not open this record — try again', retryable: true },
}

type PanelEntry =
  | { kind: 'single'; key: string; row: ApiNotification }
  | { kind: 'group'; key: string; rows: ApiNotification[] }

function collapseGroups(rows: ApiNotification[]): PanelEntry[] {
  const entries: PanelEntry[] = []

  for (const row of rows) {
    const last = entries[entries.length - 1]

    if (
      row.group_key &&
      last?.kind === 'group' &&
      last.key === row.group_key
    ) {
      last.rows.push(row)
      continue
    }

    if (row.group_key) {
      entries.push({ kind: 'group', key: row.group_key, rows: [row] })
      continue
    }

    entries.push({ kind: 'single', key: `d-${row.id}`, row })
  }

  return entries.map((e) =>
    e.kind === 'group' && e.rows.length === 1
      ? { kind: 'single' as const, key: `d-${e.rows[0].id}`, row: e.rows[0] }
      : e,
  )
}

interface DayGroup {
  label: string
  entries: PanelEntry[]
}

interface Section {
  key: 'unread' | 'read'
  label: string
  groups: DayGroup[]
}

function entryDate(entry: PanelEntry): string | null {
  return entry.kind === 'single' ? entry.row.created_at : entry.rows[0].created_at
}

function groupByDay(rows: ApiNotification[]): DayGroup[] {
  const groups: DayGroup[] = []

  for (const entry of collapseGroups(rows)) {
    const label = dayGroupLabel(entryDate(entry))
    const last = groups[groups.length - 1]

    if (last && last.label === label) last.entries.push(entry)
    else groups.push({ label, entries: [entry] })
  }

  return groups
}

function buildSections(rows: ApiNotification[]): Section[] {
  const unread = rows.filter((r) => !r.is_read)
  const read = rows.filter((r) => r.is_read)

  const sections: Section[] = []

  if (unread.length) {
    sections.push({ key: 'unread', label: 'Unread', groups: groupByDay(unread) })
  }
  if (read.length) {
    sections.push({ key: 'read', label: 'Earlier', groups: groupByDay(read) })
  }

  return sections
}

function NotificationRow({
  row,
  onSelect,
  onOpen,
  failure,
  opening,
}: {
  row: ApiNotification
  onSelect: (row: ApiNotification) => void
  onOpen: (row: ApiNotification) => void

  failure?: OpenFailure
  opening: boolean
}) {
  const severity = SEVERITY[toSeverity(row.event.severity)]
  const navigable = entityPath(row.event) !== null

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={() => onSelect(row)}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault()
          onSelect(row)
        }
      }}
      className={cn(
        'relative flex w-full cursor-pointer gap-3 border-b border-line/60 px-4 py-3 text-left transition-colors',
        'hover:bg-canvas-alt focus:bg-canvas-alt focus:outline-none',
        !row.is_read && 'bg-brand-soft/25',
      )}
    >
      {/* The severity indicator: a full-height bar rather than a dot, so the
          three levels are distinguishable at a glance down the list instead of
          needing to be read one row at a time. */}
      <span
        aria-hidden
        className={cn('mt-0.5 w-1 shrink-0 self-stretch rounded-full', severity.bar)}
      />

      <span className="min-w-0 flex-1">
        <span className="mb-1 flex flex-wrap items-center gap-1.5">
          <span
            className={cn(
              'rounded px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide',
              severity.chip,
            )}
          >
            {severity.label}
          </span>
          <span className="text-[11px] font-semibold text-muted">
            {moduleLabel(row.event.module)}
          </span>
          <span className="text-[11px] text-muted">·</span>
          <span className="text-[11px] text-muted">{relativeTime(row.created_at)}</span>
          {!row.is_read && (
            <span className="ml-auto h-1.5 w-1.5 shrink-0 rounded-full bg-brand" aria-label="Unread" />
          )}
        </span>

        <span
          className={cn(
            'block text-sm leading-snug text-ink',
            !row.is_read ? 'font-semibold' : 'font-medium',
          )}
        >
          {row.event.title}
        </span>

        <span className="mt-0.5 block text-xs leading-relaxed text-muted">
          {row.event.body}
        </span>

        {/* THE ACTION, rendered only when there is a record behind it. An
            inventory notification names an item at a branch and has no screen
            to open, so it shows nothing here rather than a dead control. */}
        {navigable && (!failure || failure.retryable) && (
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation()
              onOpen(row)
            }}
            disabled={opening}
            className={cn(
              'mt-1.5 inline-flex items-center gap-1 rounded border border-brand/40 px-1.5 py-0.5',
              'text-[11px] font-semibold text-brand transition-colors',
              'hover:bg-brand/10 focus:bg-brand/10 focus:outline-none disabled:opacity-60',
            )}
          >
            {opening ? <Loader2 size={11} className="animate-spin" /> : <ExternalLink size={11} />}
            {opening ? 'Opening…' : 'Open record'}
          </button>
        )}

        {/* The record has gone. Said HERE, in the row, rather than by
            navigating to a "not found" page — the user keeps the rest of the
            list they were working through. The action is replaced rather than
            sitting next to this, so it cannot be clicked again to no effect. */}
        {failure && (
          <span className="mt-1 flex items-center gap-1 text-[11px] font-medium text-muted">
            <Ban size={11} className="shrink-0" />
            {failure.message}
          </span>
        )}
      </span>
    </div>
  )
}


function GroupedRun({
  rows,
  onSelect,
  onOpen,
  failures,
  openingId,
}: {
  rows: ApiNotification[]
  onSelect: (row: ApiNotification) => void
  onOpen: (row: ApiNotification) => void
  failures: Record<number, OpenFailure>
  openingId: number | null
}) {
  const [expanded, setExpanded] = useState(false)

  const unread = rows.filter((r) => !r.is_read).length
  const module = moduleLabel(rows[0].event.module)

  return (
    <div className="border-b border-line/60">
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
        className={cn(
          'flex w-full items-center gap-3 px-4 py-3 text-left transition-colors hover:bg-canvas-alt',
          unread > 0 && 'bg-brand-soft/25',
        )}
      >
        <Layers size={15} className="shrink-0 text-muted" />

        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold text-ink">
            {rows.length} updates in {module}
          </span>
          <span className="mt-0.5 block text-[11px] text-muted">
            {unread > 0 ? `${unread} unread · ` : ''}
            {relativeTime(rows[rows.length - 1].created_at)} –{' '}
            {relativeTime(rows[0].created_at)}
          </span>
        </span>

        <ChevronDown
          size={14}
          className={cn(
            'shrink-0 text-muted transition-transform duration-200',
            expanded && 'rotate-180',
          )}
        />
      </button>

      {/* Indented so an expanded run reads as belonging to its header rather
          than as the list resuming. */}
      {expanded && (
        <div className="border-l-2 border-line pl-1">
          {rows.map((row) => (
            <NotificationRow
              key={row.id}
              row={row}
              onSelect={onSelect}
              onOpen={onOpen}
              failure={failures[row.id]}
              opening={openingId === row.id}
            />
          ))}
        </div>
      )}
    </div>
  )
}


function Skeleton() {
  return (
    <div className="space-y-3 p-4" aria-hidden>
      {[0, 1, 2, 3, 4].map((i) => (
        <div key={i} className="flex gap-3">
          <div className="h-12 w-1 shrink-0 animate-pulse rounded-full bg-line" />
          <div className="flex-1 space-y-2">
            <div className="h-3 w-24 animate-pulse rounded bg-line" />
            <div className="h-3.5 w-3/4 animate-pulse rounded bg-line" />
            <div className="h-3 w-full animate-pulse rounded bg-line" />
          </div>
        </div>
      ))}
    </div>
  )
}

function EmptyState() {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-6 py-16 text-center">
      <BellOff size={28} className="text-muted" />
      <p className="text-sm font-semibold text-ink">Nothing to catch up on</p>
      <p className="max-w-[15rem] text-xs text-muted">
        Alerts about delayed consignments, stock running low and payments coming
        due will appear here.
      </p>
    </div>
  )
}


export function NotificationPanel({
  open,
  onClose,
}: {
  open: boolean
  onClose: () => void
}) {
  const navigate = useNavigate()
  const list = useNotificationList(open)
  const markRead = useMarkRead()
  const markAllRead = useMarkAllRead()

  const [failures, setFailures] = useState<Record<number, OpenFailure>>({})
  const [openingId, setOpeningId] = useState<number | null>(null)

  const sections = useMemo(() => buildSections(list.rows), [list.rows])
  const hasUnread = list.rows.some((r) => !r.is_read)

  useEffect(() => {
    if (!open) return
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [open, onClose])

  if (!open) return null


  const handleSelect = (row: ApiNotification) => {
    if (!row.is_read) markRead.mutate(row.id)
  }


  const handleOpen = async (row: ApiNotification) => {
    if (!row.is_read) markRead.mutate(row.id)

    const path = entityPath(row.event)
    if (!path) return

    setOpeningId(row.id)
    setFailures((current) => {
      const next = { ...current }
      delete next[row.id]
      return next
    })

    try {
      const availability = await checkEntityAvailable(row.event)

      if (availability === 'ok') {
        onClose()
        navigate(path)
        return
      }

      setFailures((current) => ({
        ...current,
        [row.id]: OPEN_FAILURE[availability],
      }))
    } finally {
      setOpeningId(null)
    }
  }

  const showError = list.isError
  const showSkeleton = list.isLoading && !list.rows.length
  const showEmpty = !list.isLoading && !list.isError && !list.rows.length

  return (
    <>
      {/* Click-away. A real element rather than a document listener so the
          bell's own toggle isn't fighting it for the same click. */}
      <div
        className="animate-fade-in fixed inset-0 z-30 bg-navy-deep/20"
        onClick={onClose}
        aria-hidden
      />

      <aside
        role="dialog"
        aria-label="Notifications"
        className={cn(
          'animate-scale-in fixed right-3 top-16 z-40 flex max-h-[min(34rem,calc(100vh-5rem))] w-[min(26rem,calc(100vw-1.5rem))]',
          'flex-col overflow-hidden rounded-xl border border-line bg-surface shadow-lg',
        )}
      >
        <header className="flex shrink-0 items-center gap-2 border-b border-line px-4 py-3">
          <h2 className="font-display text-sm font-bold text-ink">Notifications</h2>
          {list.total > 0 && (
            <span className="text-xs text-muted">({list.total})</span>
          )}

          <div className="ml-auto flex items-center gap-1">
            {hasUnread && (
              <button
                type="button"
                onClick={() => markAllRead.mutate()}
                disabled={markAllRead.isPending}
                className="flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-semibold text-brand hover:bg-canvas-alt disabled:opacity-50"
              >
                <CheckCheck size={13} />
                Mark all read
              </button>
            )}
            <button
              type="button"
              onClick={onClose}
              title="Close"
              className="rounded-lg p-1.5 text-muted hover:bg-canvas-alt hover:text-ink"
            >
              <X size={15} />
            </button>
          </div>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto">
          {showError && (
            <div className="flex items-start gap-2 border-b border-line bg-risk-bg px-4 py-2.5 text-risk">
              <AlertCircle size={14} className="mt-0.5 shrink-0" />
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold">Could not load notifications</p>
                <button
                  type="button"
                  onClick={() => list.refetch()}
                  className="mt-0.5 text-[11px] font-semibold underline underline-offset-2"
                >
                  Try again
                </button>
              </div>
            </div>
          )}

          {showSkeleton && <Skeleton />}
          {showEmpty && <EmptyState />}

          {sections.map((section) => (
            <section key={section.key}>
              <h3 className="sticky top-0 z-10 bg-canvas-alt/95 px-4 py-1.5 text-[10px] font-bold uppercase tracking-wider text-muted backdrop-blur">
                {section.label}
              </h3>
              {section.groups.map((group) => (
                <div key={`${section.key}-${group.label}`}>
                  <h4 className="px-4 pb-1 pt-2.5 text-[11px] font-semibold text-muted">
                    {group.label}
                  </h4>
                  {group.entries.map((entry) =>
                    entry.kind === 'group' ? (
                      <GroupedRun
                        key={entry.key}
                        rows={entry.rows}
                        onSelect={handleSelect}
                        onOpen={(r) => void handleOpen(r)}
                        failures={failures}
                        openingId={openingId}
                      />
                    ) : (
                      <NotificationRow
                        key={entry.key}
                        row={entry.row}
                        onSelect={handleSelect}
                        onOpen={(r) => void handleOpen(r)}
                        failure={failures[entry.row.id]}
                        opening={openingId === entry.row.id}
                      />
                    ),
                  )}
                </div>
              ))}
            </section>
          ))}

          {/* A button rather than scroll-position detection: explicit, works
              with a keyboard, and cannot fire a request because a trackpad
              overscrolled. */}
          {list.hasNextPage && (
            <div className="p-3">
              <button
                type="button"
                onClick={() => list.fetchNextPage()}
                disabled={list.isFetchingNextPage}
                className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-line px-3 py-2 text-xs font-semibold text-ink hover:bg-canvas-alt disabled:opacity-60"
              >
                {list.isFetchingNextPage && <Loader2 size={13} className="animate-spin" />}
                {list.isFetchingNextPage ? 'Loading…' : 'Load more'}
              </button>
            </div>
          )}
        </div>
      </aside>
    </>
  )
}
