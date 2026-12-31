// @vitest-environment node
// #5383: when a side measure ("spoke for", "spoke against", "spoke both ways") has 0% in every qualifying area,
// the explorer map shades by the came-up share of recorded meetings while keeping real zero side counts.
import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { renderToStaticMarkup } from 'react-dom/server'
import { COUNTIES_ALBERS_TOPO } from '../../lib/dotMatrix'

type StageProps = {
  view: string
  stateDisplayById: Record<string, number | null>
  countyDisplayByGeoid: Record<string, number | null>
  stateChoroExtent: { min: number; max: number }
  countyChoroExtent: { min: number; max: number }
  pinnedCountyGeoid: string | null
  onPickCounty: (c: { geoid: string }) => void
  onPickState: (fips: string) => void
  onResetToNation: () => void
}

let capturedStageProps: StageProps | null = null

vi.mock('../CensusDrilldownStage', () => ({
  default: (props: StageProps) => {
    capturedStageProps = props
    return <div data-testid="mock-stage" />
  },
}))

vi.mock('./MeetingTrend', () => ({
  default: () => <div data-testid="mock-trend" />,
  useMeetingYears: () => ({ years: [], isLoading: false, isError: false }),
}))

vi.mock('./TopPlaces', () => ({
  default: () => <div data-testid="mock-top-places" />,
}))

// The reader's own town (#5791) has its own test; this map has no reader.
let home: { state: string; county: string; city: string } | null = null
vi.mock('../../hooks/useMyTowns', () => ({
  useOwnTowns: () => ({ towns: [], pending: false, failed: false }),
  useReaderPlace: () => ({ place: home, pending: false }),
}))

const openState = vi.fn()
const openCounty = vi.fn()
vi.mock('../../hooks/useMapDrill', () => ({
  useMapDrill: () => ({ state: currentMapState, open: openState }),
  useMapCounty: () => ({ county: currentCounty, open: openCounty }),
}))

let currentMapState: string | null = null
let currentCounty: string | null = null

// Minimal pre-projected Albers TopoJSON covering two Alabama counties around Birmingham & Montgomery.
// Projection math: albersPoint(-86.8, 33.5) and albersPoint(-86.3, 32.4) fall comfortably inside these boxes.
const MOCK_STATES_TOPO = {
  type: 'Topology',
  objects: {
    states: {
      type: 'GeometryCollection',
      geometries: [
        { type: 'Polygon', id: '01', properties: { name: 'Alabama' }, arcs: [[0]] },
        { type: 'Polygon', id: '13', properties: { name: 'Georgia' }, arcs: [[1]] },
      ],
    },
  },
  arcs: [
    [[0, 0], [500, 0], [500, 500], [0, 500], [0, 0]],
    [[500, 0], [900, 0], [900, 500], [500, 500], [500, 0]],
  ],
}

const MOCK_COUNTIES_TOPO = {
  type: 'Topology',
  objects: {
    counties: {
      type: 'GeometryCollection',
      geometries: [
        { type: 'Polygon', id: '01073', properties: { name: 'Jefferson' }, arcs: [[0]] },
        { type: 'Polygon', id: '01101', properties: { name: 'Montgomery' }, arcs: [[1]] },
      ],
    },
  },
  arcs: [
    [[0, 0], [975, 0], [975, 380], [0, 380], [0, 0]],
    [[0, 380], [975, 380], [975, 610], [0, 610], [0, 380]],
  ],
}

import MeetingTopicView from './MeetingTopicView'
import { albersPoint } from '../../lib/dotMatrix'

function mockTopic() {
  return { slug: 'data-centers', label: 'Data centers', subject: 'a data center', mentioned: 'data centers' } as never
}

