import type { ReactNode } from 'react'
import { Navigate } from 'react-router-dom'
import { useAuth } from './AuthContext'
import { canViewDashboard, pagesForUser, type DashboardKey } from '@/lib/roleAccess'
import { defaultPathForUser } from '@/lib/pages'
import type { PageKey } from '@/theme/tokens'


export function RequirePage({ pageKey, dashboard, children }: {
  pageKey: PageKey

  dashboard?: DashboardKey
  children: ReactNode
}) {
  const { user } = useAuth()
  const allowed = pagesForUser(user)

  if (!allowed.includes(pageKey) || (dashboard && !canViewDashboard(user, dashboard))) {
    return <Navigate to={defaultPathForUser(user)} replace />
  }

  return <>{children}</>
}
