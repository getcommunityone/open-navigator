// @vitest-environment node
// Every record here is a test stand-in.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import type { MeetingMap, Moment, ReelsOverview } from '../../../api/reelMap'
import { reelFromClip } from '../../../utils/reels'
import { byState, type MapTab } from '../../../utils/reelMap'
import { NEUTRAL_LINE } from '../../../utils/neutralLine'
import AllTowns from './AllTowns'
import OfficialsTab from './OfficialsTab'
import PlacesTab from './PlacesTab'
import TopicMap from './TopicMap'
import TownsMap, { townsTitle } from './TownsMap'

vi.mock('../../../api/reels', () => ({ fetchReels: vi.fn() }))
vi.mock('../../../api/reelMap', () => ({ fetchMeetingMap: vi.fn(), fetchReelsOverview: vi.fn() }))

const m = (id: string, start: number, over: Partial<Moment> = {}): Moment => ({
  event_decision_id: id, event_meeting_id: 5, video_id: 'abcdefghijk', start_seconds: start, end_seconds: start + 40, headline: `Test item ${id}`,
  jurisdiction_name: 'Testville city', state_code: 'AL', meeting_date: '2026-01-02', theme: 'Parks', officials: [], ...over,
})
const data: MeetingMap = {
  meeting: { event_meeting_id: 5, video_id: 'abcdefghijk', jurisdiction_name: 'Testville city', state_code: 'AL', meeting_date: '2026-01-02' },
  moments: [m('a', 10), m('b', 75, { theme: 'Housing' })],
  roster: [],
  town_meetings: [{ event_meeting_id: 5, meeting_date: '2026-01-02', body_name: 'City Council', moments: 2 }],
}
const overview: ReelsOverview = {
  total: 1200,
  themes: [{ theme: 'Parks', moments: 700 }, { theme: 'Housing', moments: 500 }],
  towns: [{ jurisdiction_name: 'Testville', state_code: 'AL', state: 'Alabama', moments: 1200, meetings: 9, latest_meeting_id: 5, latest_date: '2026-01-02' }],
}
const row = { currentId: 'a', onPlay: () => {} }
const wrap = (node: React.ReactNode, qc = new QueryClient()) => renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider>)
function open(tab: MapTab, answer: MeetingMap | null = data) {
  const qc = new QueryClient()
  qc.setQueryData(['reels', 'meeting-map', 5], answer)
  return wrap(<TopicMap reel={reelFromClip(data.moments[0]!)!} tab={tab} onTab={() => {}} onClose={() => {}} onPlay={() => {}} onChoose={() => {}} />, qc)
}
const towns = (tab: MapTab) => {
  const qc = new QueryClient()
  qc.setQueryData(['reels', 'overview'], overview)
  return wrap(<AllTowns tab={tab} onTown={() => {}} onChoose={() => {}} {...row} />, qc)
}

it('opens on the clip’s own meeting, says which one, and marks the clip the reader was on', () => {
  const html = open('timeline')
  expect(html).toContain('role="dialog"')
  expect(html).toMatch(/<option value="5" selected="">Testville, AL · Jan 2, 2026 · City Council · 2 moments<\/option>/)
  expect(html.match(/The clip you were on/g)).toHaveLength(1)
  expect(html).toContain('2 moments we have as clips')
  expect(html).toContain(NEUTRAL_LINE)
})

