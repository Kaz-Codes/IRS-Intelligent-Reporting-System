import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import {
  ComposableMap, Geographies, Geography, Graticule, Sphere, ZoomableGroup,
} from 'react-simple-maps'
import { geoNaturalEarth1, geoCentroid } from 'd3-geo'
import { feature } from 'topojson-client'
import type { FeatureCollection, Geometry, GeoJsonObject } from 'geojson'
import { Minus, Plus, RotateCcw } from 'lucide-react'
import worldTopo from 'world-atlas/countries-110m.json'
import { useTheme } from '@/theme/ThemeContext'
import { CHART_SEQUENCE } from '@/theme/tokens'

export interface DestinationRow {
  country: string
  shipments: number
  costable: number
  tonnes: number | null
  cost_per_kg: number | null

  cost: number | null
  named_as: { name: string; kind: string; shipments: number }[]
}


const ATLAS_NAME: Record<string, string> = {
  'Côte d’Ivoire': "Côte d'Ivoire",
  'Dominican Republic': 'Dominican Rep.',
}

const NO_SHAPE = new Set(['Guadeloupe', 'Barbados'])


const CENTROIDS: Map<string, [number, number]> = (() => {
  const fc = feature(
    worldTopo as never,
    (worldTopo as never as { objects: { countries: never } }).objects.countries,
  ) as unknown as FeatureCollection<Geometry, { name: string }>
  return new Map(fc.features.map((f) => [f.properties.name, geoCentroid(f)]))
})()


const WATER = { light: '#BCD5E8', dark: '#243846' }
const GRID = { light: '#9CBFD6', dark: '#36536A' }


function mix(from: string, to: string, t: number): string {
  const hex = (h: string, i: number) => parseInt(h.slice(1 + i * 2, 3 + i * 2), 16)
  const ch = (i: number) => Math.round(hex(from, i) + (hex(to, i) - hex(from, i)) * t)
  return `#${[0, 1, 2].map((i) => ch(i).toString(16).padStart(2, '0')).join('')}`
}

const CARDS = 6
const CARD_W = 150
const CARD_H = 92
const PAD = 8
const MAX_ZOOM = 8


const OFFSETS: [number, number][] = (() => {
  const out: [number, number][] = []
  for (const d of [16, 30, 48, 70]) {
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, -1], [0, 1],
      [1, -1], [-1, -1], [1, 1], [-1, 1]]) {
      out.push([dx * (d + CARD_W / 2), dy * (d + CARD_H / 2)])
    }
  }
  return out
})()


function place(pins: { key: string; xy: [number, number] }[], w: number, h: number) {
  const out: { key: string; x: number; y: number }[] = []
  for (const pin of pins) {
    for (const [ox, oy] of OFFSETS) {
      const x = pin.xy[0] + ox
      const y = pin.xy[1] + oy
      if (x - CARD_W / 2 < 0 || x + CARD_W / 2 > w) continue
      if (y - CARD_H / 2 < 0 || y + CARD_H / 2 > h) continue
      const clash = out.some((q) => Math.abs(q.x - x) < CARD_W + PAD
        && Math.abs(q.y - y) < CARD_H + PAD)
      if (!clash) { out.push({ key: pin.key, x, y }); break }
    }
  }
  return out
}

function Table({ row }: { row: DestinationRow }) {
  const note = row.named_as.length
    ? row.named_as.map((n) => `${n.shipments} as the ${n.kind} ${n.name}`).join(', ')
    : null
  return (
    <table className="w-full text-[11px] tabular-nums">
      <tbody>
        <tr>
          <td className="px-2 py-0.5 text-muted">Shipments</td>
          <td className="px-2 py-0.5 text-right font-medium text-ink">{row.shipments}</td>
        </tr>
        <tr>
          <td className="px-2 py-0.5 text-muted">Tonnes</td>
          <td className="px-2 py-0.5 text-right font-medium text-ink">
            {row.tonnes === null ? '—' : row.tonnes.toLocaleString()}</td>
        </tr>
        <tr className="border-t border-line/70">
          <td className="px-2 py-0.5 text-muted">Rs / kg</td>
          <td className="px-2 py-0.5 text-right font-semibold text-ink">
            {row.cost_per_kg === null ? 'not costed' : row.cost_per_kg.toLocaleString()}</td>
        </tr>
        {/* WHAT THE SHEET ACTUALLY WROTE, where it was not the country.
            Rolling a port up into its country is an inference; this is the
            line that admits it rather than hiding it. */}
        {note && (
          <tr>
            <td className="px-2 pb-1 text-[10px] leading-tight text-muted" colSpan={2}>
              {note}
            </td>
          </tr>
        )}
      </tbody>
    </table>
  )
}

