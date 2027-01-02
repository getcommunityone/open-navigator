// @vitest-environment node
// A topic clip on Reels (#5698): the minute of a recording where a topic is said most. It is not a decision. Every record
// and count here is a test stand-in. Without a DOM, a press is the handler of the real button in the element tree.
import { isValidElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { fetchMeetingMap, fetchReelsOverview, type ReelsOverview, type TownCount } from '../../api/reelMap'
import { fetchReels, type ReelClip } from '../../api/reels'
import api from '../../lib/api'
import { savedPath } from '../../lib/savedDecisions'
import { reelFromClip } from '../../utils/reels'
import SaveDecisionButton from '../SaveDecisionButton'
import FromThisMeeting from './FromThisMeeting'
import AllTowns from './map/AllTowns'
import MomentRow from './map/MomentRow'
import MeetingPanel, { NO_DECISION_CLIPS } from './MeetingPanel'
import ReelDetails from './ReelDetails'
import type { ReelChoice } from '../../utils/reelChoice'
import { Choices } from './ReelSearch'
import ReelStage from './ReelStage'
import { ReelsStripView } from './ReelsStrip'
import { useMeetingMap } from './useMeetingMap'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))

const served: ReelClip = {
  reel_id: 'topic-1', kind: 'topic', event_decision_id: null, event_meeting_id: null, video_id: 'abcdefghijk', player: 'youtube',
  start_seconds: 600, end_seconds: 660, headline: 'Data center', jurisdiction_id: 'testville_1',
  jurisdiction_name: 'Testville city', state_code: 'AL', state: 'Alabama', body_name: 'City Council', meeting_date: '2026-09-02',
  topics: [{ slug: 'data-center', name: 'Data center' }], topic_mentions: 6, matched_phrases: ['data center'],
}
const RECORDING = '/meetings/video/abcdefghijk?t=600'
const topicReel = (over: Partial<ReelClip> = {}) => reelFromClip({ ...served, ...over })!
/** Fields only a decision has, to show a topic clip never says them. */
const STRAY: Partial<ReelClip> = { outcome: 'Approved', vote_yes: 4, vote_no: 1, theme: 'Zoning and Land Use', summary: 'A test sentence.' }

const words = (html: string) => html.split(/<[^>]*>/).join('')
const wrap = (node: ReactNode, qc = new QueryClient()) =>
  renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider>)
const stage = (reel = topicReel(), over: Partial<Parameters<typeof ReelStage>[0]> = {}) => (
  <ReelStage reel={reel} playing={false} following={false} onPlay={() => {}} onAction={() => {}} onMap={() => {}} {...over} />
)
const details = (reel = topicReel(), qc?: QueryClient) => wrap(<ReelDetails reel={reel} onClose={() => {}} onSkip={() => {}} onMoment={() => {}} />, qc)

/** The element tree a component draws, caught as it draws it. */
function treeOf(component: () => ReactNode): ReactNode {
  let tree: ReactNode = null
  const Capture = () => <>{(tree = component())}</>
  wrap(<Capture />)
  return tree
}
type Props = { children?: ReactNode; [name: string]: unknown }
/** Every element of the tree with these props, wherever it sits. */
function all(node: ReactNode, wanted: (props: Props, type: unknown) => boolean): { type: unknown; props: Props }[] {
  if (Array.isArray(node)) return node.flatMap((n) => all(n, wanted))
  if (!isValidElement<Props>(node)) return []
  return [...(wanted(node.props, node.type) ? [{ type: node.type, props: node.props }] : []), ...all(node.props.children, wanted)]
}

afterEach(() => {
  vi.unstubAllGlobals()
  vi.mocked(api.get).mockClear()
})

