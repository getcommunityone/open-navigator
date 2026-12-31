// @vitest-environment node
// The whole meeting beside the clip, the topic tag, Play and Pause, and the decision's sentence (#5590). Every record here
// is a test stand-in. Without a DOM, a press is the handler of the real button in the element tree.
import { readFileSync } from 'node:fs'
import { isValidElement, type ReactElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { MeetingMap, Moment } from '../../api/reelMap'
import { fetchReels } from '../../api/reels'
import { numbered } from '../../utils/meetingTrack'
import { reelFromClip, REELS_WIDE, type Reel } from '../../utils/reels'
import ReelsPage from '../../pages/ReelsPage'
import FromThisMeeting from './FromThisMeeting'
import PlacesTab from './map/PlacesTab'
import TopicMap from './map/TopicMap'
import MeetingPanel, { ONLY_CLIP } from './MeetingPanel'
import MeetingTrack from './MeetingTrack'
import ReelDetails from './ReelDetails'
import ReelStage from './ReelStage'
import { transcriptQuery } from './clipWords'
import { clipPlayerUrl, readPlayerState } from './useClipPlayer'
import { choiceFeed, feedQuery } from './useReels'

const screen = vi.hoisted(() => ({ wide: false, short: false, asked: [] as string[] }))
vi.mock('../../hooks/useMediaQuery', () => ({ useMediaQuery: (q: string) => (screen.asked.push(q), q.includes('max-height') ? screen.short : screen.wide) }))
vi.mock('../../api/reels', () => ({ fetchReels: vi.fn() }))
vi.mock('../../api/reelMap', () => ({ fetchMeetingMap: vi.fn(), fetchReelsOverview: vi.fn() }))
vi.mock('../feed/useReaderFollows', () => ({ useReaderFollows: () => ({ signedIn: false, follows: [], pending: false, failed: false }) }))
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ login: () => {} }) }))
vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }) }))
vi.mock('../../hooks/useOfferedProviders', () => ({ useOfferedProviders: () => [] }))
vi.mock('../SiteHeader', () => ({ default: () => null }))
vi.mock('../AuthErrorBanner', () => ({ default: () => null }))
vi.mock('../../instrumentation', () => ({ tracer: { startSpan: () => ({ end: () => {} }) } }))

const m = (id: string, start: number, over: Partial<Moment> = {}): Moment => ({
  reel_id: id, kind: 'decision', event_decision_id: id, event_meeting_id: 5, video_id: 'abcdefghijk', player: 'youtube', start_seconds: start, end_seconds: start + 40, headline: `Test item ${id}`,
  jurisdiction_id: 'testville_1', jurisdiction_name: 'Testville city', state_code: 'AL', body_name: 'City Council', meeting_date: '2026-01-02',
  theme: 'Zoning and Land Use', summary: `The council decided on ${id}.`, officials: [], ...over,
})
const three = [m('a', 10), m('b', 75, { theme: 'Housing' }), m('c', 7500, { theme: null, summary: null })]
const answer = (moments: Moment[]): MeetingMap => ({
  meeting: { event_meeting_id: 5, video_id: 'abcdefghijk', jurisdiction_name: 'Testville city', state_code: 'AL', meeting_date: '2026-01-02' },
  moments, roster: [], town_meetings: [{ event_meeting_id: 5, meeting_date: '2026-01-02', body_name: 'City Council', moments: moments.length }],
})
const reel = (clip: Moment): Reel => reelFromClip(clip)!
const words = (html: string) => html.split(/<[^>]*>/).join('')
/** The opening tags of the elements with this test id. */
const tags = (html: string, id: string) => html.match(new RegExp(`<[^>]*data-testid="${id}"[^>]*>`, 'g')) ?? []

