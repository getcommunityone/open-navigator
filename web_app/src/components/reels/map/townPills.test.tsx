// The Topic map for a reader with towns (#5710): it says whose clips these are, how many and of when, on every tab, and is never
// about the whole country unless the reader asks.
import { expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import type { ReelsOverview, TownCount, TownMap } from '../../../api/reelMap'
import { MAP_TABS, type MapTab } from '../../../utils/reelMap'
import { reelFromClip, type ReelPlace } from '../../../utils/reels'
import TopicMap from './TopicMap'

vi.mock('../../../api/reelMap', () => ({ fetchMeetingMap: vi.fn(), fetchTownMap: vi.fn(), fetchReelsOverview: vi.fn() }))
vi.mock('../../../api/reels', () => ({ REEL_KINDS: ['decision', 'topic'], fetchReels: vi.fn() }))
vi.mock('./StreetMap', () => ({ default: () => null }))

const A: ReelPlace = { id: 'a_0100001', name: 'Atown, AL', town: true }
const B: ReelPlace = { id: 'b_1300002', name: 'Btown, GA', town: true }
const count = (p: ReelPlace, moments: number): TownCount => ({ jurisdiction_id: p.id, jurisdiction_name: p.name!.split(', ')[0]!, state_code: p.name!.split(', ')[1]!, state: 'Test State', moments, meetings: 2, latest_meeting_id: 5, latest_video_id: 'abcdefghijk', latest_date: '2026-12-16' })
const overview = (places: ReelPlace[], total: number, meetings: number): ReelsOverview => ({
  kinds: ['decision', 'topic'], places: places.map((p) => p.id), total, meetings, first_date: '2025-01-27', latest_date: '2026-12-16',
  themes: total > 0 ? [{ theme: 'Parks', moments: total - 1 }] : [], topics: [], towns: total > 0 ? places.map((p) => count(p, total / places.length)) : [],
})
const moment = (id: string, meeting: number): TownMap['moments'][number] => ({
  reel_id: id, kind: 'decision', event_decision_id: id, event_meeting_id: meeting, video_id: 'abcdefghijk', player: 'youtube', start_seconds: 10, end_seconds: 50, headline: `Test item ${id}`,
  jurisdiction_id: A.id, jurisdiction_name: 'Atown', state_code: 'AL', body_name: 'City Council', meeting_date: `2026-12-${10 + meeting}`, theme: 'Parks', officials: [],
})
const townMap: TownMap = { jurisdiction_id: A.id, jurisdiction_name: 'Atown', state_code: 'AL', moments: [moment('x', 6), moment('y', 6), moment('z', 5)], roster: [{ name: 'Ann Test', role: 'Mayor', heard: false }] }

function open(tab: MapTab, own: ReelPlace[], on: { from?: string | null; empty?: boolean } = {}) {
  const qc = new QueryClient()
  const set = (places: ReelPlace[], data: ReelsOverview) => qc.setQueryData(['reels', 'overview', null, null, ...places.map((p) => p.id)], data)
  set([A], overview([A], on.empty ? 0 : 163, on.empty ? 0 : 99))
  set([B], overview([B], 131, 62))
  set([A, B], overview([A, B], 294, 161))
  qc.setQueryData(['reels', 'overview'], overview([], 24_482, 18_379))
  qc.setQueryData(['reels', 'town-map', A.id, null], townMap)
  const reel = reelFromClip({ ...moment('x', 6), jurisdiction_id: on.from === undefined ? A.id : on.from })!
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}><MemoryRouter><TopicMap reel={reel} tab={tab} startAll own={own} onTab={() => {}} onClose={() => {}} onPlay={() => {}} onChoose={() => {}} /></MemoryRouter></QueryClientProvider>,
  )
}
const pressed = (html: string) => /data-testid="town-pills".*?aria-pressed="true"[^>]*>([^<]*)</.exec(html)?.[1]

it('opens on the town of the clip, with its clips, meetings and dates on every tab', () => {
  for (const tab of MAP_TABS) {
    const html = open(tab, [A, B])
    expect(pressed(html)).toBe('Atown, AL')
    expect(html).toMatch(/Atown, AL<\/h3><p[^>]*>163 clips from 99 meetings, Jan 2025 to Dec 2026</)
    // Never the country: no national map, no menu of states, no national count.
    expect(html).not.toContain('map-state')
    expect(html).not.toContain('24,482')
  }
})

it('opens on all of the reader’s towns when the clip is from none of them', () => {
  for (const tab of MAP_TABS) {
    const html = open(tab, [A, B], { from: 'elsewhere_1' })
    expect(pressed(html)).toBe('All my towns')
    expect(html).toMatch(/All my towns<\/h3><p[^>]*>294 clips from 161 meetings/)
    expect(html).not.toContain('map-state')
  }
  // Each town is a way in, not its newest meeting alone.
  expect(open('map', [A, B], { from: null }).match(/data-testid="map-town"/g)).toHaveLength(2)
})

it('names the only town with no pill to press, whatever clip the reader was on', () => {
  const html = open('topics', [A], { from: 'elsewhere_1' })
  expect(html).not.toContain('town-pills')
  expect(html).toMatch(/Atown, AL<\/h3><p[^>]*>163 clips/)
})

it('lists one town’s meetings, newest first, and its officials', () => {
  const map = open('map', [A])
  expect(map).toContain('2 meetings with a decision, newest first')
  expect([...map.matchAll(/data-testid="town-meeting".*?font-semibold text-white">([^<]*)</g)].map((m) => m[1])).toEqual(['Dec 16, 2026', 'Dec 15, 2026'])
  const officials = open('officials', [A])
  expect(officials).toContain('Ann Test')
  expect(officials).toContain('They may not have been at these meetings.')
})

it('says a town has no clips, and offers every town only then', () => {
  const html = open('topics', [A], { empty: true })
  expect(html).toContain('No clips from Atown, AL yet.')
  expect(html).toContain('Look in every town')
  expect(open('topics', [A])).not.toContain('Look in every town')
})

it('offers “Play all” for a town or its topic, never for a few towns together', () => {
  expect(open('timeline', [A])).toContain('aria-label="Play all 163: Atown, AL"')
  expect(open('timeline', [A, B], { from: null })).not.toContain('Play all')
})

it('is about every town for a reader with none, and says so', () => {
  const html = open('map', [])
  expect(html).not.toContain('town-pills')
  expect(html).toMatch(/Every town<\/h3><p[^>]*>24,482 clips from 18,379 meetings/)
  expect(html).toContain('map-state-menu')
})
