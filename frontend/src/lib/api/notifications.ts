import { ApiError, apiFetch, BASE_URL } from './client'
import { getConsignment } from './imports'
import { getLogisticsOrder } from './logistics'
import { getTruckingJob } from './trucking'

export type NotificationSeverity = 'critical' | 'important' | 'info'


export type NotificationModule =
  | 'imports'
  | 'logistics'
  | 'trucking'
  | 'inventory'
  | 'system'

export interface ApiNotificationEvent {
  id: number
  event_type: string
  severity: string
  tier: string
  module: string
  title: string
  body: string

  entity_type: string | null
  entity_id: number | null
  branch: string | null
  payload: Record<string, unknown>
  created_at: string | null
}


export interface ApiNotification {
  id: number
  channel: string
  status: string
  read_at: string | null
  is_read: boolean
  created_at: string | null

  group_key: string | null
  event: ApiNotificationEvent
}

interface ListEnvelope {
  status_code: number
  detail: string
  data: ApiNotification[]
  pagination: {
    page: number
    page_size: number
    total: number
    total_pages: number
  }
}

interface UnreadEnvelope {
  status_code: number
  detail: string
  data: { unread: number }
}

export interface NotificationQuery {
  page?: number
  pageSize?: number
  unreadOnly?: boolean
  module?: string
}

export const NOTIFICATION_PAGE_SIZE = 20

export async function listNotifications(query: NotificationQuery = {}) {
  const params = new URLSearchParams()

  if (query.page != null) params.set('page', String(query.page))
  if (query.pageSize != null) params.set('page_size', String(query.pageSize))
  if (query.unreadOnly) params.set('unread_only', 'true')
  if (query.module) params.set('module', query.module)

  const res = await apiFetch<ListEnvelope>(`/notifications/?${params.toString()}`)
  return { rows: res.data ?? [], pagination: res.pagination }
}


export async function fetchUnreadCount(): Promise<number> {
  const res = await apiFetch<UnreadEnvelope>('/notifications/unread-count')
  return res.data?.unread ?? 0
}


export async function markNotificationRead(id: number): Promise<void> {
  await apiFetch(`/notifications/${id}/read`, { method: 'POST' })
}

export async function markAllNotificationsRead(): Promise<number> {
  const res = await apiFetch<{ data: { updated: number } }>(
    '/notifications/read-all',
    { method: 'POST' },
  )
  return res.data?.updated ?? 0
}


function socketUrl(path: string): string {
  const base = BASE_URL.replace(/^http/, 'ws').replace(/\/$/, '')
  return `${base}${path}`
}

export function subscribeToNotifications(
  onEvent: (event: ApiNotificationEvent) => void,
  options: { onStatus?: (connected: boolean) => void } = {},
): () => void {
  let socket: WebSocket | null = null
  let retryTimer: ReturnType<typeof setTimeout> | undefined
  let attempts = 0
  let closed = false

  const open = () => {
    if (closed) return

    try {
      socket = new WebSocket(socketUrl('/notifications/ws'))
    } catch {
      const delay = Math.min(1000 * 2 ** attempts, 15000)
      attempts += 1
      retryTimer = setTimeout(open, delay)
      return
    }

    socket.onopen = () => {
      attempts = 0
      options.onStatus?.(true)
    }

    socket.onmessage = (event) => {
      try {
        onEvent(JSON.parse(event.data) as ApiNotificationEvent)
      } catch {
      }
    }

    socket.onclose = () => {
      options.onStatus?.(false)
      if (closed) return
      const delay = Math.min(1000 * 2 ** attempts, 15000)
      attempts += 1
      retryTimer = setTimeout(open, delay)
    }

    socket.onerror = () => socket?.close()
  }

  open()

  return () => {
    closed = true
    if (retryTimer) clearTimeout(retryTimer)
    socket?.close()
  }
}

export function toSeverity(value: string | null | undefined): NotificationSeverity {
  if (value === 'critical' || value === 'important' || value === 'info') return value
  return 'info'
}

const MODULE_LABELS: Record<string, string> = {
  imports: 'Imports',
  logistics: 'Logistics',
  trucking: 'Trucking',
  inventory: 'Stores',
  system: 'System',
}

export function moduleLabel(value: string | null | undefined): string {
  if (!value) return 'General'
  return MODULE_LABELS[value] ?? value
}


export function entityPath(event: ApiNotificationEvent): string | null {
  if (event.entity_id == null) return null

  switch (event.entity_type) {
    case 'consignment':
      return `/imports-status/${event.entity_id}`
    case 'logistics_order':
      return `/logistics-status/${event.entity_id}`
    case 'trucking_job':
      return `/trucking-status/${event.entity_id}`
    default:
      return null
  }
}


export type EntityAvailability = 'ok' | 'missing' | 'forbidden' | 'error'

export async function checkEntityAvailable(
  event: ApiNotificationEvent,
): Promise<EntityAvailability> {
  const id = event.entity_id
  if (id == null) return 'missing'

  const fetchers: Record<string, (id: number) => Promise<unknown>> = {
    consignment: getConsignment,
    logistics_order: getLogisticsOrder,
    trucking_job: getTruckingJob,
  }

  const fetcher = event.entity_type ? fetchers[event.entity_type] : undefined
  if (!fetcher) return 'missing'

  try {
    await fetcher(id)
    return 'ok'
  } catch (err) {
    if (err instanceof ApiError) {
      if (err.status === 404) return 'missing'
      if (err.status === 403) return 'forbidden'
    }
    return 'error'
  }
}


export function relativeTime(iso: string | null): string {
  if (!iso) return ''

  const then = new Date(iso).getTime()
  if (Number.isNaN(then)) return ''

  const seconds = Math.floor((Date.now() - then) / 1000)

  if (seconds < 60) return 'just now'
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`
  if (seconds < 604800) return `${Math.floor(seconds / 86400)}d ago`

  return new Date(iso).toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}


export function dayGroupLabel(iso: string | null): string {
  if (!iso) return 'Earlier'

  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return 'Earlier'

  const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
  const days = Math.round((startOfDay(new Date()) - startOfDay(date)) / 86400000)

  if (days <= 0) return 'Today'
  if (days === 1) return 'Yesterday'

  return date.toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}
