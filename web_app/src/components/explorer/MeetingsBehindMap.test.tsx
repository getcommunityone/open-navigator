// @vitest-environment node
// The meetings behind the map's colours (#5597). Every town, meeting and passage here is a test stand-in: none is served.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import type { TopicDecision } from '../../api/topics'
import type { MeetingTopic } from '../../utils/meetingTopics'
import MeetingsBehindMap, { DECIDED_SHOWN, PAGE, decidedHere, type CountyGovernments } from './MeetingsBehindMap'

const topic: MeetingTopic = { slug: 'data-centers', label: 'Data centers', subject: 'a data center', mentioned: 'data centers' }
const plain = (html: string) => html.split(/<[^>]*>/).join('')
const meetings = (n: number, from = 0) =>
  Array.from({ length: n }, (_, i) => ({ video_id: `vid${String(from + i).padStart(8, '0')}`, title: `Testville City Council Meeting ${from + i}`, date: '2026-12-03', jurisdiction_name: 'Testville', state_code: 'AL' }))
const decision = (over: Partial<TopicDecision>): TopicDecision =>
  ({ decision_id: 'd1', source: 'youtube', contested: true, event_decision_id: 'd1', title: 'Rules for data centers adopted', outcome: 'Approved', jurisdiction_name: 'Testville', state_code: 'AL', meeting_date: '2026-05-11', decision_url: '/decisions/d1', relevance: 'on_topic', relevance_basis: 'test', ...over }) as TopicDecision

