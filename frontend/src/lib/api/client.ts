export const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'


interface FieldError {
  loc?: (string | number)[]
  msg?: string
  field?: string
  message?: string
}

function describeFieldErrors(errors: FieldError[]): string {
  return errors
    .map((e) => {
      const path = Array.isArray(e.loc)
        ? e.loc.slice(e.loc[0] === 'body' ? 1 : 0).join('.')
        : (e.field ?? '')
      const text = e.msg ?? e.message ?? ''
      if (path && text) return `${path}: ${text}`
      return text || path
    })
    .filter(Boolean)
    .join('; ')
}

export class ApiError extends Error {
  status: number

  detail: unknown

  constructor(status: number, detail: unknown) {
    let message: string
    if (typeof detail === 'string') {
      message = detail
    } else if (Array.isArray(detail)) {
      message = detail.length
        ? (describeFieldErrors(detail as FieldError[]) || `Request failed (${status})`)
        : `Request failed (${status})`
    } else {
      message = (detail as { message?: string })?.message ?? `Request failed (${status})`
    }
    super(message)
    this.status = status
    this.detail = detail
  }
}


export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...init.headers },
  })

  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new ApiError(res.status, body?.detail)
  }

  return res.json() as Promise<T>
}


export async function apiFetchBlob(path: string, init: RequestInit = {}): Promise<Blob> {
  const res = await fetch(`${BASE_URL}${path}`, { ...init, credentials: 'include' })

  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new ApiError(res.status, body?.detail)
  }

  return res.blob()
}
