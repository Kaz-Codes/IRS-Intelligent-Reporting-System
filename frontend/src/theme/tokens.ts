export const BRAND = '#A16207'
export const BRAND_DEEP = '#7C4A05'
export const BRAND_LIGHT = '#E0A50B'

export const VIOLET = '#3B4654'

export const GOLD = '#F8D807'


export const CHART_SEQUENCE = ['#B87F09', '#0F766E', '#3B4654', '#B4531A', '#3E6E9E', '#8A6E2F']

export type PageKey =
  | 'dashboard'
  | 'kpis'
  | 'purchases'
  | 'inventory'
  | 'imports'
  | 'importsStatus'
  | 'logisticsStatus'
  | 'truckingStatus'
  | 'dataEntry'
  | 'logistics'
  | 'reports'
  | 'assistant'
  | 'userManagement'
  | 'masters'


export const MODULE_ACCENTS: Record<PageKey, string> = {
  dashboard: BRAND,
  kpis: '#3E6E9E',
  purchases: '#B4531A',
  inventory: '#0F766E',
  imports: '#3E6E9E',
  importsStatus: '#3B4654',
  logisticsStatus: '#5C5346',
  truckingStatus: '#8A6E2F',
  dataEntry: '#0F766E',
  logistics: '#3B4654',
  reports: '#5C5346',
  assistant: BRAND,
  userManagement: '#6B6156',
  masters: '#0F766E',
}

export interface Palette {
  navy: string
  navyDeep: string
  goldSoft: string
  brandSoft: string
  ink: string
  muted: string
  line: string
  surface: string
  canvas: string
  canvasAlt: string
  sidebarBg: string
  risk: string
  riskBg: string
  watch: string
  watchBg: string
  healthy: string
  healthyBg: string
  info: string
  infoBg: string
}

export const LIGHT: Palette = {
  navy: '#1A1614', navyDeep: '#0A0806', goldSoft: '#FDF4D3', brandSoft: '#FBF0D9',
  ink: '#1A1614', muted: '#6B6156', line: '#E6DFD2',
  surface: '#FFFFFF', canvas: '#FAF8F5', canvasAlt: '#F3EFE8', sidebarBg: '#FFFFFF',
  risk: '#B42318', riskBg: '#FBEBE9', watch: '#C2410C', watchBg: '#FDF2E3',
  healthy: '#17694A', healthyBg: '#E7F5EF', info: '#1F5F8B', infoBg: '#E9F1F7',
}

export const DARK: Palette = {
  navy: '#F2EDE4', navyDeep: '#0A0806', goldSoft: '#4A3708', brandSoft: '#2E2208',
  ink: '#F2EDE4', muted: '#A79A88', line: '#332C21',
  surface: '#17140F', canvas: '#0A0908', canvasAlt: '#211C15', sidebarBg: '#100E0A',
  risk: '#F58F82', riskBg: '#2A1A18', watch: '#F0A868', watchBg: '#2A2015',
  healthy: '#4FD394', healthyBg: '#14281F', info: '#7FC0EA', infoBg: '#10222F',
}

type StatusRole = 'risk' | 'watch' | 'healthy'

const STATUS_ROLES: Record<string, StatusRole> = {
  delayed: 'risk', 'pending clearance': 'risk', 'below reorder': 'risk',
  'out of stock': 'risk', critical: 'risk', 'order cancelled': 'risk', incomplete: 'risk',
  pending: 'watch', 'in transit': 'watch', watch: 'watch',
  'under production': 'watch', 'ready awaiting sailing': 'watch',
  'under custom clearance': 'watch', 'costing in process': 'watch',
  'lc in process': 'watch', 't/t in process': 'watch', 'under de-stuffing': 'watch',
  'pending to be order': 'watch', 'under inspection': 'watch', 'assigned to gate out': 'watch',
  sailing: 'watch', 'at hub': 'watch', 'at port': 'watch',
  'pending packing': 'watch', 'in progress': 'watch', 'near complete': 'watch',
  'under packing': 'watch', transportation: 'watch', 'under shipping arrangement': 'watch',
  'on water': 'watch',
  completed: 'healthy', cleared: 'healthy', ok: 'healthy', delivered: 'healthy',
  healthy: 'healthy', 'arrived at works': 'healthy', 'arrived at hub': 'healthy', complete: 'healthy',
}


export function statusColors(label: string, palette: Palette): [string, string] {
  const role = STATUS_ROLES[label.trim().toLowerCase()]
  if (role === 'risk') return [palette.risk, palette.riskBg]
  if (role === 'watch') return [palette.watch, palette.watchBg]
  if (role === 'healthy') return [palette.healthy, palette.healthyBg]
  return [palette.info, palette.infoBg]
}
