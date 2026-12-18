import type { PageKey } from '@/theme/tokens'

export const CAN_VIEW_IMPORTS = 'can_view_imports_consignments'
export const CAN_ADD_IMPORTS = 'can_add_imports_consignments'
export const CAN_EDIT_IMPORTS = 'can_edit_imports_consignments'

export const CAN_VIEW_LOGISTICS = 'can_view_logistics_consignments'
export const CAN_ADD_LOGISTICS = 'can_add_logistics_consignments'
export const CAN_EDIT_LOGISTICS = 'can_edit_logistics_consignments'

export const CAN_VIEW_TRUCKING = 'can_view_trucking_consignments'
export const CAN_ADD_TRUCKING = 'can_add_trucking_consignments'
export const CAN_EDIT_TRUCKING = 'can_edit_trucking_consignments'

export const CAN_VIEW_OVERVIEW_DASHBOARD = 'can_view_overview_dashboard'
export const CAN_VIEW_IMPORTS_DASHBOARD = 'can_view_imports_dashboard'
export const CAN_VIEW_LOGISTICS_DASHBOARD = 'can_view_logistics_dashboard'
export const CAN_VIEW_PURCHASES_DASHBOARD = 'can_view_purchases_dashboard'
export const CAN_VIEW_INVENTORY_DASHBOARD = 'can_view_inventory_dashboard'

export const CAN_VIEW_MASTER = 'can_view_master'
export const CAN_ADD_MASTER = 'can_add_master'
export const CAN_EDIT_MASTER = 'can_edit_master'

export const CAN_USE_ASSISTANT = 'can_use_assistant'
export const CAN_MAKE_REPORTS = 'can_make_reports'


export const PERMISSION_GROUPS: { group: string; permissions: { value: Permission; label: string }[] }[] = [
  {
    group: 'Imports — Data Entry',
    permissions: [
      { value: CAN_VIEW_IMPORTS, label: 'View' },
      { value: CAN_ADD_IMPORTS, label: 'Add' },
      { value: CAN_EDIT_IMPORTS, label: 'Edit' },
    ],
  },
  {
    group: 'Logistics — Data Entry',
    permissions: [
      { value: CAN_VIEW_LOGISTICS, label: 'View' },
      { value: CAN_ADD_LOGISTICS, label: 'Add' },
      { value: CAN_EDIT_LOGISTICS, label: 'Edit' },
    ],
  },
  {
    group: 'Trucking — Data Entry',
    permissions: [
      { value: CAN_VIEW_TRUCKING, label: 'View' },
      { value: CAN_ADD_TRUCKING, label: 'Add' },
      { value: CAN_EDIT_TRUCKING, label: 'Edit' },
    ],
  },
  {
    group: 'Dashboards',
    permissions: [
      { value: CAN_VIEW_OVERVIEW_DASHBOARD, label: 'Overview' },
      { value: CAN_VIEW_IMPORTS_DASHBOARD, label: 'Imports' },
      { value: CAN_VIEW_LOGISTICS_DASHBOARD, label: 'Logistics' },
      { value: CAN_VIEW_PURCHASES_DASHBOARD, label: 'Purchases' },
      { value: CAN_VIEW_INVENTORY_DASHBOARD, label: 'Stores' },
    ],
  },
  {
    group: 'Master Data',
    permissions: [
      { value: CAN_VIEW_MASTER, label: 'View masters' },
      { value: CAN_ADD_MASTER, label: 'Add inline' },
      { value: CAN_EDIT_MASTER, label: 'Manage masters' },
    ],
  },
  {
    group: 'Other',
    permissions: [
      { value: CAN_MAKE_REPORTS, label: 'Customize Reports' },
      { value: CAN_USE_ASSISTANT, label: 'Assistant' },
    ],
  },
]


export const PERMISSIONS = PERMISSION_GROUPS.flatMap((g) => g.permissions)

export const PERMISSION_NAMES = [
  CAN_VIEW_IMPORTS, CAN_ADD_IMPORTS, CAN_EDIT_IMPORTS,
  CAN_VIEW_LOGISTICS, CAN_ADD_LOGISTICS, CAN_EDIT_LOGISTICS,
  CAN_VIEW_TRUCKING, CAN_ADD_TRUCKING, CAN_EDIT_TRUCKING,
  CAN_VIEW_OVERVIEW_DASHBOARD, CAN_VIEW_IMPORTS_DASHBOARD, CAN_VIEW_LOGISTICS_DASHBOARD,
  CAN_VIEW_PURCHASES_DASHBOARD, CAN_VIEW_INVENTORY_DASHBOARD,
  CAN_VIEW_MASTER, CAN_ADD_MASTER, CAN_EDIT_MASTER,
  CAN_USE_ASSISTANT, CAN_MAKE_REPORTS,
] as const

export type Permission = (typeof PERMISSION_NAMES)[number]


