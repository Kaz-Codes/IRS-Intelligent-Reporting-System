import { useSearchParams } from 'react-router-dom'
import { SegmentedControl } from '@/components/SegmentedControl'
import { useAuth } from '@/features/auth/AuthContext'
import { canViewDashboard } from '@/lib/roleAccess'
import { useSetPageModule } from '@/components/ActiveModule'
import { OverviewTab } from '@/features/overview/OverviewTab'
import { Purchases } from '@/pages/Purchases'
import { Inventory } from '@/pages/Inventory'
import { Imports } from '@/pages/Imports'
import { Logistics } from '@/pages/Logistics'

const DASH_TABS = [
  { value: 'overview', label: 'Supply Chain' },
  { value: 'purchases', label: 'Purchases' },
  { value: 'inventory', label: 'Stores' },
  { value: 'imports', label: 'Imports' },
  { value: 'logistics', label: 'Logistics' },
] as const

type DashTab = (typeof DASH_TABS)[number]['value']

const TAB_MODULE = {
  overview: 'dashboard', purchases: 'purchases', inventory: 'inventory',
  imports: 'imports', logistics: 'logistics',
} as const

export function Dashboard() {
  const { user } = useAuth()

  const tabs = DASH_TABS.filter((t) => canViewDashboard(user, t.value))

  const [searchParams, setSearchParams] = useSearchParams()
  const requestedTab = searchParams.get('tab') as DashTab | null
  const tab: DashTab = (requestedTab && tabs.some((t) => t.value === requestedTab))
    ? requestedTab
    : (tabs[0]?.value ?? 'overview')

  function setTab(next: DashTab) {
    setSearchParams((prev) => {
      const params = new URLSearchParams(prev)
      params.set('tab', next)
      return params
    }, { replace: true })
  }

  useSetPageModule(TAB_MODULE[tab])

  if (tabs.length === 0) {
    return (
      <div className="flex flex-col gap-5">
        <h1 className="font-display text-3xl font-bold text-navy">Dashboards</h1>
        <p className="text-sm text-muted">
          You do not have access to any dashboard. Ask an admin if you think
          this is wrong.
        </p>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-bold text-navy">Dashboards</h1>
          <p className="text-sm text-muted">Executive overview, plus each module's own dashboard</p>
        </div>
        <SegmentedControl options={tabs} value={tab} onChange={setTab} />
      </div>

      {tab === 'overview' && <OverviewTab />}
      {tab === 'purchases' && <Purchases />}
      {tab === 'inventory' && <Inventory />}
      {tab === 'imports' && <Imports />}
      {tab === 'logistics' && <Logistics />}
    </div>
  )
}
