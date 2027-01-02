// @vitest-environment node
// `/reels?reel=<id>` opens on that clip (#5998). Every record here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { ReelClip } from '../api/reels'
import { choiceFeed, linkedQuery } from '../components/reels/useReels'
import { readChoice } from '../utils/reelChoice'
import ReelsPage from './ReelsPage'

const get = vi.hoisted(() => vi.fn())
vi.mock('../lib/api', () => ({ default: { get, post: vi.fn() } }))
vi.mock('../components/feed/useReaderFollows', () => ({ useReaderFollows: () => ({ signedIn: false, follows: [], pending: false, failed: false }) }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ login: () => {} }) }))
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }) }))
vi.mock('../hooks/useOfferedProviders', () => ({ useOfferedProviders: () => [] }))
vi.mock('../components/SiteHeader', () => ({ default: () => null }))
vi.mock('../components/AuthErrorBanner', () => ({ default: () => null }))
vi.mock('../instrumentation', () => ({ tracer: { startSpan: () => ({ end: () => {} }) } }))

const clip = (id: string, headline: string): ReelClip => ({
  reel_id: id, kind: 'decision', event_decision_id: id, event_meeting_id: 5, video_id: 'abcdefghijk', player: 'youtube', start_seconds: 10, end_seconds: 50, headline,
  jurisdiction_id: 'testville_1', jurisdiction_name: 'Testville city', state_code: 'AL', body_name: 'City Council', meeting_date: '2026-01-02',
})
const FIRST = clip('first', 'The first clip of the list')
const FAR = clip('far', 'The clip the link names')
const GONE = 'The clip in this link is no longer here. These are other clips.'
const FAILED = 'The clip in this link could not be loaded right now. These are other clips.'

/** The page once its list is in, and the linked clip too when `answered`. `far` is what the API says for that clip. */
async function open(url: string, far: ReelClip | { status: number }, answered = true) {
  get.mockImplementation(async (path: string) => {
    if (path === '/reels') return { data: { items: [FIRST], total: 1, kinds: [], limit: 12, offset: 0 } }
    if ('status' in far) throw Object.assign(new Error('refused'), { response: { status: far.status } })
    return { data: far }
  })
  const qc = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } })
  const params = new URL(url, 'http://t').searchParams
  await qc.prefetchInfiniteQuery(choiceFeed(readChoice(params)))
  const id = params.get('reel')
  if (answered && id) await qc.prefetchQuery({ ...linkedQuery(id), retry: false })
  const html = renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>
        <ReelsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return { html, asked: get.mock.calls.map(([path]) => path as string) }
}

beforeEach(() => {
  get.mockReset()
})

describe('an address that names a clip', () => {
  it('opens on a clip that is not on the list’s first page', async () => {
    const { html, asked } = await open('/reels?reel=far', FAR)
    expect(asked).toContain('/reels/far')
    expect(html).toContain('The clip the link names')
    expect(html).not.toContain('The first clip of the list')
    expect(html).not.toContain('reels-lost')
  })
  it('plays nothing else while that clip is on its way', async () => {
    const { html } = await open('/reels?reel=far', FAR, false)
    expect(html).not.toContain('The first clip of the list')
    expect(html).not.toContain('The clip the link names')
    expect(html).toContain('the clips')
  })
  it.each([404, 422])('says so when we don’t serve it (%i), then plays the list', async (status) => {
    const { html } = await open('/reels?reel=far', { status })
    expect(html).toContain(GONE)
    expect(html).toContain('The first clip of the list')
  })
  it('does not call a failed load a clip that is gone', async () => {
    const { html } = await open('/reels?reel=far', { status: 503 })
    expect(html).toContain(FAILED)
    expect(html).not.toContain(GONE)
    expect(html).toContain('The first clip of the list')
  })
  it('adds no note when the list has the clip, and none to a chosen list, which keeps to its choice', async () => {
    expect((await open('/reels?reel=first', FAR, false)).html).toContain('The first clip of the list')
    const chosen = await open('/reels?theme=Parks&reel=far', FAR, false)
    expect(chosen.html).toContain('The first clip of the list')
    expect(chosen.html).not.toContain('The clip the link names')
  })
  it('sends the id as one part of the address', async () => {
    const { asked } = await open('/reels?reel=a%2Fb', { status: 404 })
    expect(asked).toContain('/reels/a%2Fb')
  })
})