function Card({ row, colour }: { row: DestinationRow; colour: string }) {
  return (
    <div className="w-[150px] overflow-hidden rounded-lg border border-line bg-surface/95
                    shadow-md backdrop-blur-[2px]">
      <div className="truncate border-b border-line px-2 py-1 text-xs font-semibold text-ink"
        style={{ borderLeft: `3px solid ${colour}` }} title={row.country}>
        {row.country}
      </div>
      <Table row={row} />
    </div>
  )
}

export function DestinationMap({ rows }: { rows: DestinationRow[] }) {
  const { colors, dark } = useTheme()
  const ref = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)
  const [view, setView] = useState({ coordinates: [0, 0] as [number, number], zoom: 1 })
  const [hover, setHover] = useState<{ row: DestinationRow; x: number; y: number } | null>(null)

  useLayoutEffect(() => { if (ref.current) setWidth(ref.current.clientWidth) }, [])
  useEffect(() => {
    const el = ref.current
    if (!el || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const byCountry = useMemo(() => {
    const m = new Map<string, DestinationRow>()
    for (const r of rows) m.set(ATLAS_NAME[r.country] ?? r.country, r)
    return m
  }, [rows])

  const mapW = Math.max(width, 280)
  const mapH = Math.max(Math.round(mapW * 0.46), 200)

  const projection = useMemo(
    () => geoNaturalEarth1().fitSize([mapW, mapH], { type: 'Sphere' } as never),
    [mapW, mapH],
  )

  if (!rows.length) return null

  const atRest = view.zoom === 1 && view.coordinates[0] === 0 && view.coordinates[1] === 0
  const maxShip = Math.max(...rows.map((r) => r.shipments), 1)
  const tint = (shipments: number) => 0.35 + 0.60 * Math.sqrt(shipments / maxShip)
  const colourOf = (i: number) => CHART_SEQUENCE[i % CHART_SEQUENCE.length]

  const ranked = [...rows]
    .filter((r) => !NO_SHAPE.has(r.country))
    .sort((a, b) => b.shipments - a.shipments)
  const rank = new Map(ranked.slice(0, CARDS).map((r, i) => [r.country, i]))

  const pins = ranked
    .map((row) => {
      const c = CENTROIDS.get(ATLAS_NAME[row.country] ?? row.country)
      return { row, xy: c ? projection(c) : null }
    })
    .filter((p): p is { row: DestinationRow; xy: [number, number] } => p.xy !== null)

  const cards = atRest
    ? place(pins.slice(0, CARDS).map((p) => ({ key: p.row.country, xy: p.xy })), mapW, mapH)
    : []
  const cardAt = new Map(cards.map((c) => [c.key, c]))
  const byName = new Map(rows.map((r) => [r.country, r]))
  const unplaced = rows.filter((r) => NO_SHAPE.has(r.country))
  const shortfall = Math.min(CARDS, pins.length) - cards.length

  return (
    <div ref={ref} className="w-full">
      <div className="relative" style={{ height: mapH }}>
        <ComposableMap projection={projection} width={mapW} height={mapH}
          style={{ width: '100%', height: '100%' }}>
          <ZoomableGroup zoom={view.zoom} center={view.coordinates} maxZoom={MAX_ZOOM}
            onMoveEnd={({ coordinates, zoom }) => setView({
              coordinates: (coordinates ?? [0, 0]) as [number, number],
              zoom: zoom ?? 1,
            })}>
            {/* The sphere is the ocean AND the map's edge — without it
                the countries float on the card with no boundary, which is
                what made the first version look like a diagram rather
                than a map. Inside ZoomableGroup so it pans and zooms with
                the land instead of sliding underneath it. */}
            <Sphere id="destination-map-sphere"
              fill={dark ? WATER.dark : WATER.light}
              stroke={dark ? GRID.dark : GRID.light} strokeWidth={0.6} />
            <Graticule stroke={dark ? GRID.dark : GRID.light} strokeWidth={0.4} />
            <Geographies geography={worldTopo as unknown as GeoJsonObject}>
              {({ geographies }) => geographies.map((geo) => {
                const name = (geo.properties as { name?: string } | null)?.name
                const row = name ? byCountry.get(name) : undefined
                const i = row ? rank.get(row.country) : undefined
                const lit = !!row && hover?.row.country === row.country
                return (
                  <Geography key={geo.rsmKey} geography={geo}
                    onMouseEnter={(e) => row && setHover({ row, x: e.clientX, y: e.clientY })}
                    onMouseMove={(e) => row && setHover({ row, x: e.clientX, y: e.clientY })}
                    onMouseLeave={() => setHover(null)}
                    fill={row
                      ? (lit
                        ? (i === undefined ? CHART_SEQUENCE[0] : colourOf(i))
                        : mix(colors.surface,
                          i === undefined ? CHART_SEQUENCE[0] : colourOf(i),
                          tint(row.shipments)))
                      : colors.surface}
                    stroke={lit ? colors.ink : colors.line}
                    strokeWidth={lit ? 0.9 : 0.4}
                    style={{ outline: 'none', cursor: row ? 'pointer' : 'default' }} />
                )
              })}
            </Geographies>
          </ZoomableGroup>
        </ComposableMap>

        {/* PINS AND CONNECTORS, in un-zoomed projection space, so they are
            drawn only at rest — once the map moves they would mark the
            wrong place. Below the cards in the DOM, so a connector
            disappears under the card it leads to. */}
        {atRest && (
          <svg width={mapW} height={mapH}
            className="pointer-events-none absolute inset-0" aria-hidden="true">
            {pins.map((p) => {
              const i = rank.get(p.row.country)
              const card = cardAt.get(p.row.country)
              const c = i === undefined ? colors.muted : colourOf(i)
              return (
                <g key={p.row.country}>
                  {card && (
                    <line x1={p.xy[0]} y1={p.xy[1]} x2={card.x} y2={card.y}
                      stroke={c} strokeWidth={1.4} />
                  )}
                  <circle cx={p.xy[0]} cy={p.xy[1]} r={i === undefined ? 2.5 : 4.5}
                    fill={c} stroke={colors.surface} strokeWidth={1.2} />
                </g>
              )
            })}
          </svg>
        )}

        {/* THE TABLES, EACH AT ITS OWN LOCATION. */}
        {atRest && cards.map((c) => {
          const row = byName.get(c.key)
          if (!row) return null
          return (
            <div key={c.key} className="absolute"
              style={{ left: c.x - CARD_W / 2, top: c.y - CARD_H / 2 }}>
              <Card row={row} colour={colourOf(rank.get(c.key) ?? 0)} />
            </div>
          )
        })}

        <div className="absolute bottom-2 right-2 flex flex-col gap-1">
          {[
            { icon: Plus, label: 'Zoom in', on: () => setView((v) => ({ ...v, zoom: Math.min(v.zoom * 1.6, MAX_ZOOM) })) },
            { icon: Minus, label: 'Zoom out', on: () => setView((v) => ({ ...v, zoom: Math.max(v.zoom / 1.6, 1) })) },
            { icon: RotateCcw, label: 'Reset view', on: () => setView({ coordinates: [0, 0], zoom: 1 }) },
          ].map(({ icon: Icon, label, on }) => (
            <button key={label} type="button" onClick={on} aria-label={label} title={label}
              className="rounded-md border border-line bg-surface p-1.5 text-muted shadow-sm
                         hover:text-ink focus:outline-none focus:ring-2 focus:ring-brand/30">
              <Icon className="h-3.5 w-3.5" />
            </button>
          ))}
        </div>

        {!atRest && (
          <p className="absolute left-2 top-2 rounded-md border border-line bg-surface/90
                        px-2 py-1 text-[11px] text-muted shadow-sm">
            Labels hidden while zoomed — hover a country, or Reset.
          </p>
        )}
      </div>

      {hover && (
        <div className="pointer-events-none fixed z-50 w-[150px] overflow-hidden rounded-lg
                        border border-line bg-surface shadow-lg"
          style={{
            left: Math.min(hover.x + 14,
              (typeof window === 'undefined' ? 9999 : window.innerWidth) - 166),
            top: hover.y + 14,
          }}>
          <div className="truncate border-b border-line px-2 py-1 text-xs font-semibold text-ink">
            {hover.row.country}
          </div>
          <Table row={hover.row} />
        </div>
      )}

      {/* A DESTINATION WITH NO PERMANENT CARD IS NOT HIDDEN — its pin is on
          the map and hovering gives the same table. Said only when the
          placement actually ran short of room. */}
      {atRest && shortfall > 0 && (
        <p className="mt-3 text-xs text-muted">
          {shortfall} label{shortfall === 1 ? '' : 's'} left off — no room beside
          {shortfall === 1 ? ' its' : ' their'} country at this width. Hover the pin,
          or widen the window.
        </p>
      )}

      {unplaced.length > 0 && (
        <p className="mt-3 text-xs text-muted">
          Not on the map: {unplaced.map((u) => `${u.country} (${u.shipments})`).join(', ')}
          {' '}— the world atlas this is drawn from has no outline for it.
        </p>
      )}
    </div>
  )
}
