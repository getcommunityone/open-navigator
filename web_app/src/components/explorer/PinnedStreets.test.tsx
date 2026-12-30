// #5639: the streets around a pinned address. Test-only places: nothing here is served.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { PlacesData } from './usePlacesData'
import type { Spot } from '../stance/spot'
import { placesMapFor } from './placesMaps'
import { pinnedTitle, zipsAround } from './pinned'

// Leaflet needs a browser, so the maps are stand-ins that say which one was asked for.
const drawn: Record<string, unknown>[] = []
vi.mock('react-leaflet', () => ({ MapContainer: () => <i data-map="streets" />, TileLayer: () => null, useMap: () => null, useMapEvents: () => null }))
vi.mock('../stance/clusterMap', () => ({ FitAndFloor: () => null, MAP_LIMITS: {}, US_BOUNDS: null }))
vi.mock('../stance/SpotLayer', () => ({ default: () => null, StreetTiles: () => null }))
vi.mock('../stance/SiteStreetMap', () => ({ default: (p: Record<string, unknown>) => { drawn.push(p); return <i data-map="sites" /> } }))
vi.mock('../stance/PointLayer', () => ({ PointStreet: (p: Record<string, unknown>) => { drawn.push(p); return <i data-map="points" /> }, PointCredit: () => <i data-credit="" /> }))
let data: Partial<PlacesData> = {}
vi.mock('./usePlacesData', async (real) => ({ ...(await real<typeof import('./usePlacesData')>()), usePlacesData: () => ({ isPending: false, isError: false, available: true, sites: [], total: () => 0, basis: () => null, ...data }) }))
const { default: PinnedView } = await import('./PinnedView')

const home: Spot = { lat: 33, lon: -87, zoom: 17, label: '1 Test Lane, Testville, AL 99999', kind: 'address', stateCode: 'AL', countyGeoid: '01125' }
const town: Spot = { ...home, zoom: 13, label: 'Testville, Alabama', kind: 'place', countyGeoid: null }
const site = (id: string, latitude: number) => ({ id, name: id, status: 'operating', latitude, longitude: -87, operator: null, sourceName: 'Test list', license: null, stateCode: 'AL' })
const sites = placesMapFor('data-centers')!
const cameras = placesMapFor('license-plate-readers')!
const draw = (spot: Spot, places: typeof sites | null) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}><PinnedView spot={spot} places={places} onBack={() => {}} /></QueryClientProvider>)
const title = (html: string) => /data-chart-title[^>]*>(.*?)<\//.exec(html)?.[1]?.replace(/<[^>]*>/g, '')

beforeEach(() => {
  data = {}
  drawn.length = 0
})

describe('the title over a pinned address', () => {
  it('gives the distance to the nearest place where we hold them all, and never repeats the address', () => {
    expect(pinnedTitle(home, sites, 2.2, 3)).toBe('The nearest data center site on our map is about 2 miles from the pinned address')
    expect(pinnedTitle(home, cameras, null, 40)).toBe('License plate reader cameras around the pinned address')
    expect(pinnedTitle(home, null, null, null)).toBe('The streets around the pinned address')
    for (const t of [pinnedTitle(home, sites, 1, 1), pinnedTitle(home, sites, null, 0), pinnedTitle(home, cameras, null, 0)]) expect(t).not.toContain('Test Lane')
  })
  it('names a town, whose pin is only its middle, with no distance', () => {
    expect(pinnedTitle(town, sites, 2.2, 3)).toBe('Data center sites around Testville, Alabama')
  })
  it('says none only once we know, and where we looked', () => {
    expect(pinnedTitle(home, sites, null, 0)).toBe('No data center sites are mapped within 100 miles of the pinned address')
    expect(pinnedTitle(home, cameras, null, 0)).toBe('No license plate reader cameras are mapped in Alabama')
    expect(pinnedTitle(home, sites, null, null)).toBe('The streets around the pinned address')
  })
})

describe('the pinned view', () => {
  it('draws the topic’s places around the pin, opened on the pin', () => {
    data = { sites: [site('near', 33.03), site('far', 40)] as never }
    const html = draw(home, sites)
    expect(title(html)).toMatch(/^The nearest data center site on our map is about 2 miles from the pinned address/)
    expect(html).toContain('data-map="sites"')
    expect((drawn[0]!.sites as { id: string }[]).map((s) => s.id)).toEqual(['near'])
    expect(drawn[0]!.focus).toEqual({ lat: 33, lon: -87, zoom: 17 })
    expect(html).toContain('Show it on the map')
  })
  it('asks a grouped layer for the pin’s own state', () => {
    data = { total: (code) => (code === 'AL' ? 5 : 0) }
    expect(draw(home, cameras)).toContain('data-map="points"')
    expect(drawn[0]).toMatchObject({ layer: 'cameras', stateCode: 'AL', focus: { lat: 33, lon: -87, zoom: 17 } })
  })
  it('keeps the streets when there are no places, none loaded, or no topic with places', () => {
    expect(draw(home, cameras)).toContain('data-map="streets"')
    data = { isError: true }
    const failed = draw(home, sites)
    expect(failed).toContain('data-map="streets"')
    expect(failed).toContain('could not be loaded right now')
    expect(draw(town, null)).toContain('data-map="streets"')
  })
  it('has the pin in its key, a way back, both pictures and the outlines we can draw', () => {
    const html = draw(home, null)
    for (const words of ['Pinned address', 'Back to the map', 'Streets', 'Satellite', 'County line', 'ZIP codes', 'Clear pin', 'We don’t keep the address']) expect(html.replace(/&rsquo;/g, '’')).toContain(words)
    expect(draw(town, null)).not.toContain('County line')
    expect(draw(town, null)).not.toContain('keep the address')
  })
  it('ties nobody to a home: no owner, value or tax beside the pin', () => {
    expect(draw(home, sites)).not.toMatch(/owner|parcel|assess|\btax/i)
  })
})

it('outlines the ZIP codes of the county, or those near the pin, never the whole state', () => {
  const box = (id: string, x: number, y: number, r = 0.05) => ({ type: 'Feature', id, properties: {}, geometry: { type: 'Polygon', coordinates: [[[x - r, y - r], [x - r, y + r], [x + r, y + r], [x + r, y - r], [x - r, y - r]]] } }) as GeoJSON.Feature
  const all = [box('99901', -87, 33), box('99902', -87.3, 33), box('99903', -85, 33)]
  expect(zipsAround(all, null, home).map((f) => f.id)).toEqual(['99901', '99902'])
  expect(zipsAround(all, box('01125', -87, 33, 0.2), home).map((f) => f.id)).toEqual(['99901'])
})

describe('one pin on every street map', () => {
  const read = (f: string) => readFileSync(new URL(f, import.meta.url), 'utf8')
  it('comes with the shared base map, so a clustered map can’t leave it out', () => {
    for (const f of ['../stance/AreaBasemap.tsx', '../stance/SiteStreetMap.tsx']) expect(read(f)).toMatch(/<StreetTiles[^>]*\/>\s*<SpotMarks \/>/)
    for (const f of ['Camera', 'Crash', 'Health', 'Station', 'Venue']) {
      const map = read(`../stance/${f}ClusterMap.tsx`)
      expect(map).toContain('<AreaBasemap')
      expect(map).toContain('focus={focus}')
    }
  })
  it('puts the label on the map as text, never as HTML', () => {
    expect(read('../stance/SpotLayer.tsx')).toContain('words.textContent = spot.label')
  })
})
