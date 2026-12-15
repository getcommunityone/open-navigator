import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import DecisionsMapPage from '../../pages/DecisionsMapPage'
import PlaceClusterMap from '../PlaceClusterMap'
import TrendSection from '../matrix/TrendSection'
import ColumnsSection from '../matrix/ColumnsSection'
import ScatterSection from '../matrix/ScatterSection'
import CompareSection from '../matrix/CompareSection'
import DivergingSection from '../matrix/DivergingSection'
import type { MatrixCtx, Row } from '../matrix/types'
import { FOLIO_THEMES } from '../../utils/folioThemes'

// Tile downloads and map placement belong to the browser check.
vi.mock('leaflet', () => ({ default: {} }))
vi.mock('leaflet.markercluster', () => ({}))
vi.mock('react-leaflet', () => ({ MapContainer: () => <div className="leaflet-container" />, TileLayer: () => null,
  CircleMarker: () => null, Popup: () => null, useMap: vi.fn() }))

function check(view: JSX.Element, selector: string) {
  const client = new QueryClient()
  client.setQueryData(['decisions-map', '', ''], [{ latitude: 34, longitude: -87, primary_theme: null }])
  client.setQueryData(['browse-place-map'], { levels: [{ level: 'city', label: 'Cities', pins: [], count: 0 }] })
  const html = renderToStaticMarkup(
    <MemoryRouter><QueryClientProvider client={client}>{view}</QueryClientProvider></MemoryRouter>,
  )
  const frame = html.split('data-chart-frame')[1]
  expect(frame).toContain(selector)
  expect(frame).toMatch(/data-chart-title[^>]*>[^<]+/)
  const legend = frame?.split('data-chart-legend')[1]?.split(selector)[0] ?? ''
  // Read text runs from React's static output without rewriting markup.
  const key = Array.from(legend.matchAll(/>([^<]+)</g), match => match[1]).join(' ')
  expect(key).toMatch(/[a-z]/i)
  return key
}

it('does not report zero decisions while the request is pending', () => {
  const html = renderToStaticMarkup(
    <MemoryRouter><QueryClientProvider client={new QueryClient()}><DecisionsMapPage /></QueryClientProvider></MemoryRouter>,
  )
  expect(html).toContain('Decisions by policy theme')
})

it('explains unclassified decisions and place cluster colours', () => {
  expect(check(<DecisionsMapPage />, 'leaflet-container')).toContain('No theme recorded')
  expect(check(<PlaceClusterMap />, 'leaflet-container')).toContain('Cities')
})

const rows: Row[] = ['01', '12', '13'].map((fips, i) => ({
  fips, code: ['AL', 'FL', 'GA'][i]!, name: ['Alabama', 'Florida', 'Georgia'][i]!,
  region: 'S', vals: { people: i + 10, homes: i + 3 },
}))
const metrics = ['people', 'homes'].map((slug) => ({ slug, label: slug, format: 'count' }))
const ctx: MatrixCtx = {
  sp: new URLSearchParams(), setQP: vi.fn(), updateQP: vi.fn(), setMany: vi.fn(), reduced: true,
  theme: FOLIO_THEMES[0]!, metrics, countMetrics: metrics, metricSlug: 'people', metricLabel: 'People',
  vintage: '2023', vintages: ['2022', '2023'], rows, rowsByVintage: { '2022': rows, '2023': rows },
  fmt: (_, v) => String(v), labelOf: (slug) => slug, shade: {}, mapHref: '/', minPct: 0, sortKey: '',
  sortRaw: '', sortDir: 'asc', geoNoun: '3 states', stateScope: null, hotFips: null, setHotFips: vi.fn(),
  labelInput: { metricLabel: 'People', base: '2022', yLabel: 'Homes', stateName: null }, goTo: vi.fn(),
}

for (const Section of [TrendSection, ColumnsSection, ScatterSection, CompareSection, DivergingSection]) {
  it(`frames the ${Section.name} plot with its title and key`, () => {
    check(<Section ctx={ctx} />, '<svg viewBox')
  })
}