/** Seed a QueryClient directly so SSR renderToStaticMarkup exercises the loaded state deterministically. */
function renderLoaded({
  url,
  mapState,
  readings,
  states,
  places,
  facts,
  county = null,
  counted,
}: {
  url: string
  mapState: string | null
  readings: unknown
  states: unknown
  places?: unknown
  facts?: unknown
  county?: string | null
  /** The list under the map: the governments it is asked for ('' for all) and the total it answers. */
  counted?: { ids: string; total: number }
}) {
  currentMapState = mapState
  currentCounty = county
  capturedStageProps = null
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const topicId = 100001
  const question = new URLSearchParams(url.split('?')[1] ?? '').get('proposition') ?? ''
  qc.setQueryData(['meeting-topic-reads', 'data-centers', mapState ?? '', question], readings)
  qc.setQueryData(['topic-story', topicId, 'states', 0], states)
  qc.setQueryData(['meeting-topic-facts', 'data-centers', mapState ?? ''], facts ?? { meetings: 20 })
  qc.setQueryData(['us-atlas-states-albers'], MOCK_STATES_TOPO)
  if (counted) {
    const items = [{ video_id: 'abcdefghijk', title: 'City Council Meeting', date: '2026-12-03', jurisdiction_name: 'Testville', state_code: 'AL' }]
    qc.setQueryData(['counted-meetings', 'data-centers', mapState ?? '', counted.ids], { pages: [{ available: true, topic_id: topicId, state_code: mapState, total: counted.total, items }], pageParams: [0] })
  }
  if (mapState) {
    qc.setQueryData(['us-atlas-counties-albers'], MOCK_COUNTIES_TOPO)
    qc.setQueryData(['topic-story', topicId, 'places', mapState, 'public', ''], places)
  }

  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>
        <Routes>
          <Route path="/data-explorer/map/:scope/:metric" element={<MeetingTopicView topic={mockTopic()} />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('MeetingTopicView zero-sides fallback (#5383)', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: string) => ({
        json: async () => (String(input) === COUNTIES_ALBERS_TOPO ? MOCK_COUNTIES_TOPO : MOCK_STATES_TOPO),
      })),
    )
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shades drilled counties by came-up share when every qualifying county has 0% on the selected side', () => {
    const p1 = albersPoint(-86.8, 33.5)
    const p2 = albersPoint(-86.3, 32.4)
    expect(p1).not.toBeNull()
    expect(p2).not.toBeNull()

    const html = renderLoaded({
      url: '/data-explorer/map/meetings/data-centers?map_state=AL&proposition=dc-tax&show=against',
      mapState: 'AL',
      readings: {
        topic_id: 100001,
        question_label: 'Offer tax incentives',
        totals: { meetings_read: 16, public_for: 2, public_against: 0, public_both: 0, votes_passed: 0, votes_failed: 0 },
        areas: [
          { area_id: '01073', name: 'Jefferson County', meetings_read: 8, public_for: 1, public_against: 0, public_both: 0, quotes: [] },
          { area_id: '01101', name: 'Montgomery County', meetings_read: 8, public_for: 1, public_against: 0, public_both: 0, quotes: [] },
        ],
      },
      states: { states: [] },
      places: {
        recorded_places: [
          { jurisdiction_id: 'j1', jurisdiction_name: 'Birmingham', state_code: 'AL', latitude: 33.5, longitude: -86.8, meetings: 10, recorded_meetings: 40 },
          { jurisdiction_id: 'j2', jurisdiction_name: 'Montgomery', state_code: 'AL', latitude: 32.4, longitude: -86.3, meetings: 20, recorded_meetings: 40 },
        ],
      },
    })

    // Depending on exact projection y coordinate vs split at y=380, at least verify the county shares are non-zero came-up shares.
    const countyValues = Object.values(capturedStageProps?.countyDisplayByGeoid ?? {}).filter((v): v is number => v != null)
    expect(countyValues.length).toBeGreaterThan(0)
    expect(countyValues.some((v) => v > 0)).toBe(true)
    expect(capturedStageProps?.countyChoroExtent.max).toBeGreaterThan(0)

    expect(html).toContain('Offer tax incentives? No public speaker spoke against in the meetings we’ve read')
    expect(html).not.toContain('most often in')
    expect(html).not.toContain('0.0% to 0.0%')
    expect(html).toContain('of recorded meetings')
    // Real zero side count stays 0 in MeetingFigures.
    expect(html).toMatch(/data-measure="against"[^>]*><span[^>]*>0<\/span><span[^>]*>spoke against<\/span>/)
  })

  it('shades states by came-up share nationally when every qualifying state has 0% spoke for', () => {
    const html = renderLoaded({
      url: '/data-explorer/map/meetings/data-centers?show=for',
      mapState: null,
      readings: {
        topic_id: 100001,
        question_label: null,
        totals: { meetings_read: 15, public_for: 0, public_against: 4, public_both: 0, votes_passed: 0, votes_failed: 0 },
        areas: [
          { area_id: 'AL', name: 'Alabama', meetings_read: 8, public_for: 0, public_against: 2, public_both: 0, quotes: [] },
          { area_id: 'GA', name: 'Georgia', meetings_read: 7, public_for: 0, public_against: 2, public_both: 0, quotes: [] },
        ],
      },
      states: {
        states: [
          { state_code: 'AL', state: 'Alabama', meetings: 10, recorded_meetings: 100 },
          { state_code: 'GA', state: 'Georgia', meetings: 30, recorded_meetings: 100 },
        ],
      },
    })

    expect(capturedStageProps?.stateDisplayById).toEqual({ '01': 10, '13': 30 })
    expect(capturedStageProps?.stateChoroExtent).toEqual({ min: 10, max: 30 })
    expect(html).toContain('Data centers: no public speaker spoke for in the meetings we’ve read')
    expect(html).not.toContain('most often in')
    expect(html).not.toContain('0.0% to 0.0%')
    // The key runs over the came-up shares it shades by, and says what they are a share of (#5538).
    expect(html).toMatch(/data-testid="census-legend"[\s\S]*<span>10%<\/span>[\s\S]*<span>30%<\/span>[\s\S]*Darker is a larger share of recorded meetings\./)
    expect(html).toMatch(/data-measure="for"[^>]*><span[^>]*>0<\/span><span[^>]*>spoke for<\/span>/)
  })

  it('keeps normal side shading and highest title when at least one area is above zero', () => {
    const html = renderLoaded({
      url: '/data-explorer/map/meetings/data-centers?show=against',
      mapState: null,
      readings: {
        topic_id: 100001,
        question_label: null,
        totals: { meetings_read: 20, public_for: 2, public_against: 5, public_both: 0, votes_passed: 0, votes_failed: 0 },
        areas: [
          { area_id: 'AL', name: 'Alabama', meetings_read: 10, public_for: 1, public_against: 5, public_both: 0, quotes: [] },
          { area_id: 'GA', name: 'Georgia', meetings_read: 10, public_for: 1, public_against: 0, public_both: 0, quotes: [] },
        ],
      },
      states: {
        states: [
          { state_code: 'AL', state: 'Alabama', meetings: 10, recorded_meetings: 100 },
          { state_code: 'GA', state: 'Georgia', meetings: 30, recorded_meetings: 100 },
        ],
      },
    })

    expect(capturedStageProps?.stateDisplayById).toEqual({ '01': 50, '13': 0 })
    expect(capturedStageProps?.stateChoroExtent).toEqual({ min: 0, max: 50 })
    expect(html).toContain('Data centers: the public spoke against most often in Alabama, 50% of the meetings we’ve read')
    expect(html).not.toContain('o public speaker spoke against')
    expect(html).toContain('of meetings read')
  })
})