describe('the card', () => {
  it('shows the topic, the place, the date and how often it is said', () => {
    const html = wrap(stage())
    expect(words(html)).toContain('Testville, AL · Sep 2, 2026')
    expect(words(html)).toContain('City Council · “data center” said 6 times in this clip')
    expect(html).toMatch(/<h2[^>]*><a[^>]*>Data center<\/a><\/h2>/)
  })
  it('says once for one, names the first of several phrases, and gives no number it doesn’t have', () => {
    const line = (over: Partial<ReelClip>) => words(wrap(stage(topicReel(over))))
    expect(line({ topic_mentions: 1 })).toContain('“data center” said 1 time in this clip')
    expect(line({ matched_phrases: ['data center', 'server farm'] })).toContain('The topic comes up 6 times in this clip, including “data center”')
    expect(line({ topic_mentions: null })).not.toMatch(/said|comes up/)
  })
  it('has no outcome, vote or Summary anywhere, labels and the player’s title too, whatever it came with', () => {
    for (const playing of [false, true]) {
      const html = wrap(stage(topicReel(STRAY), { playing }))
      expect(html).not.toMatch(/Summary|Outcome|Approved|4–1|Zoning/i)
      expect(html).toContain('aria-label="Clip: Data center"')
    }
    expect(wrap(stage(topicReel(), { playing: true }))).toContain('title="Video clip: Data center"')
  })
  it('without a meeting page: the headline opens the recording at that second, and there are no map buttons', () => {
    const html = wrap(stage())
    expect(html).toMatch(new RegExp(`<h2[^>]*><a[^>]*href="${RECORDING.replace('?', '\\?')}"`))
    expect(html).not.toContain('reel-map-buttons')
    expect(html).not.toMatch(/null|undefined|\/decisions\//)
  })
  it('with a meeting page: the headline opens it at that second, and the map buttons are there', () => {
    const html = wrap(stage(topicReel({ event_meeting_id: 5 })))
    expect(html).toMatch(/<h2[^>]*><a[^>]*href="\/meetings\/5\?t=600"/)
    expect(html).toContain('reel-map-buttons')
  })
  it('plays its topic from a small button that doesn’t repeat the headline, unless those clips are playing', () => {
    const played = vi.fn()
    const two = topicReel({ topics: [...served.topics!, { slug: 'housing', name: 'Housing' }] })
    const tree = treeOf(() => ReelStage({ reel: two, playing: false, following: false, onPlay: () => {}, onAction: () => {}, onMap: () => {}, onTopicSlug: played }))
    const press = (label: string) => (all(tree, (p) => p['aria-label'] === label)[0]!.props.onClick as () => void)()
    press('More clips on this topic: Data center')
    press('Housing: play this topic’s clips')
    expect(played.mock.calls).toEqual([['data-center'], ['housing']])
    const on = wrap(stage(two, { onTopicSlug: played, topicSlug: 'data-center' }))
    expect(on).not.toContain('More clips on this topic')
    expect(on).toContain('Housing')
    // One topic, already playing: no row at all.
    expect(wrap(stage(topicReel(), { onTopicSlug: played, topicSlug: 'data-center' }))).not.toContain('reel-topic')
  })
  it('changes nothing on a decision clip that has topics', () => {
    const decision: ReelClip = { ...served, reel_id: 'd1', kind: 'decision', event_decision_id: 'd1', event_meeting_id: 5, headline: 'Test item', topic_mentions: null, matched_phrases: [] }
    expect(wrap(stage(reelFromClip(decision)!, { onTopicSlug: () => {} }))).toBe(wrap(stage(reelFromClip({ ...decision, topics: [] })!, { onTopicSlug: () => {} })))
  })
})

describe('Save', () => {
  it('keeps a topic clip as its meeting’s page at that second, never as a decision', () => {
    const saved = (meeting: number | null) => {
      const tree = treeOf(() => ReelDetails({ reel: topicReel({ event_meeting_id: meeting }), onClose: () => {}, onSkip: () => {} }))
      return savedPath(all(tree, (_, type) => type === SaveDecisionButton)[0]!.props.entry as { id: string })
    }
    expect(saved(null)).toBe(RECORDING)
    expect(saved(5)).toBe('/meetings/5?t=600')
  })
  it('opens what was saved before as it did', () => {
    expect([savedPath({ id: 'd1' }), savedPath({ id: 'meetings/82196' })]).toEqual(['/decisions/d1', '/meetings/82196'])
  })
})

describe('Details', () => {
  it('says how the minute was found, with no Summary, vote or decision link', () => {
    const html = details(topicReel(STRAY))
    expect(words(html)).toContain('This is the minute of the recording where the topic comes up most, found by matching words in the captions.')
    expect(words(html)).toContain('City Council · “data center” said 6 times in this clip')
    expect(html).not.toMatch(/Summary|Outcome|Approved|The decision and its sources/)
    expect(html).toContain(`href="${RECORDING}"`)
    expect(html).not.toContain('from-this-meeting')
    expect(html).not.toMatch(/\/null|\/decisions\//)
  })
  it('has “From this meeting” with a meeting page, and says so when that meeting has no decision clip', () => {
    const qc = new QueryClient()
    qc.setQueryData(['reels', 'meeting-map', 5], null)
    const html = details(topicReel({ event_meeting_id: 5 }), qc)
    expect(html).toContain('from-this-meeting')
    expect(html).toContain(NO_DECISION_CLIPS)
    expect(wrap(<FromThisMeeting reel={topicReel({ event_meeting_id: 5 })} onPlay={() => {}} />, qc)).not.toContain('could not')
  })
  it('shares the meeting page’s address', () => {
    const tree = treeOf(() => ReelDetails({ reel: topicReel(), onClose: () => {}, onSkip: () => {} }))
    const share = vi.fn(async (data: { title: string; url: string }) => void data)
    vi.stubGlobal('window', { location: { origin: 'https://example.test' } })
    vi.stubGlobal('navigator', { share })
    const button = all(tree, (p, type) => type === 'button' && Array.isArray(p.children) && p.children.includes('Share'))[0]!
    ;(button.props.onClick as () => void)()
    expect(share).toHaveBeenCalledWith({ title: 'Data center', url: `https://example.test${RECORDING}` })
  })
})

describe('with no meeting page, nothing is asked about a meeting', () => {
  it('keeps the meeting’s question off, and the panel says what we have', () => {
    const status: string[] = []
    function Ask({ id }: { id: number | null }) {
      status.push(useMeetingMap(id).fetchStatus)
      return null
    }
    wrap(<><Ask id={null} /><Ask id={5} /></>)
    expect(status).toEqual(['idle', 'fetching'])
    const panel = wrap(<MeetingPanel reel={topicReel()} onPlay={() => {}} />)
    expect(panel).toContain(NO_DECISION_CLIPS)
    expect(panel).toContain(`href="${RECORDING}"`)
  })
})

describe('the lists', () => {
  it('a row says how often the topic is said', () => {
    expect(words(wrap(<ul><MomentRow clip={served} currentId="x" onPlay={() => {}} /></ul>))).toContain('“data center” said 6 times in this clip')
  })
  it('in the list of one topic, a card is headed by its town and never by the topic again or the clip’s time (#5834)', () => {
    const html = wrap(<ul><MomentRow clip={served} currentId="x" onPlay={() => {}} note={null} showPlace still card placeFirst /></ul>)
    expect(words(html)).toMatch(/^Testville, AL ?“data center” said 6 times in this clip/)
    expect(words(html).match(/Testville/g)).toHaveLength(1)
    expect(html).not.toContain('Plays from')
  })
  it('Home’s strip never calls it a summary', () => {
    const html = wrap(<ReelsStripView reels={[topicReel()]} total={1} />)
    expect(html).toContain('aria-label="Testville, AL, Clip: Data center"')
    expect(html).not.toContain('Summary')
  })
  it('the search offers each topic with its count, and a press filters the clips there; a second press clears it (#5834)', () => {
    const topics = [{ slug: 'data-center', name: 'Data center', moments: 6 }, { slug: 'parking', name: 'Parking', moments: 1 }]
    const onPick = vi.fn()
    const press = (on: ReelChoice | null) => {
      let tree: ReactNode = null
      const Capture = () => <>{(tree = Choices({ towns: [], topics, words: '', on, onPick }))}</>
      wrap(<Capture />)
      ;(all(tree, (p) => p.testid === 'reels-topic')[0]!.props.onPress as () => void)()
    }
    press(null)
    expect(onPick).toHaveBeenLastCalledWith({ kind: 'topic', value: 'data-center' })
    press({ kind: 'topic', value: 'data-center' })
    expect(onPick).toHaveBeenLastCalledWith(undefined)
    const html = wrap(<Choices towns={[]} topics={topics} words="" on={{ kind: 'topic', value: 'parking' }} onPick={onPick} />)
    expect(words(html)).toContain('Data center 6 clips')
    expect(words(html)).toContain('Parking 1 clip')
    expect(/aria-pressed="true"[^>]*>.*?Parking/.test(html)).toBe(true)
  })
  it('a phone gets the first topics and a way to all of them, never hiding the one that is on (#5834)', () => {
    const topics = Array.from({ length: 9 }, (_, i) => ({ slug: `t${i}`, name: `Topic ${i}`, moments: 9 - i }))
    const html = wrap(<Choices towns={[]} topics={topics} words="" on={{ kind: 'topic', value: 't8' }} onPick={() => {}} />)
    expect(html).toContain('All 9 topics')
    expect(html.match(/<li class="hidden lg:block/g)).toHaveLength(4)
    expect(html).not.toContain('overflow-x-auto')
  })
  it('a town with no meeting page to open plays its own clips', () => {
    const town: TownCount = { jurisdiction_name: 'Testville', jurisdiction_id: 'testville_1', state_code: 'AL', state: 'Alabama', moments: 3, meetings: 2, latest_meeting_id: null, latest_video_id: 'abcdefghijk' }
    const qc = new QueryClient()
    qc.setQueryData(['reels', 'overview'], { kinds: ['decision', 'topic'], total: 3, places: [], meetings: 9, first_date: '2025-01-27', latest_date: '2026-01-02', themes: [], topics: [], towns: [town] } satisfies ReelsOverview)
    const onChoose = vi.fn()
    const onTown = vi.fn()
    let tree: ReactNode = null
    const Capture = () => <>{(tree = AllTowns({ tab: 'map', onTown, onChoose, currentId: '', onPlay: () => {} }))}</>
    wrap(<Capture />, qc)
    const list = all(tree, (p) => 'towns' in p && 'onTown' in p)[0]!
    const rows = (list.type as (props: Props) => ReactNode)(list.props)
    ;(all(rows, (p) => p['data-testid'] === 'map-town')[0]!.props.onClick as () => void)()
    expect(onChoose).toHaveBeenCalledWith({ kind: 'place', value: 'testville_1' })
    expect(onTown).not.toHaveBeenCalled()
  })
})

describe('what is asked for', () => {
  const asked = () => vi.mocked(api.get).mock.calls[vi.mocked(api.get).mock.calls.length - 1]!
  it('the list and the overview ask for the same kinds, so their totals are the same number', async () => {
    await fetchReels({ limit: 12, offset: 0 })
    expect(asked()).toEqual(['/reels', { params: expect.objectContaining({ kinds: 'decision,topic,viral,side' }) }])
    await fetchReels({ topic: 'data-center' })
    expect(asked()[1]).toEqual({ params: expect.objectContaining({ kinds: 'decision,topic,viral,side', topic: 'data-center' }) })
    await fetchReelsOverview()
    expect(asked()).toEqual(['/reels/overview', { params: { kinds: 'decision,topic,viral,side' } }])
    // The reader's towns, in both: one number for one list (#5710).
    await fetchReels({ place: ['a_1', 'b_2'] })
    expect(asked()[1]).toEqual({ params: expect.objectContaining({ kinds: 'decision,topic,viral,side', place: ['a_1', 'b_2'] }) })
    await fetchReelsOverview({ places: ['a_1', 'b_2'] })
    expect(asked()[1]).toEqual({ params: { kinds: 'decision,topic,viral,side', place: ['a_1', 'b_2'] } })
  })
  it('one meeting is its decisions, in its map and in “Play all”', async () => {
    await fetchReels({ meeting: 5 })
    expect(asked()[1]).toEqual({ params: expect.objectContaining({ kinds: 'decision', meeting: 5 }) })
    await fetchMeetingMap(5)
    expect(asked()).toEqual(['/reels/meetings/5'])
  })
})
