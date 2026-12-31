// @vitest-environment node
// One choice at a time on Reels (#5589). Every record and count here is a test stand-in.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { MeetingMap, ReelsOverview } from '../api/reelMap'
import { fetchReels, type ReelClip } from '../api/reels'
import AllTowns from '../components/reels/map/AllTowns'
import TopicMap from '../components/reels/map/TopicMap'
import ReelSearch, { openingChoice } from '../components/reels/ReelSearch'
import ReelsEnd from '../components/reels/ReelsEnd'
import { choiceFeed } from '../components/reels/useReels'
import { readChoice, type ReelChoice } from '../utils/reelChoice'
import { reelFromClip } from '../utils/reels'
import ReelsPage from './ReelsPage'

vi.mock('../api/reels', () => ({ fetchReels: vi.fn() }))
vi.mock('../api/reelMap', () => ({ fetchMeetingMap: vi.fn(), fetchReelsOverview: vi.fn() }))
vi.mock('../components/feed/useReaderFollows', () => ({ useReaderFollows: () => ({ signedIn: false, follows: [], pending: false, failed: false }) }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ login: () => {} }) }))
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }) }))
vi.mock('../hooks/useOfferedProviders', () => ({ useOfferedProviders: () => [] }))
vi.mock('../components/SiteHeader', () => ({ default: () => null }))
vi.mock('../components/AuthErrorBanner', () => ({ default: () => null }))
vi.mock('../instrumentation', () => ({ tracer: { startSpan: () => ({ end: () => {} }) } }))

const clip = (over: Partial<ReelClip> = {}): ReelClip => ({
  reel_id: over.event_decision_id ?? 'd1', kind: 'decision', event_decision_id: 'd1', event_meeting_id: 5, video_id: 'abcdefghijk', player: 'youtube', start_seconds: 10, end_seconds: 50, headline: 'Park plan approved',
  jurisdiction_id: 'testville_1', jurisdiction_name: 'Testville city', state_code: 'AL', body_name: 'City Council', meeting_date: '2026-01-02', ...over,
})
const COUNT = { theme: 411, place: 399, state: 505, meeting: 9 }
const overview: ReelsOverview = {
  kinds: ['decision', 'topic'],
  topics: [{ slug: 'data-center', name: 'Data center', moments: 6 }],
  total: 2325,
  places: [], meetings: 9, first_date: '2025-01-27', latest_date: '2026-01-02',
  themes: [{ theme: 'Zoning and Land Use', moments: COUNT.theme }],
  towns: [
    { jurisdiction_name: 'Testville', jurisdiction_id: 'testville_1', state_code: 'AL', state: 'Alabama', moments: COUNT.place, meetings: 9, latest_meeting_id: 5, latest_video_id: 'abcdefghijk', latest_date: '2026-01-02' },
    { jurisdiction_name: 'Otherville', jurisdiction_id: 'otherville_1', state_code: 'AL', state: 'Alabama', moments: COUNT.state - COUNT.place, meetings: 4, latest_meeting_id: 6, latest_video_id: 'abcdefghijk', latest_date: '2026-01-01' },
    { jurisdiction_name: 'Farville', jurisdiction_id: 'farville_1', state_code: 'GA', state: 'Georgia', moments: 7, meetings: 1, latest_meeting_id: 7, latest_video_id: 'abcdefghijk', latest_date: '2025-01-01' },
  ],
}
const meeting: MeetingMap = {
  meeting: { event_meeting_id: 5, video_id: 'abcdefghijk', jurisdiction_name: 'Testville city', state_code: 'AL', meeting_date: '2026-01-02' },
  moments: Array.from({ length: COUNT.meeting }, (_, i) => ({ ...clip({ event_decision_id: `m${i}`, start_seconds: i * 100, end_seconds: i * 100 + 40 }), theme: 'Zoning and Land Use', officials: [] })),
  roster: [],
  town_meetings: [{ event_meeting_id: 5, meeting_date: '2026-01-02', body_name: 'City Council', moments: COUNT.meeting }],
}

const words = (html: string) => html.split(/<[^>]*>/).join('')
const wrap = (qc: QueryClient, url: string, node: React.ReactNode) =>
  renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>{node}</MemoryRouter>
    </QueryClientProvider>,
  )
