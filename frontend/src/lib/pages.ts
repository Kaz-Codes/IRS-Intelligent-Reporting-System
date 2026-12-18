import {
  Gauge, Target, ClipboardList, BarChart3, MessageSquare, Users, Boxes,
  type LucideIcon,
} from 'lucide-react'
import type { PageKey } from '@/theme/tokens'
import { can, canViewDashboard, pagesForUser, type Access, type DashboardKey, type ModuleKey } from './roleAccess'

export interface PageDef {
  key: PageKey
  label: string
  path: string
  icon: LucideIcon

  children?: PageChild[]
}


export interface PageChild {
  label: string
  path: string
  module?: ModuleKey
  dashboard?: DashboardKey
}

export function childVisible(access: Access | null | undefined, child: PageChild): boolean {
  if (child.dashboard) return canViewDashboard(access, child.dashboard)
  if (child.module) return can(access, 'view', child.module)
  return false
}

export const PAGE_DEFS: PageDef[] = [
  { key: 'assistant', label: 'AI-Assistant', path: '/assistant', icon: MessageSquare },
  { key: 'dashboard', label: 'Dashboards', path: '/dashboard', icon: Gauge },
  {
    key: 'kpis', label: 'KPIs', path: '/kpis/stores', icon: Target,
    children: [
      { label: 'Purchases', path: '/kpis/purchases', dashboard: 'purchases' },
      { label: 'Stores', path: '/kpis/stores', dashboard: 'inventory' },
      { label: 'Imports', path: '/kpis/imports', dashboard: 'imports' },
      { label: 'Logistics', path: '/kpis/logistics', dashboard: 'logistics' },
    ],
  },
  { key: 'reports', label: 'Customize Reports', path: '/reports', icon: BarChart3 },
  {
    key: 'dataEntry', label: 'Operations', path: '/imports-status', icon: ClipboardList,
    children: [
      { label: 'Imports Status', path: '/imports-status', module: 'imports' },
      { label: 'Logistics Status', path: '/logistics-status', module: 'logistics' },
      { label: 'Trucking Status', path: '/trucking-status', module: 'trucking' },
    ],
  },
  { key: 'masters', label: 'Masters', path: '/masters', icon: Boxes },
  { key: 'userManagement', label: 'User Management', path: '/user-management', icon: Users },
]


export function defaultPathForUser(access: Access | null | undefined): string {
  const allowed = pagesForUser(access)
  if (allowed.includes('assistant')) {
    const assistantDef = PAGE_DEFS.find((p) => p.key === 'assistant')
    if (assistantDef) return assistantDef.path
  }
  const first = PAGE_DEFS.find((p) => allowed.includes(p.key))
  if (!first) return '/login'

  if (first.children) {
    const child = first.children.find((c) => childVisible(access, c))
    if (child) return child.path
  }

  return first.path
}
