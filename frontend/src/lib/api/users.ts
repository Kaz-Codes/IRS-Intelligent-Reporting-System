import { apiFetch } from './client'
import type { Permission } from '@/lib/roleAccess'

export type NotificationTier = 'operational' | 'managerial' | 'executive'

export interface BackendUser {
  id: number
  username: string
  password: string
  is_admin: boolean
  permissions: Permission[]
  is_active: boolean
  notification_tier: NotificationTier
  phone_number: string | null
  whatsapp_opted_in: boolean

  whatsapp_opted_in_at: string | null
}


export interface UserAccount {
  id: number
  username: string
  password: string
  isAdmin: boolean
  permissions: Permission[]
  isActive: boolean
  notificationTier: NotificationTier
  phoneNumber: string
  whatsappOptedIn: boolean
  whatsappOptedInAt: string | null
}


export const NOTIFICATION_TIERS: {
  value: NotificationTier
  label: string
  hint: string
}[] = [
  {
    value: 'operational',
    label: 'Operational',
    hint: 'Receives every notification. The default.',
  },
  {
    value: 'managerial',
    label: 'Managerial',
    hint: 'Receives managerial and executive notifications.',
  },
  {
    value: 'executive',
    label: 'Executive',
    hint: 'Receives only material business events.',
  },
]


const E164 = /^\+[1-9]\d{6,14}$/

export function phoneError(phone: string): string | null {
  const value = phone.trim()
  if (!value) return null
  if (!E164.test(value)) {
    return "Phone must start with '+' and contain digits only, e.g. +923001234567"
  }
  return null
}

interface Envelope<T> {
  status: number
  message: string
  data: T
}


export const MIN_CREDENTIAL_LENGTH = 1

const toAccount = (u: BackendUser): UserAccount => ({
  id: u.id,
  username: u.username,
  password: u.password,
  isAdmin: u.is_admin,
  permissions: u.permissions ?? [],
  isActive: u.is_active,
  notificationTier: u.notification_tier ?? 'operational',
  phoneNumber: u.phone_number ?? '',
  whatsappOptedIn: u.whatsapp_opted_in ?? false,
  whatsappOptedInAt: u.whatsapp_opted_in_at ?? null,
})

export interface UserPayload {
  username: string
  password: string
  isAdmin: boolean
  permissions: Permission[]
  isActive?: boolean
  notificationTier?: NotificationTier
  phoneNumber?: string
  whatsappOptedIn?: boolean
}


function toBody(input: UserPayload) {
  const phone = input.phoneNumber?.trim() ?? ''

  return JSON.stringify({
    username: input.username.trim(),
    password: input.password,
    is_admin: input.isAdmin,
    permissions: input.isAdmin ? [] : input.permissions,
    is_active: input.isActive ?? true,
    notification_tier: input.notificationTier ?? 'operational',
    phone_number: phone || null,
    whatsapp_opted_in: phone ? (input.whatsappOptedIn ?? false) : false,
  })
}


export function credentialError(username: string, password: string, editing = false): string | null {
  if (username.trim().length < MIN_CREDENTIAL_LENGTH) {
    return 'Username is required'
  }
  if (!(editing && password === '') && password.length < MIN_CREDENTIAL_LENGTH) {
    return 'Password is required'
  }
  return null
}

export async function listUsers(): Promise<UserAccount[]> {
  const res = await apiFetch<Envelope<BackendUser[]>>('/users/')
  return (res.data ?? []).map(toAccount)
}

export async function createUser(input: UserPayload): Promise<UserAccount> {
  const res = await apiFetch<Envelope<BackendUser>>('/users/', {
    method: 'POST',
    body: toBody(input),
  })
  return toAccount(res.data)
}


export async function updateUser(id: number, input: UserPayload): Promise<UserAccount> {
  const res = await apiFetch<Envelope<BackendUser>>(`/users/${id}`, {
    method: 'PUT',
    body: toBody(input),
  })
  return toAccount(res.data)
}


export async function setUserActive(id: number, isActive: boolean): Promise<UserAccount> {
  const res = await apiFetch<Envelope<BackendUser>>(
    `/users/${id}/status?is_active=${isActive}`,
    { method: 'PUT' },
  )
  return toAccount(res.data)
}
