import { Card, CardContent } from '@/components/ui/card'
import { MetricInfo, type MetricHelp } from '@/components/MetricInfo'
import { ReferenceList } from '@/components/ReferenceList'
import { kpiValue } from '@/lib/kpiFormat'
import type { FactoryCard, KpisStoresResponse, TabKey } from '@/lib/api/kpisStores'
import type { RefPagerFactory } from './StoreKpiCard'

const HELP: Record<'available' | 'stock_days' | 'turnover' | 'purchases' | 'issued', MetricHelp> = {
  available: {
    what: 'The value of stock available today at this factory.',
    how: 'Available value from the stock snapshot. It is a position today and does not follow the period.',
  },
  stock_days: {
    what: 'How many days the available stock would last at the recent rate of issuance.',
    how: 'The same figure as Dashboards, Overview, Stores: available value divided by the daily issuance of items held in stock, over the days of the period that the issuance data covers.',
  },
  turnover: {
    what: 'How many times the stock turns over in a year.',
    how: 'The same figure as Dashboards, Overview, Stores: annualised issuance of items held in stock divided by available value, over the days of the period that the issuance data covers.',
  },
  purchases: {
    what: 'Everything purchased for this factory in the period.',
    how: 'Purchase amounts from the purchases data, by purchase date inside the period, mapped to the factory.',
  },
  issued: {
    what: 'Everything issued by this factory in the period, for all items.',
    how: 'Every issuance line dated inside the period, whether or not the item is held in stock.',
  },
}

function Figure({ label, value, info, list }: {
  label: string
  value: string
  info: MetricHelp
  list?: React.ReactNode
}) {
  return (
    <div className="rounded-lg border border-line bg-canvas-alt px-3 py-2">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs text-muted">{label}</p>
        <span className="flex shrink-0 items-center gap-1.5">
          {list}
          <MetricInfo help={info} label={label} />
        </span>
      </div>
      <p className="text-lg font-semibold tabular-nums text-ink">{value}</p>
    </div>
  )
}

function FactoryCardView({ card, pager }: { card: FactoryCard; pager: RefPagerFactory }) {
  return (
    <Card>
      <CardContent className="flex flex-col gap-3 p-4">
        <div className="flex items-center justify-between gap-2">
          <h4 className="min-w-0 text-sm font-semibold text-ink">{card.name}</h4>
          <span className="shrink-0 rounded bg-canvas-alt px-1.5 py-0.5 text-xs font-semibold text-muted">{card.code}</span>
        </div>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          <Figure label="Available stock value" value={kpiValue('money', card.available)} info={HELP.available} />
          <Figure label="Stock days" value={kpiValue('days', card.stock_days)} info={HELP.stock_days} />
          <Figure label="Stock turnover" value={kpiValue('x', card.turnover)} info={HELP.turnover} />
          <Figure label="Purchases in period" value={kpiValue('money', card.purchases)} info={HELP.purchases}
            list={card.refs.purchases ? (
              <ReferenceList label={`Purchases, ${card.name}`} refs={card.refs.purchases}
                fetchPage={pager('purchases', card.scope)} lazy />
            ) : null} />
          <Figure label="Issued (all items)" value={kpiValue('money', card.issued)} info={HELP.issued}
            list={card.refs.issuance ? (
              <ReferenceList label={`Issuance, ${card.name}`} refs={card.refs.issuance}
                fetchPage={pager('issuance', card.scope)} lazy />
            ) : null} />
        </div>
      </CardContent>
    </Card>
  )
}


export function FactoryCards({ data, tab, pager }: { data: KpisStoresResponse; tab: TabKey; pager: RefPagerFactory }) {
  const codes = tab === 'executive' ? null : data.scopes[tab]?.codes ?? []
  const cards = data.factory_cards.filter((c) => !codes || codes.includes(c.scope))
  return (
    <section aria-label="Factories" className="grid grid-cols-1 gap-4 lg:grid-cols-2 xl:grid-cols-3">
      {cards.map((c) => <FactoryCardView key={c.scope} card={c} pager={pager} />)}
    </section>
  )
}