function wrap(node: ReactNode, moments: Moment[] | null = three, url = '/reels', qc = new QueryClient()) {
  if (moments) qc.setQueryData(['reels', 'meeting-map', 5], answer(moments))
  return renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[url]}>{node}</MemoryRouter></QueryClientProvider>)
}
const panel = (at: Moment, moments: Moment[] | null = three) => wrap(<MeetingPanel reel={reel(at)} onPlay={() => {}} />, moments)
const stage = (clip: Moment, over: Partial<Parameters<typeof ReelStage>[0]> = {}) =>
  wrap(<ReelStage reel={reel(clip)} playing={false} following={false} onPlay={() => {}} onAction={() => {}} onMap={() => {}} {...over} />)

/** The buttons a component draws, caught as it draws them. */
function buttons(node: ReactElement, moments = three) {
  const found: { 'aria-label'?: string; 'data-testid'?: string; onClick: () => void }[] = []
  const look = (n: ReactNode): void => {
    if (Array.isArray(n)) return n.forEach(look)
    if (!isValidElement<{ children?: ReactNode; onClick?: () => void }>(n)) return
    if (n.type === 'button') found.push(n.props as (typeof found)[number])
    look(n.props.children)
  }
  const Component = node.type as (props: unknown) => ReactNode
  function Catch() {
    const tree = Component(node.props)
    found.length = 0
    look(tree)
    return tree
  }
  wrap(<Catch />, moments)
  return found
}

beforeEach(() => {
  screen.wide = false
  screen.short = false
  screen.asked = []
})