async function page(url: string, items: ReelClip[], total: number) {
  vi.mocked(fetchReels).mockResolvedValue({ items, total, kinds: [], limit: 12, offset: 0 })
  const qc = new QueryClient()
  await qc.prefetchInfiniteQuery(choiceFeed(readChoice(new URL(url, 'http://t').searchParams)))
  return wrap(qc, url, <ReelsPage />)
}
function towns(choice: ReelChoice | null, tab: 'map' | 'topics' | 'officials' = 'map') {
  const qc = new QueryClient()
  qc.setQueryData(['reels', 'overview'], overview)
  return wrap(qc, '/reels', <AllTowns tab={tab} choice={choice} onTown={() => {}} onChoose={() => {}} onPlay={() => {}} currentId="d1" />)
}
const oneMeeting = (moments = meeting.moments) => {
  const qc = new QueryClient()
  qc.setQueryData(['reels', 'meeting-map', 5], { ...meeting, moments })
  return wrap(qc, '/reels', <TopicMap reel={reelFromClip(moments[0]!)!} tab="timeline" onTab={() => {}} onClose={() => {}} onPlay={() => {}} onChoose={() => {}} />)
}
const playAlls = (html: string) => Array.from(html.matchAll(/aria-label="(Play all [^"]*)"/g)).map((m) => m[1])

beforeEach(() => {
  vi.mocked(fetchReels).mockReset()
})

describe('the bar in the tabs’ place', () => {
  it('names the choice and its count, with Clear, and the tabs and the search button are gone', async () => {
    const html = await page('/reels?theme=Zoning+and+Land+Use', [clip()], COUNT.theme)
    expect(fetchReels).toHaveBeenCalledWith({ theme: 'Zoning and Land Use', limit: 12, offset: 0 })
    expect(words(html)).toContain('Zoning and land use, 411 clips')
    expect(html).toMatch(/aria-label="Clear: back to the clips you left"[^>]*>Clear</)
    expect(html).toContain('>1 of 411<')
    expect(html).not.toContain('>National<')
    expect(html).not.toContain('aria-label="Search reels"')
  })
  it('names a topic by its clips, with the search as where to choose another (#5698)', async () => {
    const topics = [{ slug: 'data-center', name: 'Data center' }]
    const html = await page('/reels?topic=data-center', [clip({ kind: 'topic', reel_id: 'topic-1', event_decision_id: null, headline: 'Data center', topics })], 6)
    expect(fetchReels).toHaveBeenCalledWith({ topic: 'data-center', limit: 12, offset: 0 })
    expect(words(html)).toContain('Data center, 6 clips')
    expect(html).toMatch(/<button[^>]*id="reels-search-button"[^>]*>Search<\/button>/)
    // Its topic's clips are the ones playing, so the card doesn't offer them again.
    expect(html).not.toContain('More clips on this topic')
  })
  it('with nothing chosen: the two tabs, and the search at their right', async () => {
    const html = await page('/reels', [clip()], 2325)
    const nav = html.slice(html.indexOf('aria-label="Which clips"'), html.indexOf('</nav>'))
    expect(nav).toMatch(/>My town<.*>National<.*aria-label="Search reels"/)
    expect(html).not.toContain('reel-filter-bar')
  })
  it('keeps the tabs when the address has the reader’s own town, as a pick in the header wrote it', async () => {
    const html = await page('/reels?state=AL&city=Testville', [clip()], 2325)
    expect(html).toContain('>National<')
    expect(html).not.toContain('reel-filter-bar')
  })
  it('takes the place of the clips near the reader’s block, and hands the block on to come back to (#5580)', async () => {
    vi.mocked(fetchReels).mockResolvedValue({ items: [clip()], total: 411, kinds: [], limit: 12, offset: 0 })
    const qc = new QueryClient()
    await qc.prefetchInfiniteQuery(choiceFeed({ kind: 'theme', value: 'Parks' }))
    const at = { pathname: '/reels', search: '?theme=Parks', state: { from: '/reels', nearBlock: { block: '011250101001002' } } }
    const html = renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[at]}><ReelsPage /></MemoryRouter></QueryClientProvider>)
    expect(words(html)).toContain('Parks, 411 clips')
    expect(html).not.toContain('Show all')
    expect(html).not.toContain('011250101001002')
    // Every step the page makes carries it: the map (opened and closed), the search, a choice and Clear.
    const source = readFileSync(new URL('./ReelsPage.tsx', import.meta.url), 'utf8')
    expect(source.match(/state: kept \}/g)).toHaveLength(2)
    expect(source.match(/\{ \.\.\.kept, /g)).toHaveLength(2)
    expect(source).toContain('navigate(from, { state: nearHome && { nearBlock: nearHome } })')
  })
  it('has one button that opens the search, beside the tabs or on the bar, for the keyboard to return to', async () => {
    for (const url of ['/reels', '/reels?q=park']) expect((await page(url, [clip()], 3)).match(/id="reels-search-button"/g)).toHaveLength(1)
  })
  it('keeps what every card has', async () => {
    const html = await page('/reels?place=testville_1', [clip({ outcome: 'Approved' })], COUNT.place)
    for (const kept of ['Outcome: Approved', '>Details<', 'Next clip', '>Timeline<', 'data-neutral-line']) expect(html).toContain(kept)
    // The buttons say it already: no line of keys or swipes under them (#5761).
    expect(words(html)).not.toMatch(/arrow keys|Swipe left/)
  })
})

