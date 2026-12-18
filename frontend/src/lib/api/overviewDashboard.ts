import { apiFetch } from './client'
import type { Coverage, ResolvedPeriod } from '@/components/PeriodFilter'
import type { DataNote } from '@/components/DataNotes'
import type { ReferenceSet } from '@/components/ReferenceList'

export interface OverviewPeriod {
  from: string | null
  to: string
  kind: string
}

export interface ImportsPeriodValue {
  value: number

  consignments: number

  orders: number | null
  in_process: { count: number; value: number }
  arrived: { count: number; value: number }
  basis: string
  undated: { consignments: number; value: number }
}


export interface CountAndValue {
  count: number
  value: number

  value_pct?: number | null
}

interface SectionMeta {

  period: ResolvedPeriod | null
  date_field: string | null

  coverage: Coverage

  data_notes: DataNote[]
}

export interface OverviewImports extends SectionMeta {
  period_value: ImportsPeriodValue

  in_process: CountAndValue & { total: number; quantity: number | null; basis: string }

  arrived: CountAndValue & { lines: number; basis: string }
  cancelled: CountAndValue

  by_status: { status: string; count: number; quantity: number | null; value: number }[]

  delayed: CountAndValue & { basis: number; grace_days: number; delay_pct: number | null }

  shafts_only: boolean
  shafts: { in_process: number; arrived: number; total: number; arrived_pct: number | null }

  references: {
    period_value: ReferenceSet
    in_process: ReferenceSet
    arrived: ReferenceSet
    cancelled: ReferenceSet
    delayed: ReferenceSet
  }
}

export interface OverviewProcurement extends SectionMeta {
  period_value: { value: number; orders: number; quantity: number; basis: string }
  category_split: {
    total: number
    categories_total: number
    split: { category: string; value: number; share_pct: number | null; categories?: number }[]
  }
  delay: { delay_pct: number | null; late_orders: number; basis: number }
  cycle_time: {
    store_to_purchase_days: number | null
    store_to_purchase_basis: number
    po_to_purchase_days: number | null
    po_to_purchase_basis: number
  }

  references: {
    period_value: ReferenceSet
    delay: ReferenceSet
  }
}

export interface OverviewLogistics extends SectionMeta {

  trucking_cost: {
    total: number
  }

  shipments_handled: {
    total: number

    coverage: {
      export_datable: number
      export_total: number
    }
  }

  packed_tonnage: { kilograms: number; tonnes: number; packages: number; basis: number }

  transit_time: { days: number | null; basis: number }

  order_types: {
    export: number
    local: number
    not_stated: number
    total: number
    windowed: boolean
    undated: { export: number; local: number; not_stated: number; total: number }

    all_time: { export: number; local: number; not_stated: number; total: number }
  }
  references: {
    trucking_cost: ReferenceSet
    shipments_handled: ReferenceSet
    export_orders: ReferenceSet
    local_orders: ReferenceSet
  }
}

export interface OverviewStores extends SectionMeta {
  stock_value: { stock_value: number; available_value: number; items: number }

  stock_days: {
    total_days_of_stock: number | null
    window_days: number | null
    effective_days: number | null
    effective_from: string | null
    effective_to: string | null
    basis: string
    total_available_value: number
    by_branch: {
      branch: string

      available_value: number
      consumed_value: number
      days_of_stock: number | null
    }[]
  }

  issuance: { value: number; items: number; lines: number; quantity: number }

  by_factory: {
    columns: { code: string; company_name: string }[]

    standards: Record<string, {
      rule: string
      good_min?: number
      good_max?: number
      bad_below?: number
      bad_above?: number
    }>
    sections: {
      key: string
      label: string
      window: 'period' | 'fixed'
      rows: {
        key: string
        label: string
        unit: 'currency' | 'days' | 'turnover'
        help_key: string
        values: (number | null)[]

        status: (FactoryCellStatus | null)[]

        detail: (string | null)[]
      }[]
    }[]
  }

  dead_stock: {
    items: number
    value: number
    threshold_days: number
    items_pct: number | null
    value_pct: number | null
    history_days: number
    exceeds_history: boolean
  }

  references: {
    stock_value: ReferenceSet
    dead_stock: ReferenceSet
    issuance: ReferenceSet
  }
}


export type FactoryCellStatus = 'good' | 'normal' | 'bad'

export interface DateFieldOption { value: string; label: string }

export interface OverviewDashboardResponse {

  date_field_options: {
    imports: DateFieldOption[]
    purchases: DateFieldOption[]
    logistics: DateFieldOption[]
    stores: DateFieldOption[]
  }
  imports: OverviewImports
  procurement: OverviewProcurement
  logistics: OverviewLogistics
  stores: OverviewStores
}


export interface OverviewDashboardFilters {
  imports_date_from?: string
  imports_date_to?: string

  imports_date_field?: string

  purchases_date_from?: string
  purchases_date_to?: string

  purchases_date_field?: string

  logistics_date_from?: string
  logistics_date_to?: string

  logistics_date_field?: string

  logistics_all_data?: boolean


  stores_date_from?: string
  stores_date_to?: string


  dead_stock_days?: number


  shafts_only?: boolean
}

interface RawResponse {
  status_code: number
  detail: string
  data: OverviewDashboardResponse
}

export async function getOverviewDashboard(
  filters: OverviewDashboardFilters = {},
): Promise<OverviewDashboardResponse> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== '') params.set(key, String(value))
  }
  const qs = params.toString()
  const { data } = await apiFetch<RawResponse>(`/dashboard/overview${qs ? `?${qs}` : ''}`)
  return data
}

export type { Coverage }
