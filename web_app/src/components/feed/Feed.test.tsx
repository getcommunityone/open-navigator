// @vitest-environment node
// The feed lists what the reader follows. Every record here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
vi.mock('../../instrumentation', () => ({ tracer: { startSpan: () => ({ end: () => {} }) } }))
// The cards read the reader's follows for their Follow button (#5479); this reader is signed out unless a test says so.
const SIGNED_OUT = { signedIn: false, follows: [] as { target_type: string; target_id: string }[], pending: false, failed: false }
const reader = vi.hoisted(() => ({ value: null as unknown }))
vi.mock('./useReaderFollows', () => ({ useReaderFollows: () => reader.value ?? SIGNED_OUT }))
// The site's own Follow button, drawn as what the card tells it: what it asks the server is its own test's business.
vi.mock('../FollowTargetButton', () => ({
  default: (p: Record<string, unknown>) => (
    <button type="button" data-testid="follow" data-target={`${p.targetType}:${p.targetId}`} data-following={String(p.following)} />
  ),
}))

import type { MeetingHighlightsData } from '../../hooks/useMeetingHighlights'
import { feedScope, type FeedSource } from '../../utils/feed'
import { entryValueId, keepEntryValue, keptEntryValue } from '../../hooks/useEntryState'
import Feed, { FEED_SHOWN } from './Feed'
import type { FeedPost } from './posts'

const sources: FeedSource[] = [{ kind: 'topic', slug: 'data-centers', topicId: 7, name: 'Data centers' }]
const followed = {
  video_id: 'abcdefghijk',
  title: 'Followed meeting',
  date: '2026-01-02',
  city: 'Testville',
  state_code: 'AL',
  excerpt: 'the <mark>data center</mark> vote',
  start_seconds: 90,
}

const post: FeedPost = { key: 'f', date: followed.date, place: 'Testville, AL', body: null, headline: followed.title, summary: null, excerpt: followed.excerpt, excerptLabel: 'Data centers', outcome: null, note: null, videoId: followed.video_id, startSeconds: 90, meetingUrl: '/meetings/video/abcdefghijk?t=90', decisionUrl: null, decisionId: null, placeId: null, townName: null, stateCode: null }

afterEach(() => {
  reader.value = null
})

function draw(query: string, posts: FeedPost[] = [post]) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['feed', 'topic', 7, 10], posts)
  const params = new URLSearchParams(query)
  const html = renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <Feed scope={feedScope(params, sources)} params={params} highlights={{ lensById: {}, lensesPending: true } as unknown as MeetingHighlightsData} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return { html, keys: qc.getQueryCache().getAll().map((q) => q.queryKey.slice(0, 2).join(':')) }
}

describe('the feed filtered to followed topics', () => {
  it('names the topic, lists only its meetings with the matched words and the moment, and asks for no national list', () => {
    const { html, keys } = draw('')
    expect(html).toContain('Following · Data centers')
    expect(html).toContain('Followed meeting')
    expect(html).toContain('<mark')
    expect(html).toContain('Watch at 1:30')
    expect(keys).toEqual(['feed:topic'])
  })

  it('leaves the follows for the Latest pill, and the label says National', () => {
    const { html, keys } = draw('feed=latest')
    expect(html).toContain('Latest meetings · National')
    expect(html).not.toContain('Followed meeting')
    expect(keys).toContain('feed:all')
  })
})

describe('a card’s Follow, told what the reader follows from the page’s own list (#5479)', () => {
  const town = (key: string, placeId: string, townName: string): FeedPost => ({ ...post, key, placeId, townName, stateCode: 'AL' })

  it('is told a followed place is followed, and another is not; a followed topic is not a place', () => {
    reader.value = {
      signedIn: true,
      follows: [
        { target_type: 'place', target_id: 'testville_0100001' },
        { target_type: 'topic', target_id: 'otherville_0100002' },
      ],
      pending: false,
      failed: false,
    }
    const { html } = draw('', [town('a', 'testville_0100001', 'Testville'), town('b', 'otherville_0100002', 'Otherville')])
    expect(html).toContain('data-target="place:testville_0100001" data-following="true"')
    expect(html).toContain('data-target="place:otherville_0100002" data-following="false"')
  })

  it('signed out, no card is told it is followed', () => {
    const { html } = draw('', [town('a', 'testville_0100001', 'Testville')])
    expect(html).toContain('data-target="place:testville_0100001" data-following="false"')
  })
})

describe('Back returns the reader to the feed as they left it (#5496)', () => {
  const posts = (n: number): FeedPost[] => Array.from({ length: n }, (_, i) => ({ ...post, key: `p${i}`, headline: `Meeting number ${i + 1}` }))

  function back(key: string, loaded: Record<number, FeedPost[]>) {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    for (const [limit, list] of Object.entries(loaded)) qc.setQueryData(['feed', 'topic', 7, Number(limit)], list)
    const params = new URLSearchParams('')
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[{ pathname: '/', key }]}>
          <Feed scope={feedScope(params, sources)} params={params} highlights={{ lensById: {}, lensesPending: true } as unknown as MeetingHighlightsData} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    return { html, limits: qc.getQueryCache().getAll().map((q) => q.queryKey[3]) }
  }

  it('shows the cards "Show more" had loaded on that visit, so the card they opened is there', () => {
    keepEntryValue(entryValueId('visited', '/', FEED_SHOWN), 30)
    const { html, limits } = back('visited', { 30: posts(30) })
    expect(html.match(/<li>/g)).toHaveLength(30)
    expect(html).toContain('Meeting number 30')
    expect(limits).toEqual([30])
    expect(html).toContain('Show more')
  })

  it('starts a new visit with the first ten, and keeps that count for the visit as it is drawn', () => {
    const { html, limits } = back('new-visit', { 10: posts(10), 30: posts(30) })
    expect(html.match(/<li>/g)).toHaveLength(10)
    expect(html).not.toContain('Meeting number 11')
    expect(limits).toEqual([10, 30])
    expect(keptEntryValue(entryValueId('new-visit', '/', FEED_SHOWN))).toBe(10)
  })
})