describe('one number in every place it shows', () => {
  it('a topic: its circle, Play all, the bar and the counter', async () => {
    const map = towns({ kind: 'theme', value: 'Zoning and Land Use' }, 'topics')
    expect(words(map)).toContain(`${COUNT.theme}Zoning and land use`)
    expect(playAlls(map)).toEqual([`Play all ${COUNT.theme}: Zoning and land use`])
    const html = await page('/reels?theme=Zoning+and+Land+Use', [clip()], COUNT.theme)
    expect(words(html)).toContain(`${COUNT.theme} clips`)
    expect(html).toContain(`>1 of ${COUNT.theme}<`)
  })
  it('a place: its row, Play all, the bar and the counter', async () => {
    const map = towns(null)
    expect(words(map)).toContain(`Testville, AL${COUNT.place} clips`)
    expect(playAlls(map)[0]).toBe(`Play all ${COUNT.place}: Testville, AL`)
    const html = await page('/reels?place=testville_1', [clip()], COUNT.place)
    expect(words(html)).toContain(`Testville, AL, ${COUNT.place} clips`)
    expect(html).toContain(`>1 of ${COUNT.place}<`)
  })
  it('a state: its places added up, Play all, the bar and the counter', async () => {
    expect(playAlls(towns({ kind: 'state', value: 'AL' }))[0]).toBe(`Play all ${COUNT.state}: Alabama`)
    const html = await page('/reels?state=AL', [clip()], COUNT.state)
    expect(words(html)).toContain(`Alabama, ${COUNT.state} clips`)
    expect(html).toContain(`>1 of ${COUNT.state}<`)
  })
  it('a meeting: its moments, Play all, the bar and the counter', async () => {
    const map = oneMeeting()
    expect(words(map)).toContain(`${COUNT.meeting} moments we have as clips`)
    expect(playAlls(map)).toEqual([`Play all ${COUNT.meeting}: this meeting, in order`])
    const html = await page('/reels?meeting=5', meeting.moments, COUNT.meeting)
    expect(fetchReels).toHaveBeenCalledWith({ meeting: 5, limit: 12, offset: 0 })
    expect(words(html)).toContain(`Testville, AL · Jan 2, 2026, ${COUNT.meeting} clips`)
    expect(html).toContain(`>1 of ${COUNT.meeting}<`)
  })
  it('one clip is no list: no Play all', () => {
    expect(playAlls(oneMeeting(meeting.moments.slice(0, 1)))).toEqual([])
  })
})