/** The page's words, without tags. */
const plain = (html: string) => html.split(/<[^>]*>/).join(' ').replace(/\s+/g, ' ')
const NO_READS = { topic_id: 100001, question_label: null, totals: { meetings_read: 0, public_for: 0, public_against: 0, public_both: 0, votes_passed: 0, votes_failed: 0 }, areas: [] }
// Test stand-ins, not real figures.
const PLACES = {
  recorded_places: [
    { jurisdiction_id: 'testville_1', jurisdiction_type: 'city', geoid: null, county_geoid: '01073', latitude: null, longitude: null, meetings: 10, recorded_meetings: 40 },
    { jurisdiction_id: 'testville_2', jurisdiction_type: 'county', geoid: '01073', county_geoid: '01073', latitude: null, longitude: null, meetings: 2, recorded_meetings: 20 },
    { jurisdiction_id: 'otherton_1', jurisdiction_type: 'city', geoid: null, county_geoid: '01101', latitude: null, longitude: null, meetings: 1, recorded_meetings: 40 },
  ],
  by_place: [],
}
const STATES = {
  states: [
    { state_code: 'AL', state: 'Alabama', meetings: 13, recorded_meetings: 100 },
    { state_code: 'GA', state: 'Georgia', meetings: 30, recorded_meetings: 100 },
  ],
}
const base = '/data-explorer/map/meetings/data-centers'
const mentionedIt = (html: string) => /data-measure="came_up"[^>]*><span[^>]*>([^<]*)<\/span>/.exec(html)![1]
const listHeading = (html: string) => /Meetings that mentioned data centers in ([^:<]+?)(?:: ([\d,]+))?</.exec(html.split('<!-- -->').join(''))!

