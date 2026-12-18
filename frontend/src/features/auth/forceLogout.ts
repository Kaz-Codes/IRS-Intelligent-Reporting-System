export const STORAGE_KEY = 'irs-user-v4'

export function forceLogout() {
  window.localStorage.removeItem(STORAGE_KEY)
  window.location.href = '/login'
}