describe('All towns, by state', () => {
  it('lists every place until a state is chosen, then only that state’s, and the menu says which', () => {
    const all = towns(null)
    expect(all).toContain('>Choose a place<')
    expect(words(all)).toContain('Farville, GA')
    const alabama = towns({ kind: 'state', value: 'AL' })
    expect(alabama).toContain('>Places in Alabama<')
    expect(alabama).toMatch(/<option value="AL" selected="">Alabama<\/option>/)
    expect(alabama).toContain('The state listed below')
    expect(words(alabama)).not.toContain('Farville')
  })
  it('keeps the way to a place’s newest meeting, and offers no list where officials are chosen', () => {
    expect(towns(null).match(/data-testid="map-town"/g)).toHaveLength(3)
    expect(playAlls(towns(null, 'officials'))).toEqual([])
  })
})

describe('Search reels', () => {
  async function search(start: string, items: ReelClip[], total = items.length) {
    vi.mocked(fetchReels).mockResolvedValue({ items, total, kinds: [], limit: 12, offset: 0 })
    const qc = new QueryClient()
    await qc.prefetchInfiniteQuery(choiceFeed(start ? { kind: 'q', value: start } : null))
    return wrap(qc, '/reels', <ReelSearch start={start} currentId="" onPlay={() => {}} onClose={() => {}} />)
  }
  const mark = (w: string) => new RegExp(`<mark[^>]*>${w}</mark>`)
  it('shows the still, the headline, the place and the date, with the words marked, and Play all', async () => {
    const html = await search('park testville', [clip({ matched_text: '<mark>Park</mark> plan approved' }), clip({ event_decision_id: 'd2' })], 14)
    expect(fetchReels).toHaveBeenCalledWith({ q: 'park testville', limit: 12, offset: 0 })
    expect(html).toContain('https://i.ytimg.com/vi/abcdefghijk/')
    expect(html).toMatch(mark('Park'))
    expect(html).toMatch(mark('Testville'))
    expect(words(html)).toContain('Testville, AL · Jan 2, 2026 · City Council')
    expect(words(html)).toContain('14 clips')
    expect(playAlls(html)).toEqual(['Play all 14: clips for park testville'])
  })
  it('shows the decision’s sentence only when that is where the words are', async () => {
    const said = 'The council approved a new <mark>trail</mark>.'
    expect(words(await search('trail', [clip({ matched_text: said })]))).toContain('The council approved a new trail.')
    expect(words(await search('park', [clip({ matched_text: '<mark>Park</mark> plan approved' })])).match(/Park plan approved/g)).toHaveLength(1)
  })
  it('lists the main feed before a word is typed', async () => {
    const html = await search('', [clip()], 2325)
    expect(words(html)).toContain('Everywhere 2,325 clips')
    expect(playAlls(html)).toEqual(['Play all 2,325: Everywhere'])
    // Where a clip starts in its meeting says nothing in a list of many meetings (#5834).
    expect(words(html)).not.toMatch(/\d:\d\d/)
  })
  it('opens on the reader’s first town that has a clip, else on everyone’s, and typed words win (#5834)', () => {
    const towns = [{ id: 'testville_1' }, { id: 'sampleton_2' }]
    expect(openingChoice('', undefined, towns, false)).toEqual({ kind: 'place', value: 'testville_1' })
    expect(openingChoice('', undefined, [], false)).toBeNull()
    // Until the counts say which town has a clip, none is guessed.
    expect(openingChoice('', undefined, [], true)).toBeUndefined()
    expect(openingChoice('', null, towns, false)).toBeNull()
    expect(openingChoice('zoning', { kind: 'topic', value: 'parking' }, towns, false)).toEqual({ kind: 'q', value: 'zoning' })
  })
  it('with no clip says so and goes on to the site’s own search, in the search and at its own address', async () => {
    for (const html of [await search('zzqq x', []), await page('/reels?q=zzqq+x', [], 0)]) {
      expect(words(html)).toContain('No clips for “zzqq x”.')
      expect(html).toContain('href="/search?q=zzqq+x"')
    }
  })
})

it('says when a chosen list is over, with Clear', () => {
  const html = renderToStaticMarkup(<ReelsEnd total={411} name="Zoning and land use" onPrevious={() => {}} onClear={() => {}} />)
  expect(words(html)).toContain('That’s all 411 clips')
  expect(html).toContain('>Clear</button>')
})
