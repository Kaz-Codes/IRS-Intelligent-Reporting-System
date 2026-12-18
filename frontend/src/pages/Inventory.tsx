import { useState } from 'react'
import { PageHeader } from '@/components/PageHeader'
import { PeriodFilter, PeriodSummary, EMPTY_PERIOD, type Period } from '@/components/PeriodFilter'
import { useInventoryDashboard } from '@/lib/api/useInventoryDashboard'
import { ItemTable } from '@/features/inventory/ItemTable'
import { StoresSectionBlock } from '@/features/inventory/StoresSectionBlock'
import { WhenNearViewport } from '@/features/inventory/WhenNearViewport'
import {
  BANDS, BAND_META, sectionsIn, type StoresSection,
} from '@/features/inventory/sections'


export function Inventory() {
  const [period, setPeriod] = useState<Period>(EMPTY_PERIOD)

  const { data } = useInventoryDashboard({
    date_from: period.from || undefined,
    date_to: period.to || undefined,
  })

  return (
    <div className="flex flex-col gap-6">
      <PageHeader title="Stores" subtitle="Current stock levels and usage-based reorder risk" module="inventory" />

      {/* Stock is today's position, so the window applies only to what was
          ISSUED (and to the purchases side of the trend charts). Said plainly
          on the control rather than left to be inferred from a tile that moves
          while the ones beside it do not. */}
      <div className="rounded-xl border border-line bg-surface p-4">
        <PeriodFilter period={period} onChange={setPeriod} range={data?.coverage}
          label="Issuance period (stock figures are today's position)" />
        {data && (
          <div className="mt-3">
            <PeriodSummary period={data.period} coverage={data.coverage} onJumpToLatest={setPeriod} />
          </div>
        )}
      </div>

      {/* ============================ THE GROUP ============================ */}
      <StoresSectionBlock period={period} />

      {/* ===================== THE FACTORIES, IN BANDS ===================== */}
      {BANDS.map((band) => (
        <Band key={band} band={band} period={period} />
      ))}

      {/* ========================== THE ITEMS TABLE ========================= */}
      {/* ALL FACTORIES, with its own filters in its own column headers — it is
          not narrowed by any section above it. The category options come from
          the group payload's own list (the categories present in stock), so
          the filter cannot offer a category nothing is stocked under. */}
      <ItemTable
        periodLabel={data?.period.label ?? ''}
        categories={data?.itemCategories ?? []}
        period={{ from: period.from || undefined, to: period.to || undefined }}
      />
    </div>
  )
}


function Band({ band, period }: { band: 'foundry' | 'machine_shop'; period: Period }) {
  const meta = BAND_META[band]
  const sections = sectionsIn(band)

  return (
    <section
      aria-label={meta.title}
      className="flex flex-col gap-6 rounded-xl px-4 py-5 sm:px-5"
      style={{ backgroundColor: meta.tint, borderLeft: `4px solid ${meta.accent}` }}
    >
      <h2 className="font-display text-lg font-bold" style={{ color: meta.accent }}>
        {meta.title}
      </h2>
      {sections.map((s) => (
        <FactorySection key={s.code} section={s} period={period} accent={meta.accent} />
      ))}
    </section>
  )
}

function FactorySection({ section, period, accent }: {
  section: StoresSection
  period: Period
  accent: string
}) {
  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-display text-base font-semibold text-ink">{section.fullName}</h3>
        {/* The code is a chip rather than part of the heading because the codes
            are a known trap — BF is Blueforge, NEN is Northstar — so the full name
            leads and the short form follows it. */}
        <span
          className="rounded-full border px-2 py-0.5 text-xs font-semibold"
          style={{ color: accent, borderColor: accent }}
        >
          {section.shortLabel}
        </span>
      </div>
      {/* THE GROUP LOADS AT ONCE; a factory loads as it is scrolled towards.
          Six sections x three requests, against a browser that opens six
          connections, meant the section at the TOP finished behind five
          nobody had scrolled to. */}
      <WhenNearViewport>
        <StoresSectionBlock section={section} period={period} />
      </WhenNearViewport>
    </div>
  )
}