export function permissionLabel(name: Permission): string {
  for (const g of PERMISSION_GROUPS) {
    const hit = g.permissions.find((p) => p.value === name)
    if (hit) return `${g.group.split(' — ')[0]}: ${hit.label}`
  }
  return name
}


export interface Access {
  isAdmin: boolean
  permissions: Permission[]
}


export type ModuleKey = 'imports' | 'logistics' | 'trucking'

const MODULE_PERMISSIONS: Record<ModuleKey, { view: Permission; add: Permission; edit: Permission }> = {
  imports: { view: CAN_VIEW_IMPORTS, add: CAN_ADD_IMPORTS, edit: CAN_EDIT_IMPORTS },
  logistics: { view: CAN_VIEW_LOGISTICS, add: CAN_ADD_LOGISTICS, edit: CAN_EDIT_LOGISTICS },
  trucking: { view: CAN_VIEW_TRUCKING, add: CAN_ADD_TRUCKING, edit: CAN_EDIT_TRUCKING },
}

const DASHBOARD_PERMISSIONS: Permission[] = [
  CAN_VIEW_OVERVIEW_DASHBOARD, CAN_VIEW_IMPORTS_DASHBOARD, CAN_VIEW_LOGISTICS_DASHBOARD,
  CAN_VIEW_PURCHASES_DASHBOARD, CAN_VIEW_INVENTORY_DASHBOARD,
]

const DATA_ENTRY_PERMISSIONS: Permission[] = [
  CAN_VIEW_IMPORTS, CAN_ADD_IMPORTS, CAN_EDIT_IMPORTS,
  CAN_VIEW_LOGISTICS, CAN_ADD_LOGISTICS, CAN_EDIT_LOGISTICS,
  CAN_VIEW_TRUCKING, CAN_ADD_TRUCKING, CAN_EDIT_TRUCKING,
]


export type DashboardKey = 'overview' | 'purchases' | 'inventory' | 'imports' | 'logistics'

const DASHBOARD_TAB_PERMISSIONS: Record<DashboardKey, Permission> = {
  overview: CAN_VIEW_OVERVIEW_DASHBOARD,
  purchases: CAN_VIEW_PURCHASES_DASHBOARD,
  inventory: CAN_VIEW_INVENTORY_DASHBOARD,
  imports: CAN_VIEW_IMPORTS_DASHBOARD,
  logistics: CAN_VIEW_LOGISTICS_DASHBOARD,
}

export function canViewDashboard(
  access: Access | null | undefined,
  key: DashboardKey,
): boolean {
  if (!access) return false
  if (access.isAdmin) return true
  return access.permissions.includes(DASHBOARD_TAB_PERMISSIONS[key])
}


export const KPI_DASHBOARDS: DashboardKey[] = ['purchases', 'inventory', 'imports', 'logistics']

const ALL_PAGES: PageKey[] = ['assistant', 'dashboard', 'kpis', 'reports', 'dataEntry', 'masters', 'userManagement']

const has = (access: Access, ...names: Permission[]) =>
  names.some((n) => access.permissions.includes(n))


export function pagesForUser(access: Access | null | undefined): PageKey[] {
  if (!access) return []
  if (access.isAdmin) return ALL_PAGES

  const pages: PageKey[] = []
  if (has(access, CAN_USE_ASSISTANT)) pages.push('assistant')
  if (has(access, ...DASHBOARD_PERMISSIONS)) pages.push('dashboard')
  if (KPI_DASHBOARDS.some((k) => canViewDashboard(access, k))) pages.push('kpis')
  if (has(access, CAN_MAKE_REPORTS)) pages.push('reports')
  if (has(access, ...DATA_ENTRY_PERMISSIONS)) pages.push('dataEntry')
  if (has(access, CAN_VIEW_MASTER)) pages.push('masters')
  return pages
}


export type Action =
  | 'view'
  | 'enter'
  | 'editAny'
  | 'editOwnDraft'
  | 'viewReports'
  | 'manageUsers'
  | 'manageMastersFull'
  | 'manageMastersInlineCreate'

export function can(
  access: Access | null | undefined,
  action: Action,
  module?: ModuleKey,
): boolean {
  if (!access) return false
  if (access.isAdmin) return true

  const modules: ModuleKey[] = module ? [module] : ['imports', 'logistics', 'trucking']
  const forEach = (key: 'view' | 'add' | 'edit') =>
    modules.some((m) => access.permissions.includes(MODULE_PERMISSIONS[m][key]))

  switch (action) {
    case 'view':
      return forEach('view')
    case 'enter':
      return forEach('add')
    case 'editAny':
    case 'editOwnDraft':
      return forEach('edit')
    case 'viewReports':
      return has(access, CAN_MAKE_REPORTS)
    case 'manageMastersFull':
      return has(access, CAN_EDIT_MASTER)
    case 'manageMastersInlineCreate':
      return has(access, CAN_ADD_MASTER)
    case 'manageUsers':
      return false
  }
}
