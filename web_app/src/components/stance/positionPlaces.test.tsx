import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import TopicCountyMap from './TopicCountyMap'
import { mergePositionPlaces, placesHaveSides, speakerPlaces, stateHasRecord, stateSplitOf, unplacedStateSplit, v4HasSides } from './positionPlaces'
import { layerNote, resolveLayer, unplacedSplitNote } from './mapLayer'
import { BOX_COLORS } from '../home/storyColors'
import type { TopicPlaces } from '../../api/topics'
import type { DataCenterPositionPlace, DataCenterPositionsResponse, PositionStateCount } from '../../api/dataCenters'

// Test stand-ins shaped like the API rows, not warehouse figures.
const place = (id: string, over: Partial<TopicPlaces['by_place'][number]> = {}): TopicPlaces['by_place'][number] => ({
  jurisdiction_id: id,
  jurisdiction_name: `County ${id}`,
  jurisdiction_type: 'county',
  geoid: id,
  latitude: null,
  longitude: null,
  meetings: 2,
  lean_meetings: 0,
  speakers_against: 0,
  speakers_for: 0,
  speakers_neutral: 0,
  speakers_question: 0,
  silent_meetings: 0,
  public_against_meetings: 0,
  disagreement_meetings: 0,
  ...over,
})
const pos = (id: string, over: Partial<DataCenterPositionPlace> = {}): DataCenterPositionPlace => ({
  jurisdiction_id: id,
  jurisdiction_name: `County ${id}`,
  speakers_for: 0,
  speakers_against: 0,
  speakers_question: 0,
  speakers_neutral: 0,
  meetings: 1,
  ...over,
})
const st = (code: string, over: Partial<PositionStateCount> = {}): PositionStateCount =>
  ({ state_code: code, speakers_for: 0, speakers_against: 0, speakers_question: 0, speakers_neutral: 0, meetings: 1, ...over }) as PositionStateCount

describe('mergePositionPlaces (#2400)', () => {
  it('fills a place with no sides from the positions row with the same jurisdiction_id', () => {
    const out = mergePositionPlaces([place('01001'), place('01003')], [pos('01001', { speakers_against: 6, speakers_for: 2, speakers_question: 1 })])
    expect(out[0]).toMatchObject({ speakers_against: 6, speakers_for: 2, speakers_question: 1, speakers_neutral: 0 })
    expect(out[1]).toMatchObject({ speakers_against: 0, speakers_for: 0 })
    expect(placesHaveSides(out)).toBe(true)
  })

  it('never mixes speakers into a state a topic reading already coloured (its counts are meetings)', () => {
    const read = [place('01001', { lean_meetings: 1, speakers_against: 1 }), place('01003')]
    expect(mergePositionPlaces(read, [pos('01003', { speakers_for: 9 })])).toEqual(read)
  })

  it('keeps the rows as they are without positions', () => {
    const rows = [place('01001')]
    expect(mergePositionPlaces(rows, undefined)).toEqual(rows)
    expect(mergePositionPlaces(rows, [])).toEqual(rows)
  })
})

describe('speakerPlaces and v4HasSides (#2400)', () => {
  it('recounts every row in speakers and clears the reading\'s meeting counts', () => {
    const v4Rows = [place('01001', { lean_meetings: 3, speakers_for: 2, silent_meetings: 1, publishable: false }), place('01003', { lean_meetings: 1 })]
    const out = speakerPlaces(v4Rows, [pos('01003', { speakers_against: 6 })])
    expect(out[0]).toMatchObject({ lean_meetings: 0, silent_meetings: 0, speakers_for: 0, speakers_against: 0, publishable: null })
    expect(out[1]).toMatchObject({ lean_meetings: 0, speakers_against: 6 })
  })

  it('sees a v4 side only where a place or county is published with for or against meetings', () => {
    expect(v4HasSides([place('a', { publishable: false, speakers_for: 4 })], [])).toBe(false)
    expect(v4HasSides([place('a', { publishable: true, speakers_against: 1 })], [])).toBe(true)
    const county = { area_level: 'county' as const, area_id: '01001', axis: 'public_presence', meetings_read: 6, meetings_enough_evidence: 6, for_meetings: 4, against_meetings: 0, split_meetings: 0, silent_meetings: 0, publishable: true }
    expect(v4HasSides([], [county])).toBe(true)
    expect(v4HasSides([], [{ ...county, publishable: false }])).toBe(false)
  })
})