describe('the map, its panel and the list under it speak for the same area (#5597)', () => {
  it.each([
    ['the nation', { mapState: null, county: null, facts: { meetings: 9358 }, counted: { ids: '', total: 9358 } }, 'the United States', '9,358', 'United States', 'come up most in Georgia meetings: 30%'],
    ['a state', { mapState: 'AL', county: null, facts: { meetings: 91 }, counted: { ids: '', total: 91 } }, 'Alabama', '91', 'Alabama', 'by county in Alabama, all time.'],
    ['a county', { mapState: 'AL', county: '01073', facts: { meetings: 91 }, counted: { ids: 'testville_1,testville_2', total: 12 } }, 'Jefferson County, Alabama', '12', 'Jefferson County, Alabama', 'Data centers come up in 20% of recorded meetings in Jefferson County, Alabama'],
  ] as const)('%s: one name and one number', (_, o, area, number, panel, said) => {
    const html = renderLoaded({ url: base, readings: NO_READS, states: STATES, places: PLACES, ...o })
    const [, listed, count] = listHeading(html)
    expect(listed).toBe(area)
    expect(count).toBe(number)
    expect(mentionedIt(html)).toBe(number)
    expect(html).toMatch(new RegExp(`data-testid="area-panel"><div[^>]*><h2[^>]*>${panel}</h2>`))
    expect(plain(html)).toContain(said)
  })

  it('prints no number over the list when it is not the panel’s', () => {
    const html = renderLoaded({ url: base, mapState: 'AL', county: '01073', readings: NO_READS, states: STATES, places: PLACES, facts: { meetings: 91 }, counted: { ids: 'testville_1,testville_2', total: 18 } })
    expect(mentionedIt(html)).toBe('12')
    expect(listHeading(html)[2]).toBeUndefined()
  })
})

describe('the reader\'s own county (#5858)', () => {
  const draw = (own: typeof home, o: { mapState: string | null; county?: string | null }) => {
    home = own
    try {
      return renderLoaded({ url: base, readings: NO_READS, states: STATES, places: PLACES, facts: { meetings: 91 }, ...o })
    } finally {
      home = null
    }
  }
  const jefferson = { state: 'AL', county: 'Jefferson County', city: 'Birmingham' }

  it('is outlined and named in the key and the dark bar, while the map still speaks for the state', () => {
    const html = draw(jefferson, { mapState: 'AL' })
    expect(capturedStageProps!.pinnedCountyGeoid).toBe('01073')
    expect(plain(html)).toContain('Jefferson County, your county')
    expect(plain(html)).toMatch(/Your county\s*Jefferson County\s*: came up in 12 of 60 recorded meetings/)
    expect(plain(html)).toContain('by county in Alabama, all time.')
  })

  it.each([
    ['no saved town', null, { mapState: 'AL' }],
    ['another state', { state: 'GA', county: 'Jefferson County', city: 'Louisville' }, { mapState: 'AL' }],
    ['a county the map does not draw', { ...jefferson, county: 'Testville County' }, { mapState: 'AL' }],
    ['a town saved without its county', { ...jefferson, county: '' }, { mapState: 'AL' }],
    ['the whole country', jefferson, { mapState: null }],
    ['another county open', jefferson, { mapState: 'AL', county: '01101' }],
  ] as [string, typeof home, { mapState: string | null; county?: string }][])('is not marked with %s', (_, own, o) => {
    const html = draw(own, o)
    expect(plain(html).toLowerCase()).not.toContain('your county')
    expect(capturedStageProps!.pinnedCountyGeoid ?? null).toBe(o.county ?? null)
  })
})

