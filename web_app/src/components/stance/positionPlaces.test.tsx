import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import TopicCountyMap from './TopicCountyMap'
import { mergePositionPlaces, placesHaveSides, speakerPlaces, stateHasRecord, stateSplitOf, unplacedStateSplit, v4HasSides } from './positionPlaces'
import { layerNote, resolveLayer, unplacedSplitNote } from './mapLayer'
import { BOX_COLORS } from '../home/storyColors'
import type { TopicPlaces } from '../../api/topics'
import type { DataCenterPositionPlace, DataCenterPositionsResponse, DataCenterUnitReadingsResponse, PositionStateCount, UnitReadingCounts } from '../../api/dataCenters'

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

// #3006: a state with no unit readings, as every state but the ones read so far answers.
const NO_UNIT_READINGS: DataCenterUnitReadingsResponse = { state_code: 'AL', available: false, by_place: [] }

function render(
  byPlace: TopicPlaces['by_place'],
  positions: Partial<DataCenterPositionsResponse>,
  chrome: boolean,
  extra: Partial<TopicPlaces> = {},
  unitReadings: DataCenterUnitReadingsResponse = NO_UNIT_READINGS,
  unitWindow: 'quarter' | 'year' | 'all' = 'quarter',
) {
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
  // #3036: cached per period, as `fetchWidening` returns it. No `?window=` in the link: the past 3 months.
  qc.setQueryData(['topics', 'data-centers', 'unit-readings', 'AL', 'quarter'], { data: unitReadings, requested: 'quarter', window: unitWindow, widened: unitWindow !== 'quarter' })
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

// Test stand-ins shaped like GET /api/data-centers/unit-readings, not warehouse figures.
const noCounts: UnitReadingCounts = {
  discussion_meetings: 0, discussion_meetings_youtube: 0, discussion_meetings_openpublica: 0, meetings_unclear: 0, meetings_with_public_comment: 0,
  public_comments: 0, comments_for: 0, comments_against: 0, comments_question: 0, comments_neutral: 0, comments_unclear: 0, public_questions: 0,
  passages_role_unknown_or_official: 0, summary_comments: 0, summary_for: 0, summary_against: 0, summary_neutral: 0, summary_unclear: 0,
}
const unitPlace = (id: string, over: Partial<UnitReadingCounts>): DataCenterUnitReadingsResponse['by_place'][number] => ({
  ...noCounts, ...over, jurisdiction_id: id, jurisdiction_name: `County ${id}`, jurisdiction_type: 'county', geoid: id, county_geoid: id,
})

describe('TopicCountyMap from the unit readings (#3006)', () => {
  const unit: DataCenterUnitReadingsResponse = {
    state_code: 'AL',
    state: 'Alabama',
    available: true,
    totals: { ...noCounts, discussion_meetings: 5, meetings_unclear: 2, public_comments: 9, comments_against: 6, comments_for: 1, comments_unclear: 2, summary_comments: 3, summary_against: 2 },
    unplaced: { ...noCounts, discussion_meetings: 1 },
    by_place: [
      unitPlace('01001', { discussion_meetings: 3, public_comments: 8, comments_against: 6, comments_unclear: 2 }),
      unitPlace('01003', { discussion_meetings: 1, public_comments: 1, comments_for: 1 }),
    ],
  }
  // The older counts say the opposite, so the test shows which source the map drew.
  const older = { by_state: [st('AL', { speakers_for: 9, meetings: 3 })], by_place: [pos('01001', { speakers_for: 9 })] }

  it('colours the counties from the unit readings, not the older speaker counts', () => {
    const html = render([place('01001'), place('01003')], older, true, {}, unit)
    expect(html).toContain(`fill="${BOX_COLORS.against}"`)
    expect(html).not.toContain('data-testid="outline"')
    expect(html).not.toContain('data-testid="compare-menu"')
    expect(html).not.toContain('not yet placed on towns')
    // No lighter colour is drawn for public comments, so the key doesn't list one.
    expect(html).not.toContain('Lighter: fewer than')
  })

  it('titles the map from the public comments, counting the ones with no clear side in the total', () => {
    const busy: DataCenterUnitReadingsResponse = {
      ...unit,
      totals: { ...noCounts, discussion_meetings: 4, public_comments: 40, comments_against: 30, comments_for: 4, comments_unclear: 6 },
      by_place: [unitPlace('01001', { discussion_meetings: 4, public_comments: 40, comments_against: 30, comments_for: 4, comments_unclear: 6 })],
    }
    const html = render([place('01001')], older, true, {}, busy)
    // #3036: no `?window=` in the link, so the counts are the past 3 months and the title says so.
    expect(html).toContain('The public mostly opposed data centers in the past 3 months: 30 of 40 public comments')
  })

  it('says meetings and public comments as separate counts, with the summary on its own line', () => {
    const html = render([place('01001')], older, true, {}, unit)
    expect(html).toContain('5 meetings where data centers came up in the past 3 months. 9 public comments: 6 against, 1 for, 2 with no clear side.')
    expect(html).toContain('Reported in Open Publica’s AI summary: 3 comments (2 against).')
  })

  it('says what is left out and what is not covered', () => {
    const html = render([place('01001')], older, true, {}, unit)
    expect(html).toContain('2 more meetings in the past 3 months used the words, but we could not confirm they were about data centers')
    // The unplaced meeting is said once, by the map's own note.
    expect(html).toContain('data-unplaced="1"')
    expect(html).toContain('Not covered: industrial development boards, utility boards and state bodies. School board meetings are left out on purpose.')
  })

  it('draws even when the topic places are empty', () => {
    const html = render([], older, true, {}, unit)
    expect(html).not.toContain('data-testid="outline"')
    expect(html).toContain('data-testid="unit-reading-counts"')
  })

  it('keeps the older map for a state with no unit readings', () => {
    const html = render([place('01001')], older, true)
    expect(html).not.toContain('data-testid="unit-reading-notes"')
    expect(html).toContain(`fill="${BOX_COLORS.for}"`)
    // The period switch belongs to the unit readings: the older map counts all time and has none.
    expect(html).not.toContain('data-window-switch')
  })

  it('has one period switch, pressed on the period the map shows (#3036)', () => {
    const html = render([place('01001')], older, true, {}, unit)
    expect(html).toContain('data-window-switch="quarter"')
    expect(html).toMatch(/aria-pressed="true"[^>]*data-window="quarter"/)
    expect(html).toMatch(/aria-pressed="false"[^>]*data-window="year"/)
    expect(html).toContain('Past 3 months')
    expect(html).toContain('Past year')
    expect(html).toContain('All time')
    expect(html).not.toContain('data-testid="unit-reading-widened"')
  })

  it('says so when the past 3 months held nothing and the past year is shown', () => {
    const html = render([place('01001')], older, true, {}, unit, 'year')
    expect(html).toContain('Nothing in the past 3 months — showing the past year.')
    // The switch, the counts and the left-out line all name the period that is drawn, not the one asked for.
    expect(html).toContain('data-window-switch="year"')
    expect(html).toMatch(/aria-pressed="true"[^>]*data-window="year"/)
    expect(html).toContain('5 meetings where data centers came up in the past year.')
    expect(html).not.toContain('in the past 3 months.')
    // The empty period stays on the switch but can't be pressed: pressing it would only widen back.
    expect(html).toMatch(/data-window="quarter"[^>]*disabled=""[^>]*title="Nothing in the past 3 months"/)
    expect(html).not.toMatch(/data-window="all"[^>]*disabled/)
  })

  it('leaves the period unsaid for all time', () => {
    const html = render([place('01001')], older, true, {}, unit, 'all')
    expect(html).toContain('showing all time.')
    expect(html).toContain('5 meetings where data centers came up. 9 public comments')
    expect(html).toContain('2 more meetings used the words')
  })
})