describe('the state-wide split when no town can carry it (#2400)', () => {
  it('reads the state row of by_state, and nothing for a state with no side', () => {
    expect(stateSplitOf([st('AL', { speakers_against: 6, speakers_for: 9 })], 'AL')).toEqual({ against: 6, for: 9 })
    expect(stateSplitOf([st('AL', { speakers_question: 3 })], 'AL')).toBeNull()
    expect(stateSplitOf([st('TX', { speakers_for: 1 })], 'AL')).toBeNull()
    expect(stateSplitOf(undefined, 'AL')).toBeNull()
  })

  it('footnotes the split only when no place has a side', () => {
    const split = { against: 6, for: 9 }
    expect(unplacedStateSplit([place('01001')], split)).toEqual(split)
    expect(unplacedStateSplit([place('01001', { speakers_for: 1 })], split)).toBeNull()
    expect(unplacedStateSplit([place('01001')], null)).toBeNull()
  })

  it('shades the counties by meetings, not an empty comments map, and says the split', () => {
    const c = resolveLayer({ requested: null, hasSides: false, hasSites: true, unplacedSides: true })
    expect(c).toEqual({ layer: 'comments', fellBack: false, unplaced: true })
    expect(resolveLayer({ requested: 'comments', hasSides: false, hasSites: true, unplacedSides: true }).layer).toBe('comments')
    // The reader's locations layer is kept.
    expect(resolveLayer({ requested: 'sites', hasSides: false, hasSites: true, unplacedSides: true }).layer).toBe('sites')
    // Coloured towns win.
    expect(resolveLayer({ requested: null, hasSides: true, hasSites: true, unplacedSides: true }).layer).toBe('comments')
    expect(layerNote(c, 'Alabama', { against: 6, for: 9 })).toBe('Across Alabama: 6 against, 9 for; not yet placed on towns.')
    expect(unplacedSplitNote({ against: 0, for: 1200 }, 'Texas')).toBe('Across Texas: 1,200 for; not yet placed on towns.')
  })
})

describe('stateHasRecord: no drill where nothing is there (#2400)', () => {
  it('drills a state with meetings or speakers, never one with neither', () => {
    expect(stateHasRecord(3, null)).toBe(true)
    expect(stateHasRecord(0, { meetings: 0, speakers_for: 2 })).toBe(true)
    expect(stateHasRecord(0, { meetings: 1 })).toBe(true)
    expect(stateHasRecord(0, null)).toBe(false)
    expect(stateHasRecord(undefined, { meetings: 0, speakers_for: 0, speakers_against: 0 })).toBe(false)
  })

  it('does not swallow a click while the counts load', () => {
    expect(stateHasRecord(undefined, null, false)).toBe(true)
  })
})

// Test-only geometry: two Alabama counties as squares in the projected frame. Never served by the app.
const square = (x0: number, y0: number, x1: number, y1: number) => [
  [x0, y0],
  [x1, y0],
  [x1, y1],
  [x0, y1],
  [x0, y0],
]
const topo = {
  type: 'Topology',
  arcs: [square(0, 0, 200, 300), square(210, 0, 410, 300)],
  objects: {
    counties: {
      type: 'GeometryCollection',
      geometries: [
        { type: 'Polygon', id: '01001', arcs: [[0]], properties: { name: 'Autauga' } },
        { type: 'Polygon', id: '01003', arcs: [[1]], properties: { name: 'Baldwin' } },
      ],
    },
  },
}