function draw(o: {
  items?: unknown[]
  total?: number | null
  panelCount?: number | null
  state?: string | null
  place?: string
  county?: CountyGovernments | null
  decisions?: TopicDecision[]
  available?: boolean
  ready?: boolean
}) {
  const state = o.state === undefined ? 'AL' : o.state
  const scope = o.county ? o.county.ids.join(',') : ''
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  if (o.items) qc.setQueryData(['counted-meetings', topic.slug, state ?? '', scope], { pages: [{ available: o.available ?? true, topic_id: 1, state_code: state, total: o.total ?? null, items: o.items }], pageParams: [0] })
  if (o.decisions) qc.setQueryData(['map-decisions', 1, state, o.county ? 300 : 60], { topic_id: 1, total: 0, on_topic_total: 0, in_passing_total: 0, on_topic: o.decisions, in_passing: [decision({ decision_id: 'passing', event_decision_id: 'passing', title: 'Budget approved', relevance: 'in_passing' })] })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <MeetingsBehindMap topic={topic} topicId={1} state={state} place={o.place ?? 'Alabama'} county={o.county} panelCount={o.panelCount} ready={o.ready} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('the meetings that mentioned the topic', () => {
  it('lists the newest ten with town, date and title, each opening our own page, and offers more', () => {
    const html = draw({ items: meetings(PAGE), total: 91, panelCount: 91 })
    expect(plain(html)).toContain('Meetings that mentioned data centers in Alabama: 91')
    const links = [...html.matchAll(/href="([^"]+)"/g)].map((m) => m[1]!)
    expect(links).toHaveLength(PAGE)
    expect(links.every((h) => h.startsWith('/meetings/video/'))).toBe(true)
    expect(plain(html)).toContain('Testville, AL · December 3, 2026')
    expect(html).toContain('>Show more</button>')
    expect(html).not.toContain('target="_blank"')
  })

  it('says so plainly when a meeting has no title, and links nothing we have no page for', () => {
    const html = draw({
      items: [
        { video_id: 'openpublica:abc123', title: null, date: '2026-12-03', jurisdiction_name: 'Testville', state_code: 'AL' },
        { video_id: 'granicus:testville.example:clip9', title: 'Planning Commission', date: null, jurisdiction_name: 'Testville', state_code: 'AL' },
      ],
      total: 2,
      panelCount: 2,
    })
    expect(html).toMatch(/href="\/meetings\/openpublica\/abc123"[^>]*><span[^>]*>Meeting in Testville<\/span>/)
    expect(plain(html)).toContain('Planning Commission')
    expect(html).not.toContain('granicus')
    expect(html.match(/<a /g)).toHaveLength(1)
    expect(html).not.toContain('Show more')
  })

  it('prints a number only when it is the panel’s own', () => {
    expect(plain(draw({ items: meetings(3), total: 18, panelCount: 6 }))).toContain('Meetings that mentioned data centers in Alabama')
    expect(plain(draw({ items: meetings(3), total: 18, panelCount: 6 }))).not.toMatch(/in Alabama: \d/)
    expect(plain(draw({ items: meetings(3), total: 18, panelCount: null }))).not.toMatch(/in Alabama: \d/)
  })

  it('shows the words that matched where we hold them, marked, and opens the meeting at that moment', () => {
    const [first, second] = meetings(2)
    const html = draw({ items: [{ ...first, excerpt: 'rules for a <mark>data center</mark> here ... ', start_seconds: 125.4 }, second], total: 2, panelCount: 2 })
    expect(html).toMatch(/<mark[^>]*>data center<\/mark>/)
    expect(html).toContain('href="/meetings/video/vid00000000?t=125"')
    expect(plain(html)).toContain('here …”')
    expect(html).toContain('href="/meetings/video/vid00000001"')
  })

  it('shows them for the whole country too', () => {
    const html = draw({ state: null, place: 'the United States', items: [{ ...meetings(1)[0], excerpt: 'a <mark>data center</mark> here' }], total: 1, panelCount: 1 })
    expect(html).toMatch(/<mark[^>]*>data center<\/mark>/)
  })

  it('says a mention is not a decision', () => {
    expect(plain(draw({ items: meetings(1), total: 1, panelCount: 1 }))).toContain('That doesn’t mean anything was decided.')
  })
})

describe('what was decided on the topic itself', () => {
  it('comes first, with its result, and opens our decision page', () => {
    const html = draw({ items: meetings(1), total: 1, panelCount: 1, decisions: [decision({ vote_yes: 5, vote_no: 0 })] })
    expect(html.indexOf('Decided in Alabama')).toBeGreaterThan(-1)
    expect(html.indexOf('Decided in Alabama')).toBeLessThan(html.indexOf('Meetings that mentioned'))
    expect(html).toContain('href="/decisions/d1"')
    expect(plain(html)).toContain('Approved, 5–0 vote')
  })

  it('has no heading when nothing on the topic was decided, whatever only mentions it', () => {
    const none = [[], [decision({ outcome: 'Information Provided' })], [decision({ outcome: 'Tabled' })], [decision({ outcome: null })]]
    for (const decisions of none) {
      const html = draw({ items: meetings(1), total: 1, panelCount: 1, decisions })
      expect(html).not.toContain('Decided')
      expect(html).not.toContain('/decisions/')
      expect(html).not.toContain('Budget approved')
    }
  })

  it('is at most three, newest first', () => {
    const many = ['2026-01-01', '2026-05-01', '2026-03-01', '2026-04-01'].map((meeting_date, i) => decision({ decision_id: `d${i}`, event_decision_id: `d${i}`, meeting_date }))
    expect(decidedHere(many, null).map((d) => d.meeting_date)).toEqual(['2026-05-01', '2026-04-01', '2026-03-01'])
    expect(decidedHere(many, null)).toHaveLength(DECIDED_SHOWN)
  })

  it('keeps to the open county’s own governments', () => {
    const county = { ids: ['testville_1'], names: new Set(['testville']) }
    const both = [decision({}), decision({ decision_id: 'far', event_decision_id: 'far', jurisdiction_name: 'Otherton' })]
    expect(decidedHere(both, county).map((d) => d.event_decision_id)).toEqual(['d1'])
  })
})

describe('a list with nothing to show', () => {
  it('says we hold none, for an area with no such meeting and for a county with no government on record', () => {
    const words = 'We hold no recorded meeting in Test County, Alabama that mentioned data centers.'
    expect(plain(draw({ items: [], total: 0, panelCount: 0, place: 'Test County, Alabama', county: { ids: ['a_1'], names: new Set() } }))).toContain(words)
    expect(plain(draw({ place: 'Test County, Alabama', county: { ids: [], names: new Set() }, panelCount: 0 }))).toContain(words)
  })

  it('says when the list itself is not available, and waits quietly while the county is worked out', () => {
    expect(plain(draw({ items: [], available: false }))).toContain('isn’t available right now')
    const waiting = draw({ ready: false })
    expect(waiting).toContain('data-loading')
    expect(waiting).not.toContain('We hold no')
  })
})
