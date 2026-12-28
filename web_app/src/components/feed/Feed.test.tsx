// @vitest-environment node
// The feed lists what the reader follows. Every record here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
vi.mock('../../instrumentation', () => ({ tracer: { startSpan: () => ({ end: () => {} }) } }))
// The cards read the reader's follows for their Follow button (#5479); this reader is signed out.
vi.mock('./useReaderFollows', () => ({ useReaderFollows: () => ({ signedIn: false, follows: [], pending: false, failed: false }) }))

import type { MeetingHighlightsData } from '../../hooks/useMeetingHighlights'
import { feedScope, type FeedSource } from '../../utils/feed'
import Feed from './Feed'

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

function draw(query: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['feed', 'topic', 7, 10], [
    { key: 'f', date: followed.date, place: 'Testville, AL', body: null, headline: followed.title, summary: null, excerpt: followed.excerpt, excerptLabel: 'Data centers', outcome: null, note: null, videoId: followed.video_id, startSeconds: 90, meetingUrl: '/meetings/video/abcdefghijk?t=90', decisionUrl: null, decisionId: null, placeId: null, townName: null, stateCode: null },
  ])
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