function render(byPlace: TopicPlaces['by_place'], positions: Partial<DataCenterPositionsResponse>, chrome: boolean, extra: Partial<TopicPlaces> = {}) {
  const qc = new QueryClient()
  qc.setQueryData(['us-atlas-counties-albers'], topo)
  qc.setQueryData(['topic-story', 99, 'places', 'AL', 'public', ''], {
    topic_id: 99,
    state_code: 'AL',
    total_meetings: 4,
    unplaced_meetings: 0,
    available: true,
    by_place: byPlace,
    ...extra,
  } satisfies TopicPlaces)
  qc.setQueryData(['data-centers', 'site-points', 'AL'], [])
  qc.setQueryData(['data-centers', 'positions', 'by-place', 'AL'], { available: true, by_state: [], by_place: [], ...positions })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <TopicCountyMap
          topicId={99}
          topicSlug="data-centers"
          stateCode="AL"
          scopeLabel="Alabama"
          subject="data centers"
          onPickState={() => {}}
          chrome={chrome}
          compareControl={<span data-testid="compare-menu" />}
          fallback={<p data-testid="outline">outline</p>}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('TopicCountyMap on a drilled data-centers state (#2400)', () => {
  const national = { by_state: [st('AL', { speakers_against: 6, speakers_for: 9, meetings: 3 })] }

  it('colours counties from by_place, with no fallback note', () => {
    const html = render([place('01001'), place('01003')], { ...national, by_place: [pos('01001', { speakers_against: 6 }), pos('01003', { speakers_for: 9 })] }, false)
    expect(html).not.toContain('data-testid="outline"')
    // The counties' dots take the side colours, from the same counts as the national map.
    expect(html).toContain(`fill="${BOX_COLORS.against}"`)
    expect(html).toContain(`fill="${BOX_COLORS.for}"`)
    expect(html).not.toContain('not yet placed on towns')
    expect(html).not.toContain('No public comments took a side here yet')
  })

  it('says the state-wide split on the home map (chrome off) when no town can carry it', () => {
    const html = render([place('01001'), place('01003')], national, false)
    expect(html).toContain('Across Alabama: 6 against, 9 for; not yet placed on towns.')
    expect(html).toContain('data-layer-note="comments"')
    // One layer at a time (#2233): meetings shade, not side colours (#2916).
    expect(html).not.toContain(`fill="${BOX_COLORS.against}"`)
    expect(html).not.toContain(`fill="${BOX_COLORS.for}"`)
  })

  it('says it with the side panel too (chrome on)', () => {
    const html = render([place('01001'), place('01003')], national, true)
    expect(html).toContain('Across Alabama: 6 against, 9 for; not yet placed on towns.')
  })

  it('keeps the plain fallback note where the state has no side at all', () => {
    const html = render([place('01001')], { by_state: [st('AL', { meetings: 2 })] }, false)
    expect(html).not.toContain('not yet placed on towns')
  })

  it('draws speakers on a v4 state whose readings colour nothing, without the v4 menu', () => {
    const rows = [place('01001', { lean_meetings: 2, publishable: false }), place('01003', { lean_meetings: 1, publishable: false })]
    const html = render(rows, { ...national, by_place: [pos('01001', { speakers_against: 6 }), pos('01003', { speakers_for: 9 })] }, false, { reading: 'v4', by_county: [] })
    expect(html).toContain(`fill="${BOX_COLORS.against}"`)
    expect(html).toContain(`fill="${BOX_COLORS.for}"`)
    expect(html).not.toContain('data-testid="compare-menu"')
  })

  it('keeps the v4 reading where it colours a county', () => {
    const rows = [place('01001', { lean_meetings: 6, speakers_for: 5, publishable: true })]
    const html = render(rows, { ...national, by_place: [pos('01001', { speakers_against: 6 })] }, false, { reading: 'v4', by_county: [] })
    expect(html).toContain('data-testid="compare-menu"')
    expect(html).not.toContain('not yet placed on towns')
  })

  it('says the split on a v4 state where neither the readings nor the speakers can be placed', () => {
    const html = render([place('01001', { lean_meetings: 1, publishable: false })], national, false, { reading: 'v4', by_county: [] })
    expect(html).toContain('Across Alabama: 6 against, 9 for; not yet placed on towns.')
  })
})