describe('The whole meeting', () => {
  it('says the place, the body, the date and how many moments', () => {
    const html = panel(three[1]!)
    expect(html).toMatch(/<h2[^>]*>The whole meeting<\/h2>/)
    expect(html).toContain('>Testville, AL · City Council · Jan 2, 2026 · 3 moments</p>')
  })
  it('lists each moment with its number, headline, time and topic, and leaves a missing topic out', () => {
    const text = words(panel(three[1]!))
    expect(text).toContain('1Test item aPlays from 0:10 · Zoning and land use')
    expect(text).toContain('2Test item bPlays from 1:15 · Housing')
    expect(text).toMatch(/3Test item cPlays from 2:05:00(Full|$)/)
  })
  it('marks the clip on screen once in the line and once in the list', () => {
    const html = panel(three[1]!)
    for (const id of ['track-mark', 'panel-moment']) {
      const all = tags(html, id)
      expect(all).toHaveLength(3)
      expect(all.map((t) => t.includes('aria-current="true"'))).toEqual([false, true, false])
    }
  })
  it('shows the clip’s sentence, marked Summary, and none for a clip that has none', () => {
    expect(words(panel(three[1]!))).toContain('SummaryThe council decided on b.')
    expect(panel(three[2]!)).not.toContain('Summary')
  })
  it('plays the moment of a row that is pressed', () => {
    const play = vi.fn()
    buttons(<MeetingPanel reel={reel(three[0]!)} onPlay={play} />)[2]!.onClick()
    expect(play).toHaveBeenCalledWith(expect.objectContaining({ id: 'c', start: 7500 }))
  })
  it('with one clip draws no line, and links to the full meeting and the town', () => {
    const html = panel(three[0]!, [three[0]!])
    expect(html).not.toContain(ONLY_CLIP)
    expect(html).toContain('· 1 moment</p>')
    expect(html).not.toContain('meeting-track')
    expect(html).toContain('href="/meetings/5?t=10"')
    expect(html).toMatch(/href="\/jurisdiction\/testville_1"[^>]*>More from Testville/)
  })
  it('keeps the list and leaves the line out when a start is past 12 hours', () => {
    const html = panel(three[0]!, [three[0]!, m('late', 13 * 3600)])
    expect(html).not.toContain('meeting-track')
    expect(tags(html, 'panel-moment')).toHaveLength(2)
  })
  it('keeps the line of marks in view: only the list under it scrolls', () => {
    const html = panel(three[1]!)
    const [list] = tags(html, 'panel-list')
    expect(list).toContain('overflow-y-auto')
    expect(tags(html, 'meeting-panel')[0]).not.toContain('overflow-y-auto')
    expect(html.indexOf('data-testid="meeting-track"')).toBeLessThan(html.indexOf(list!))
    expect(html.indexOf('data-testid="panel-moment"')).toBeGreaterThan(html.indexOf(list!))
  })
  it('gives the clip on screen its result and its vote, only as the record has them (#5861)', () => {
    const decided = m('d', 10, { outcome: 'Denied', vote_yes: 1, vote_no: 6 })
    const html = panel(decided, [decided, m('e', 90, { outcome: 'Approved' })])
    expect(tags(html, 'panel-result')).toHaveLength(1)
    expect(words(html)).toContain('Denied1–6 vote')
    expect(words(panel(m('d', 10, { outcome: 'Denied' }), [m('d', 10, { outcome: 'Denied' })]))).not.toMatch(/\d–\d vote/)
    expect(panel(three[0]!)).not.toContain('panel-result')
  })
  describe('the room beside a meeting with one moment (#5861)', () => {
    const upNext = [reel(m('x', 5, { headline: 'Another test item', event_meeting_id: 6 }))]
    const draw = (moments: Moment[], over: Partial<Parameters<typeof MeetingPanel>[0]> = {}, segments = [{ start: 12, text: 'the next item is the bridge' }]) => {
      const qc = new QueryClient()
      qc.setQueryData(transcriptQuery('abcdefghijk').queryKey, { segments } as never)
      return wrap(<MeetingPanel reel={reel(moments[0]!)} onPlay={() => {}} upNext={upNext} onUpNext={() => {}} {...over} />, moments, '/reels', qc)
    }
    it('has the words said in the clip, then the next clips', () => {
      const html = draw([three[0]!])
      expect(html).toContain('the next item is the bridge')
      expect(html.indexOf('reel-said')).toBeLessThan(html.indexOf('up-next'))
      expect(words(html)).toContain('Another test itemTestville, AL · Jan 2, 2026 · Zoning and land use')
    })
    it('has neither when the meeting has more moments, which fill it', () => {
      const html = draw(three)
      expect(html).not.toContain('reel-said')
      expect(html).not.toContain('up-next')
    })
    it('draws nothing where there are no captions or no next clip', () => {
      const html = draw([three[0]!], { upNext: [] }, [])
      expect(html).not.toContain('Said in this clip')
      expect(html).not.toContain('Next clips')
    })
  })
  it('says no number while it loads', () => {
    const html = panel(three[0]!, null)
    expect(html).toContain('>Testville, AL · City Council · Jan 2, 2026</p>')
    expect(html).not.toContain(ONLY_CLIP)
  })
})

describe('the line of marks', () => {
  const line = (over: Partial<Parameters<typeof MeetingTrack>[0]> = {}) => wrap(<MeetingTrack moments={numbered(three)} currentId="b" onPlay={() => {}} {...over} />)
  it('is in a chart frame with a title from the times and a key for both colours, and says where it ends', () => {
    const text = words(line())
    expect(line()).toContain('data-chart-frame')
    expect(text).toContain('3 moments, from 0:10 to 2:05:00')
    expect(text).toContain('The clip on screen')
    expect(text).toContain('Another moment')
    expect(text).toContain('From 0:00 to the end of the last clip, not of the meeting.')
  })
  it('has no key for a clip that isn’t on it', () => {
    const text = words(line({ currentId: 'elsewhere' }))
    expect(text).not.toContain('The clip on screen')
    expect(text).toContain('A moment we have as a clip')
  })
  it('names each mark by its number, time and headline, and plays it', () => {
    const play = vi.fn()
    const marks = buttons(<MeetingTrack moments={numbered(three)} currentId="b" onPlay={play} />)
    expect(marks.map((b) => b['aria-label'])).toEqual(['Moment 1, 0:10: Test item a', 'Moment 2, 1:15: Test item b', 'Moment 3, 2:05:00: Test item c'])
    marks[0]!.onClick()
    expect(play).toHaveBeenCalledWith(expect.objectContaining({ id: 'a' }))
  })
  it('gives a finger 44 px', () => {
    for (const t of tags(line({ touch: true }), 'track-mark')) expect(t).toMatch(/width:44px;height:44px/)
  })
})

