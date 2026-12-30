// @vitest-environment node
// #5631: the places a topic is about are cluster pins, never shaded states, and the title, circles, list and pins agree.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { HOUSE_THEME } from '../../utils/houseTheme'
import { POINT_LAYERS, groupZoom, type PointGroup, type PointLayer, type PointState } from '../stance/pointLayers'
import { fitFrame } from '../home/shapeMeasure'
import { DATA_CENTER_SITE_POINTS_KEY } from '../stance/sitePointsQuery'
import type { MapSite } from '../stance/siteMarkers'
import { albersPoint, toFeats } from '../../lib/dotMatrix'
import MeetingTopicsGroup from './MeetingTopicsGroup'
import PlacesMapView from './PlacesMapView'
import { bubbleUnit } from './PlacesPinsMap'
import { placesMapOf } from './placesMaps'

const box = (x0: number, y0: number, x1: number, y1: number) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]
const topo = (name: string, shapes: Record<string, number[][]>) => ({
  type: 'Topology',
  objects: { [name]: { type: 'GeometryCollection', geometries: Object.keys(shapes).map((id, i) => ({ type: 'Polygon', id, properties: { name: id }, arcs: [[i]] })) } },
  arcs: Object.values(shapes),
})
// Alabama and Georgia as boxes round where the projection puts them.
const [ax, ay] = albersPoint(-86.8, 32.8)!
const [gx, gy] = albersPoint(-83.4, 32.8)!
const STATES = topo('states', { '01': box(ax - 25, ay - 45, ax + 25, ay + 45), '13': box(gx - 28, gy - 45, gx + 28, gy + 45) })
const COUNTIES = topo('counties', { '01073': box(ax - 25, ay - 45, ax + 25, ay), '01101': box(ax - 25, ay, ax + 25, ay + 45), '13121': box(gx - 28, gy - 45, gx + 28, gy + 45) })

const site = (id: string, stateCode: string | null, longitude: number, latitude: number, status = 'planned') =>
  ({ id, name: `Site ${id}`, operator: null, status, city: null, stateCode, longitude, latitude, sourceName: 'Test list' }) as unknown as MapSite
const SITES = [
  site('a', 'AL', -86.8, 33.5, 'operating'),
  site('b', 'AL', -86.81, 33.51),
  site('c', 'AL', -86.3, 31.6),
  site('d', 'GA', -83.4, 33),
  site('e', 'PR', -66.1, 18.4),
]

