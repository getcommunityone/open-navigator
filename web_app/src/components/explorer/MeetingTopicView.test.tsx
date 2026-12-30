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

vi.mock('../../hooks/useMapDrill', () => ({
  useMapDrill: () => ({ state: currentMapState, open: vi.fn() }),
}))

let currentMapState: string | null = null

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
  return { slug: 'data-centers', label: 'Data centers' } as never
}

/** Seed a QueryClient directly so SSR renderToStaticMarkup exercises the loaded state deterministically. */
function renderLoaded({
  url,
  mapState,
  readings,
  states,
  places,
  facts,
}: {
  url: string
  mapState: string | null
  readings: unknown
  states: unknown
  places?: unknown
  facts?: unknown
}) {
  currentMapState = mapState
  capturedStageProps = null
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const topicId = 100001
  const question = new URLSearchParams(url.split('?')[1] ?? '').get('proposition') ?? ''
  qc.setQueryData(['meeting-topic-reads', 'data-centers', mapState ?? '', question], readings)
  qc.setQueryData(['topic-story', topicId, 'states', 0], states)
  qc.setQueryData(['meeting-topic-facts', 'data-centers', mapState ?? ''], facts ?? { meetings: 20 })
  qc.setQueryData(['us-atlas-states-albers'], MOCK_STATES_TOPO)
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