describe('the card', () => {
  it('has the clip’s topic at the top, as a button that plays the topic', () => {
    const play = vi.fn()
    const html = stage(three[0]!, { onTopic: play })
    expect(html.indexOf('reel-topic')).toBeLessThan(html.indexOf('Testville, AL · Jan 2, 2026'))
    expect(html).toContain('aria-label="Zoning and land use: play this topic’s clips"')
    const tag = buttons(<ReelStage reel={reel(three[0]!)} playing={false} following={false} onPlay={() => {}} onAction={() => {}} onMap={() => {}} onTopic={play} />)
    tag.find((b) => b['aria-label']?.startsWith('Zoning'))!.onClick()
    // The record's own words, which the list is filtered by.
    expect(play).toHaveBeenCalledWith('Zoning and Land Use')
  })
  it('has plain words when that topic is already the list, and no tag for a clip with no topic', () => {
    const html = stage(three[0]!)
    expect(html).toContain('>Zoning and land use</span>')
    expect(html).not.toContain('play this topic')
    expect(stage(three[2]!)).not.toContain('reel-topic')
  })
  it('has no Timeline when the meeting is beside it, and has it on a phone', () => {
    const labels = (html: string) => ['Map', 'Officials', 'Topics', 'Timeline'].filter((l) => html.includes(`>${l}</button>`) || html.includes(`</svg>${l}</button>`))
    expect(labels(stage(three[0]!, { wide: true }))).toEqual(['Map', 'Officials', 'Topics'])
    expect(labels(stage(three[0]!))).toEqual(['Map', 'Officials', 'Topics', 'Timeline'])
  })
  it('has Prev, Details and Next in one row, and Pause with them on a phone while it plays (#5787)', () => {
    const steps = (html: string) => words(html.slice(html.indexOf('Prev: the clip before'))).split('>').slice(1).join('')
    expect(steps(stage(three[0]!))).toMatch(/^PrevDetailsNext/)
    expect(steps(stage(three[0]!, { playing: true }))).toMatch(/^PrevPauseDetailsNext/)
    expect(tags(stage(three[0]!), 'reel-play-pause')).toHaveLength(0)
    expect(tags(stage(three[0]!, { playing: true }), 'reel-play-pause')[0]).toContain('md:hidden')
  })
  it('on a short screen gives the player less room, so Prev, Pause, Details and Next are not cut off', () => {
    const [player] = tags(stage(three[0]!, { playing: true }), 'reel-player')
    expect(player).toMatch(/min-h-\[180px\][^"]* shrink /)
    expect(player).not.toContain('shrink-0')
  })
  it('keeps the result with its vote under the headline at any height, and says no small print (#5787)', () => {
    for (const playing of [false, true]) {
      const html = stage(three[0]!, { playing })
      expect(html).not.toContain('weekly email')
      const at = html.indexOf('reel-outcome')
      if (at > -1) expect(at).toBeGreaterThan(html.indexOf('</h2>'))
      for (const t of tags(html, 'reel-outcome')) expect(t).not.toContain('hidden')
    }
  })
  it('the picture’s Play button starts the clip', () => {
    const play = vi.fn()
    const plays = buttons(<ReelStage reel={reel(three[0]!)} playing={false} following={false} onPlay={play} onAction={() => {}} onMap={() => {}} />).filter((b) => b['aria-label']?.startsWith('Play clip'))
    expect(plays).toHaveLength(1)
    plays[0]!.onClick()
    expect(play).toHaveBeenCalledOnce()
  })
})

describe('what the player says', () => {
  const says = (o: object) => readPlayerState(JSON.stringify(o))
  it('takes the state from either kind of message', () => {
    expect(says({ event: 'onStateChange', info: 1 })).toBe('running')
    expect(says({ event: 'infoDelivery', info: { playerState: 2 } })).toBe('stopped')
    expect(says({ event: 'initialDelivery', info: { playerState: -1 } })).toBe('stopped')
    expect(says({ event: 'onStateChange', info: 3 })).toBe('running')
    expect(says({ event: 'onStateChange', info: 0 })).toBe('ended')
  })
  it('reads nothing into any other message', () => {
    for (const other of [says({ event: 'infoDelivery', info: { currentTime: 12 } }), says({ event: 'onReady', info: null }), says({ event: 'alreadyInitialized' }), readPlayerState('not json'), readPlayerState('null'), readPlayerState({ info: 1 })]) expect(other).toBeNull()
  })
  it('is the same clip as before, with the player’s own messages on', () => {
    expect(clipPlayerUrl(reel(three[0]!))).toMatch(/^https:\/\/www\.youtube-nocookie\.com\/embed\/abcdefghijk\?.*start=10&end=50.*&enablejsapi=1$/)
  })
})

describe('Details', () => {
  const sheet = (clip: Moment, moments = three) => wrap(<ReelDetails reel={reel(clip)} onClose={() => {}} onSkip={() => {}} onMoment={() => {}} />, moments)
  it('shows the decision’s sentence under “Summary”, and nothing in its place when it is empty', () => {
    expect(words(sheet(three[0]!))).toContain('Summary of what the meeting decided. Check it against the recording.')
    expect(words(sheet(three[0]!))).toContain('The council decided on a.')
    expect(sheet(three[2]!)).not.toContain('reel-summary')
  })
  it('lists the meeting’s other moments, and plays the one pressed', () => {
    const html = sheet(three[0]!)
    expect(html).toContain('>From this meeting</h3>')
    expect(tags(html, 'other-moment')).toHaveLength(2)
    const play = vi.fn()
    buttons(<FromThisMeeting reel={reel(three[0]!)} onPlay={play} />)[0]!.onClick()
    expect(play).toHaveBeenCalledWith(expect.objectContaining({ id: 'b' }))
  })
  it('says when there is no other', () => {
    expect(sheet(three[0]!, [three[0]!])).toContain(ONLY_CLIP)
  })
})

describe('the Topic map', () => {
  const sheet = (tab: 'map' | 'topics' | 'timeline') => wrap(<TopicMap reel={reel(three[0]!)} tab={tab} onTab={() => {}} onClose={() => {}} onPlay={() => {}} onChoose={() => {}} />)
  it('on a phone has the line of marks over the time buttons, with the same numbers', () => {
    const html = sheet('topics')
    expect(words(html)).toContain('Jump to a moment: 0:10 to 2:05:00')
    const times = html.slice(html.indexOf('aria-label="Jump to a moment"'))
    expect(html.indexOf('meeting-track')).toBeLessThan(html.indexOf('aria-label="Jump to a moment"'))
    expect(times).toMatch(/>1<\/span>0:10<\/button>.*>2<\/span>1:15<\/button>.*>3<\/span>2:05:00<\/button>/)
    expect(sheet('timeline')).not.toContain('meeting-track')
  })
  it('on a short phone has the line once, at the end of the tab, so the tab keeps its room', () => {
    const place = (html: string) => [html.split('data-testid="meeting-track"').length - 1, html.indexOf('meeting-track') < html.indexOf('data-neutral-line')]
    expect(place(sheet('topics'))).toEqual([1, false])
    screen.short = true
    expect(place(sheet('topics'))).toEqual([1, true])
    expect(sheet('topics')).toContain('aria-label="Jump to a moment"')
  })
  it('on a computer lists each moment once: in the timeline, not again in Map', () => {
    screen.wide = true
    const html = sheet('map')
    expect(html).not.toContain('meeting-track')
    for (const id of ['a', 'b', 'c']) expect(html.match(new RegExp(`>Test item ${id}<`, 'g'))).toHaveLength(1)
    screen.wide = false
    expect(sheet('map')).toContain('This meeting’s moments')
  })
  it('gives a place its times to press, with no headline said twice', () => {
    const placed = answer([m('a', 10, { place: { label: 'Test Park', latitude: 33.2, longitude: -87.5, location_is_approximate: false } }), m('b', 75, { place: { label: 'Far Park', location_is_approximate: false } })])
    const html = wrap(<PlacesTab data={placed} town="Testville" listed currentId="a" onPlay={() => {}} />)
    expect(html).toMatch(/aria-label="Moments at Test Park".*aria-label="0:10: Test item a"/)
    expect(html).toMatch(/aria-label="Moment that names Far Park".*aria-label="1:15: Test item b"/)
    expect(words(html)).not.toContain('Test item')
  })
})

describe('the page', () => {
  async function page(url = '/reels', items = three) {
    vi.mocked(fetchReels).mockResolvedValue({ items, total: items.length, kinds: [], limit: 12, offset: 0 })
    const qc = new QueryClient()
    await qc.prefetchInfiniteQuery(url.includes('theme=') ? choiceFeed({ kind: 'theme', value: 'Zoning and Land Use' }) : feedQuery)
    return wrap(<ReelsPage />, three, url, qc)
  }
  it('from 1,024 px has the card and the panel, and below that the card alone', async () => {
    expect(REELS_WIDE).toBe('(min-width: 1024px)')
    screen.wide = true
    const html = await page()
    expect(screen.asked).toContain(REELS_WIDE)
    expect(html.indexOf('data-testid="reel"')).toBeLessThan(html.indexOf('data-testid="meeting-panel"'))
    expect(html).not.toContain('>Timeline<')
    expect(html).toContain('data-neutral-line')
    screen.wide = false
    const phone = await page()
    expect(phone).not.toContain('meeting-panel')
    expect(phone).toContain('>Timeline<')
  })
  it('makes the topic a button until its clips are the list', async () => {
    expect(await page()).toContain('play this topic’s clips')
    expect(await page('/reels?theme=Zoning+and+Land+Use')).not.toContain('play this topic’s clips')
  })
  it('lets the card scroll with the box to sign in, so Prev, Details and Next can be reached on a short screen', async () => {
    const source = readFileSync(new URL('../../pages/ReelsPage.tsx', import.meta.url), 'utf8')
    expect(source).toMatch(/\$\{prompt \? 'overflow-y-auto' : ''\}`\} data-testid="reel-column"/)
    expect(source).toContain("prompt ? 'min-h-[500px] flex-1' : 'min-h-0 flex-1'")
    // With no box the card fits, and nothing scrolls.
    expect(tags(await page(), 'reel-column')[0]).not.toContain('overflow-y-auto')
  })
  it('puts a moment played from the panel right after the clip on screen, and leaves the map’s own step in the history alone', () => {
    const source = readFileSync(new URL('../../pages/ReelsPage.tsx', import.meta.url), 'utf8')
    expect(source).toContain('<MeetingPanel reel={reel} onPlay={playNext} upNext={shown.slice(nextMeetingIndex >= 0 ? nextMeetingIndex : at + 1).slice(0, 3)} onUpNext={playListed} />')
    const next = source.slice(source.indexOf('const playNext'), source.indexOf('const playMoment'))
    expect(next).toContain('{ reel: chosen, after: near.id }')
    expect(next).not.toContain('closeMap')
  })
})