it('has a jump button for each moment, except on the timeline, which is that list', () => {
  expect(open('map').match(/aria-label="(0:10|1:15): Test item/g)).toHaveLength(2)
  expect(open('timeline')).not.toContain('Jump to a moment')
})

it('says so when the meeting has no clips', () => {
  expect(open('map', null)).toContain('There are no clips from this meeting.')
})

it('with no address to show, draws the town and says that is all it is, and still lists the moments', () => {
  const html = wrap(<PlacesTab data={{ ...data, meeting: { ...data.meeting, latitude: 33.2, longitude: -87.5 } }} town="Testville" {...row} />)
  expect(html).toContain('This meeting is from Testville')
  expect(html).toContain('The town, not the place of a decision')
  expect(html).toContain('We leave out any that could be a home.')
  expect(html).toContain('Test item b')
  // No point for the town either: no empty map.
  expect(wrap(<PlacesTab data={data} town="Testville" {...row} />)).not.toContain('data-chart-frame')
})

it('frames the street map with a title and a key, and lists an address it can’t place apart', () => {
  const placed = { ...data, moments: [m('a', 10, { place: { label: '1 Test St', latitude: 33.2, longitude: -87.5 } }), m('b', 75, { place: { label: '9 Far Rd' } })] }
  const html = wrap(<PlacesTab data={placed} town="Testville" {...row} />)
  expect(html).toContain('One place in Testville came up in these clips')
  expect(html).toContain('A place named in a clip, numbered as in the list')
  expect(html).toContain('Locations are approximate.')
  expect(html.slice(html.indexOf('Named, but not on the map'))).toContain('9 Far Rd')
})

it('lists officials by office, names a person only when the town’s list has them, and never shows votes', () => {
  const officials = [{ name: 'Ann Test', role: 'Mayor' }, { name: null, role: 'Council member' }]
  const html = wrap(<OfficialsTab data={{ ...data, moments: [m('a', 10, { officials })] }} town="Testville" {...row} />)
  expect(html).toContain('Ann Test')
  expect(html).toContain('aria-label="Decisions that name the office: Council member"')
  expect(html).toContain('only when our list of Testville’s officials has them')
  expect(html).toContain('not how anyone voted')
  expect(html).not.toContain('named in these clips')
})

it('labels the roster as today’s officials, and says so when nothing could be confirmed', () => {
  const roster = [{ name: 'Bo Test', role: 'Councilmember' }]
  const alone = wrap(<OfficialsTab data={{ ...data, roster }} town="Testville" {...row} />)
  expect(alone).toContain('Testville’s officials today')
  expect(alone).toContain('They may not have been at this meeting')
  expect(alone).toContain('couldn’t confirm which officials took part')
  // Offices without a confirmed name come first, then the town's list.
  const both = wrap(<OfficialsTab data={{ ...data, roster, moments: [m('a', 10, { officials: [{ name: null, role: 'Mayor' }] })] }} town="Testville" {...row} />)
  expect(both.indexOf('Officials the record names')).toBeLessThan(both.indexOf('officials today'))
  expect(both).not.toContain('couldn’t confirm')
  expect(wrap(<OfficialsTab data={data} town="Testville" {...row} />)).toContain('we have no list of Testville’s officials yet')
})

it('shows every town’s counts from the overview', () => {
  expect(townsTitle(overview.towns)).toBe('Clips from 1 place in 1 state')
  expect(towns('map')).toContain('1,200 moments · newest Jan 2, 2026')
  expect(towns('officials')).toContain('Choose a place to see the officials')
  const topics = towns('topics')
  expect(topics).toContain('Parks has the most: 700 of 1,200 moments')
  expect(topics).toContain('Press a topic to see its clips.')
  expect(towns('timeline')).toContain('All meetings · 1,200 moments')
})

it('loads on a dark ground: no white panel flashes in the sheet (#5589)', () => {
  const loading = [wrap(<AllTowns tab="map" onTown={() => {}} onChoose={() => {}} {...row} />), towns('map'), towns('timeline'), wrap(<TopicMap reel={reelFromClip(data.moments[0]!)!} tab="topics" onTab={() => {}} onClose={() => {}} onPlay={() => {}} onChoose={() => {}} />)]
  for (const html of loading) {
    const panels = html.match(/<div class="ld-box[^"]*"/g) ?? []
    expect(panels.length).toBeGreaterThan(0)
    for (const panel of panels) expect(panel).toContain('[--ld-surface:#16211f]')
  }
})

it('closes the map with the browser’s Back, and stops the video under it', () => {
  const page = readFileSync(new URL('../../../pages/ReelsPage.tsx', import.meta.url), 'utf8')
  expect(page).toContain("params.get('map')")
  expect(page).toMatch(/if \(mapOpenedHere\.current\) return navigate\(-1\)/)
  expect(page.slice(page.indexOf('const openMap'), page.indexOf('const closeMap'))).toContain('setPlayingIn(null)')
})

it('lets the reader press a state with clips, by mouse or keyboard, and no other (#5589)', () => {
  const square = (x: number) => [[[x, 0], [x + 9, 0], [x + 9, 9], [x, 9], [x, 0]]]
  const qc = new QueryClient()
  qc.setQueryData(['us-atlas-states-albers'], {
    type: 'Topology',
    arcs: [square(0)[0], square(20)[0]],
    objects: { states: { type: 'GeometryCollection', geometries: [{ type: 'Polygon', id: '01', arcs: [[0]], properties: { name: 'Alabama' } }, { type: 'Polygon', id: '48', arcs: [[1]], properties: { name: 'Texas' } }] } },
  })
  const html = (picked: string | null) => wrap(<TownsMap towns={overview.towns} states={byState(overview.towns)} picked={picked} onPick={() => {}} />, qc)
  expect(html(null).match(/<path/g)).toHaveLength(2)
  expect(html(null).match(/role="button"/g)).toHaveLength(1)
  expect(html(null)).toMatch(/<path[^>]*role="button" tabindex="0" aria-pressed="false" aria-label="Alabama, 1,200 moments"/)
  expect(html('AL')).toContain('aria-pressed="true"')
  // The key stays, and names the colour of the state chosen.
  for (const label of ['Has clips', 'None yet']) expect(html(null)).toContain(label)
  expect(html('AL')).toContain('The state listed below')
})
