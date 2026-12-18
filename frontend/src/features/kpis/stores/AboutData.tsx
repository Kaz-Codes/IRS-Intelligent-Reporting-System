import { MetricInfo, type MetricHelp } from '@/components/MetricInfo'
import { count, money } from '@/lib/kpiFormat'
import type { KpisStoresResponse } from '@/lib/api/kpisStores'


export function AboutData({ data }: { data: KpisStoresResponse }) {
  const sources = data.data_sources ?? []
  const help: MetricHelp = {
    what: 'The tables behind this page, how many lines each holds for the period and what they are worth.',
    how: data.movement?.windows ?? '',
    notes: [
      ...sources.map((s) => ({
        label: `${s.label} · ${s.table}`,
        text: `${count(s.lines)} lines${s.with_available === undefined ? '' : ` (${count(s.with_available)} with available stock)`}`
          + `${s.value === null || s.value === undefined ? '' : ` · ${money(s.value)}`}. ${s.window ?? ''}`,
      })),
      ...[data.basis?.available, data.basis?.positions, data.basis?.status]
        .filter((t): t is string => !!t)
        .map((text, i) => ({ label: i === 0 ? 'Basis' : '', text })),
    ],
  }
  return <MetricInfo help={help} label="About this data" wide />
}