describe('opening a county (#5597)', () => {
  beforeEach(() => {
    openState.mockClear()
    openCounty.mockClear()
  })

  it('outlines it, picks it in the County picker, gives its share and offers the way back', () => {
    const html = renderLoaded({ url: `${base}?map_state=AL&county=01073`, mapState: 'AL', county: '01073', readings: NO_READS, states: STATES, places: PLACES })
    expect(capturedStageProps?.pinnedCountyGeoid).toBe('01073')
    expect(html).toMatch(/<option value="01073" selected="">Jefferson County<\/option>/)
    expect(plain(html)).toContain('20% #1 of 1 counties')
    expect(plain(html)).toContain('12 of 60 recorded meetings')
    expect(html).toContain('>Show all of Alabama</button>')
    // The key names the outline.
    expect(html).toContain('the county that is open')
  })

  it('says when there is too little on record to compare', () => {
    const html = renderLoaded({ url: `${base}?map_state=AL&county=01101`, mapState: 'AL', county: '01101', readings: NO_READS, states: STATES, places: PLACES })
    expect(plain(html)).toContain('Data centers: too few recorded meetings in Montgomery County, Alabama to compare')
    expect(plain(html)).toContain('Too little on record to compare Came up in 1 of 40 recorded meetings')
  })

  it('never says "0 of 0" for a county with no meeting on record', () => {
    const elsewhere = { ...PLACES, recorded_places: PLACES.recorded_places.slice(2) }
    const html = renderLoaded({ url: `${base}?map_state=AL&county=01073`, mapState: 'AL', county: '01073', readings: NO_READS, states: STATES, places: elsewhere })
    expect(plain(html)).toContain('Jefferson County: we hold no recorded meetings here')
    expect(plain(html)).not.toContain('0 of 0')
  })

  it('is one press on the map, and pressing outside goes one step back', () => {
    renderLoaded({ url: `${base}?map_state=AL`, mapState: 'AL', readings: NO_READS, states: STATES, places: PLACES })
    capturedStageProps!.onPickCounty({ geoid: '01101' })
    expect(openCounty).toHaveBeenLastCalledWith('01101')
    capturedStageProps!.onResetToNation()
    expect(openState).toHaveBeenLastCalledWith(null)
    renderLoaded({ url: `${base}?map_state=AL&county=01073`, mapState: 'AL', county: '01073', readings: NO_READS, states: STATES, places: PLACES })
    capturedStageProps!.onResetToNation()
    expect(openCounty).toHaveBeenLastCalledWith(null)
  })

  it('shows the state when the address names a county the state doesn’t have', () => {
    const html = renderLoaded({ url: `${base}?map_state=AL&county=01999`, mapState: 'AL', county: '01999', readings: NO_READS, states: STATES, places: PLACES })
    expect(capturedStageProps?.pinnedCountyGeoid).toBeNull()
    expect(plain(html)).toContain('Meetings that mentioned data centers in Alabama')
    expect(html).not.toContain('Show all of')
  })
})

describe('the places in order (#5597)', () => {
  const rows = (html: string) => {
    const list = /data-testid="ranked-places"[\s\S]*?<\/ol>/.exec(html)![0]
    return [...list.matchAll(/<button[^>]*>([\s\S]*?)<\/button>/g)].map((m) => plain(m[1]!).trim())
  }

  it('lists the states by the shares the map is coloured with, highest first', () => {
    const html = renderLoaded({ url: base, mapState: null, readings: NO_READS, states: STATES })
    expect(html).toContain('States, highest first')
    expect(rows(html)).toEqual(['Georgia 30%', 'Alabama 13%'])
    expect(capturedStageProps?.stateDisplayById).toEqual({ '01': 13, '13': 30 })
  })

  it('leaves out a county with too little on record, and says how many', () => {
    const html = renderLoaded({ url: `${base}?map_state=AL`, mapState: 'AL', readings: NO_READS, states: STATES, places: PLACES })
    expect(html).toContain('Alabama counties, highest first')
    expect(rows(html)).toEqual(['Jefferson County 20%'])
    expect(plain(html)).toContain('1 of 2 counties left out: fewer than 20 recorded meetings, or fewer than 3 that mentioned data centers.')
  })

  it('never orders places by who spoke for or against', () => {
    const areas = ['AL', 'GA'].map((area_id, i) => ({ area_id, name: STATES.states[i]!.state, meetings_read: 10, public_for: 0, public_against: 5 - i, public_both: 0, quotes: [] }))
    const html = renderLoaded({ url: `${base}?show=against`, mapState: null, readings: { ...NO_READS, areas }, states: STATES })
    expect(html).not.toContain('data-testid="ranked-places"')
    expect(plain(html)).toContain('They are ordered only by how often the topic came up.')
  })
})

describe('the panel while a figure is on its way', () => {
  it('shows a bar, never "too little on record"', () => {
    const html = renderLoaded({ url: `${base}?map_state=AL`, mapState: 'AL', readings: NO_READS, states: undefined, places: PLACES })
    const panel = /data-testid="area-panel"[\s\S]*?<\/h2>[\s\S]*?Showing/.exec(html)![0]
    expect(panel).toContain('data-loading')
    expect(panel).not.toContain('Too little on record')
  })
})
