import { apiFetch, ApiError } from './client'
import type { Permission } from '@/lib/roleAccess'

interface BackendLoginResponse {
  status: number
  message: string
  data: {
    id: number
    username: string

    is_admin: boolean

    permissions: Permission[]
  }
}


export async function backendLogin(username: string, password: string) {
  return apiFetch<BackendLoginResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
}

export async function backendLogout() {
  return apiFetch<unknown>('/auth/logout', { method: 'POST' })
}


export async function sendHeartbeat() {
  return apiFetch<{ status: number }>('/auth/heartbeat', { method: 'POST' })
}

export { ApiError }