function draw(search: string, seed: (qc: QueryClient) => void) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['us-atlas-states-albers'], STATES)
  qc.setQueryData(['us-atlas-counties-albers'], COUNTIES)
  seed(qc)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/data-explorer/map/us/2024/population?${search}`]}>
        <PlacesMapView places={placesMapOf(new URLSearchParams(search))!} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}
const withSites = (qc: QueryClient) => qc.setQueryData([...DATA_CENTER_SITE_POINTS_KEY], { items: SITES })
const title = (html: string) => html.match(/data-chart-title=""[^>]*>([^<]*)/)![1]
const sum = (html: string, attr: string) => [...html.matchAll(new RegExp(`${attr}="(\\d+)"`, 'g'))].reduce((a, m) => a + Number(m[1]), 0)

describe('PlacesMapView (#5631)', () => {
  it('draws the country as one numbered circle a state on plain shapes, and says what the circles leave out', () => {
    const html = draw('places=sites', withSites)
    expect(title(html)).toBe('5 data center sites mapped in the United States')
    expect(html).toMatch(/data-site-state="AL" data-site-count="3"/)
    expect(html).toMatch(/data-site-state="GA" data-site-count="1"/)
    // The circles and the line under them add up to the title.
    expect(sum(html, 'data-site-count')).toBe(4)
    expect(html).toContain('1 data center site in the total is not on this map')
    // No state is shaded by its count.
    const fills = [...html.matchAll(/data-state="[A-Z]{2}" fill="([^"]+)"/g)].map((m) => m[1])
    expect(fills).toHaveLength(2)
    expect(new Set(fills)).toEqual(new Set([HOUSE_THEME.neutral]))
    expect(html).not.toContain('census-legend')
    // The list beside the map has the same counts.
    expect(html).toMatch(/Alabama<\/span>.*?>3<\/span>/)
    // The key names both colours drawn.
    expect(html).toMatch(/aria-label="Legend".*data center sites in the state.*>State</)
  })

  it('draws an open state as pins, grouped where they are close, and no other state’s', () => {
    const html = draw('places=sites&map_state=AL', withSites)
    expect(title(html)).toBe('3 data center sites mapped in Alabama')
    const single = [...html.matchAll(/data-site="/g)].length
    expect(single + sum(html, 'data-site-cluster')).toBe(3)
    expect(sum(html, 'data-site-cluster')).toBe(2)
    expect(html).toContain('1 operating, 2 planned.')
    expect(html).toContain('data-places-map="state"')
    expect(html).not.toContain('Site d')
  })

  it('draws the cameras as pins too, the server’s groups adding up to the title', () => {
    const states: PointState[] = [
      { code: 'AL', n: 30, title: 'Alabama: 30 cameras mapped' },
      { code: 'GA', n: 12, title: 'Georgia: 12 cameras mapped' },
    ]
    const groups: PointGroup[] = [
      { kind: 'camera', lat: 33.5, lon: -86.8, count: 29, name: null },
      { kind: 'camera', lat: 31.6, lon: -86.3, count: 1, name: null },
    ]
    const outline = toFeats(STATES, 'states').find((f) => f.id === '01')!
    const zoom = groupZoom(fitFrame(outline.bbox, 983 / 618, 0.06, 40)[2] / 700)
    const seed = (qc: QueryClient) => {
      qc.setQueryData(['point-layer', 'cameras' satisfies PointLayer, 'states'], { available: true, states, line: () => ({ text: '42 cameras.', basis: 'Volunteers map these.' }) })
      qc.setQueryData(['point-layer', 'cameras', 'groups', 'AL', zoom], { available: true, groups })
    }
    const nation = draw('cameras=1', seed)
    expect(title(nation)).toBe('42 license plate reader cameras mapped in the United States')
    expect(sum(nation, 'data-site-count')).toBe(42)
    const state = draw('cameras=1&map_state=AL', seed)
    expect(title(state)).toBe('30 license plate reader cameras mapped in Alabama')
    expect(sum(state, 'data-point-count')).toBe(30)
    for (const html of [nation, state]) expect(html).toContain(POINT_LAYERS.cameras.kinds.camera!.color)
  })

  it('lists what the map shows: the states, then the open state’s own places (#5638)', () => {
    const nation = draw('places=sites', withSites)
    expect(nation).toContain('Data center locations by state')
    expect(nation).not.toContain('data-testid="site-list"')
    const state = draw('places=sites&map_state=AL', withSites)
    expect(state).not.toContain('Data center locations by state')
    const list = state.slice(state.indexOf('data-testid="site-list"'))
    expect(list).toContain('Data center locations in Alabama')
    expect([...list.matchAll(/>Site ([a-e])</g)].map((x) => x[1])).toEqual(['a', 'b', 'c'])
    expect(list).toContain('>operating<')
  })

  it('lists an open state’s cameras by county, with the ones that have no county said apart (#5638)', () => {
    const html = draw('cameras=1&map_state=AL', (qc) => {
      qc.setQueryData(['point-layer', 'cameras', 'states'], { available: true, states: [{ code: 'AL', n: 30, title: '' }], line: () => null })
      qc.setQueryData(['places-map', 'counties', 'cameras', 'AL'], { layer: 'cameras', state_code: 'AL', available: true, total: 30, no_county: 2, counties: [{ county_geoid: '01073', county: 'Jefferson County', places: 21 }, { county_geoid: '01101', county: 'Montgomery County', places: 7 }] })
    })
    expect(html).toContain('in Alabama, by county')
    expect(html).toMatch(/Jefferson County<\/span>.*?>21<\/span>/)
    expect(html).toContain('2 license plate reader cameras more, with no county on record.')
    expect(html).not.toContain('by state')
  })

  it('says so when a state has none, and when the places can’t be read yet', () => {
    expect(title(draw('places=sites&map_state=GA', (qc) => qc.setQueryData([...DATA_CENTER_SITE_POINTS_KEY], { items: SITES.slice(0, 3) })))).toBe('No data center sites are mapped in Georgia')
    expect(draw('places=sites', (qc) => qc.setQueryData([...DATA_CENTER_SITE_POINTS_KEY], { items: [] }))).toContain('Data center locations: not available yet.')
  })

  it('keeps a circle’s number readable on a phone', () => {
    expect(bubbleUnit(700)).toBe(12)
    expect(bubbleUnit(366)).toBe(20)
  })
})

describe('the topic list (#5631)', () => {
  const list = (places: 'sites' | null, topic: string | null) => {
    const qc = new QueryClient()
    qc.setQueryData(['meeting-topic-questions', 'data-centers'], { questions: [{ slug: 'allow', label: 'allow a data center here' }] })
    return renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MeetingTopicsGroup topic={topic} question={null} onPick={() => {}} places={places} onPickPlaces={() => {}} />
      </QueryClientProvider>,
    )
  }

  it('lists a topic’s places first, in a group of their own, apart from what was said in meetings', () => {
    const html = list(null, 'data-centers')
    const at = (s: string) => html.indexOf(s)
    expect(at('Places on the map')).toBeGreaterThan(-1)
    expect(at('Data center locations')).toBeGreaterThan(at('Places on the map'))
    expect(at('Said in meetings')).toBeGreaterThan(at('Data center locations'))
    expect(at('Allow a data center here?')).toBeGreaterThan(at('Said in meetings'))
  })

  it('opens the topic of the places on screen and marks them', () => {
    expect(list('sites', null)).toMatch(/aria-current="true"[^>]*>Data center locations</)
  })
})
