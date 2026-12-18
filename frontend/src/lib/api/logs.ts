import { apiFetch, BASE_URL } from './client'

interface BackendLog {
  id: number
  user_id: number | null
  username: string | null
  action: string
  method: string | null
  path: string | null
  entity_type: string | null
  entity_id: number | null
  status_code: number | null
  created_at: string | null
}

export interface ActivityLogEntry {
  id: number
  userId: number | null
  username: string | null
  action: string
  method: string | null
  path: string | null
  entityType: string | null
  entityId: number | null
  statusCode: number | null
  createdAt: string | null

  failed: boolean
}

interface Envelope<T> {
  status: number
  message: string
  data: T
}

const toEntry = (l: BackendLog): ActivityLogEntry => ({
  id: l.id,
  userId: l.user_id,
  username: l.username,
  action: l.action,
  method: l.method,
  path: l.path,
  entityType: l.entity_type,
  entityId: l.entity_id,
  statusCode: l.status_code,
  createdAt: l.created_at,
  failed: l.status_code != null && l.status_code >= 400,
})


export async function listLogs(params: { userId?: number; limit?: number } = {}): Promise<ActivityLogEntry[]> {
  const query = new URLSearchParams()
  if (params.userId != null) query.set('user_id', String(params.userId))
  if (params.limit != null) query.set('limit', String(params.limit))
  const qs = query.toString()

  const res = await apiFetch<Envelope<BackendLog[]>>(`/logs/${qs ? `?${qs}` : ''}`)
  return (res.data ?? []).map(toEntry)
}


function socketUrl(path: string): string {
  const base = BASE_URL.replace(/^http/, 'ws').replace(/\/$/, '')
  return `${base}${path}`
}


export function subscribeToLogs(
  onEntry: (entry: ActivityLogEntry) => void,
  options: { userId?: number; onStatus?: (connected: boolean) => void } = {},
): () => void {
  const path = options.userId != null ? `/logs/ws/${options.userId}` : '/logs/ws'

  let socket: WebSocket | null = null
  let retryTimer: ReturnType<typeof setTimeout> | undefined
  let attempts = 0
  let closed = false

  const open = () => {
    if (closed) return

    socket = new WebSocket(socketUrl(path))

    socket.onopen = () => {
      attempts = 0
      options.onStatus?.(true)
    }

    socket.onmessage = (event) => {
      try {
        onEntry(toEntry(JSON.parse(event.data) as BackendLog))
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

const ACTION_VERB: Record<string, string> = {
  Login: 'logged in',
  Logout: 'logged out',
  Create: 'created',
  Update: 'updated',
  Delete: 'deleted',
  Revert: 'reverted',
  Restore: 'restored',
  Verify: 'verified',
  'Status change': 'changed the status of',
  'ETA revision': 'revised the ETA of',
}

const ENTITY_NOUN: Record<string, string> = {
  users: 'account',
  consignments: 'import consignment',
  logistics: 'logistics order',
  trucking: 'trucking trip',
  masters: 'master record',
  reports: 'report',
  auth: 'session',
}


export function describeLog(entry: ActivityLogEntry): string {
  const verb = ACTION_VERB[entry.action] ?? entry.action.toLowerCase()

  if (entry.action === 'Login' || entry.action === 'Logout') return verb

  const noun = entry.entityType ? (ENTITY_NOUN[entry.entityType] ?? entry.entityType) : null
  if (!noun) return verb

  return `${verb} ${noun}${entry.entityId != null ? ` #${entry.entityId}` : ''}`
}
