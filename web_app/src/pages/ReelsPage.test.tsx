// @vitest-environment node
// Every record here is a test stand-in.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fetchReels, type ReelClip } from '../api/reels'
import ReelStage from '../components/reels/ReelStage'
import { feedQuery, followQuery, type ReelSource } from '../components/reels/useReels'
import { reelFromClip } from '../utils/reels'
import { routeMeta } from '../utils/routeMeta'
import ReelsPage from './ReelsPage'

const reader = vi.hoisted(() => ({ signedIn: false, follows: [] as unknown[], pending: false, failed: false }))
vi.mock('../api/reels', () => ({ fetchReels: vi.fn() }))
vi.mock('../components/feed/useReaderFollows', () => ({ useReaderFollows: () => reader }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ login: () => {} }) }))
vi.mock('../hooks/useOfferedProviders', () => ({ useOfferedProviders: () => [] }))
vi.mock('../components/SiteHeader', () => ({ default: () => null }))
vi.mock('../components/AuthErrorBanner', () => ({ default: () => null }))
vi.mock('../instrumentation', () => ({ tracer: { startSpan: () => ({ end: () => {} }) } }))

const clip: ReelClip = {
  event_decision_id: 'd1', event_meeting_id: 5, video_id: 'abcdefghijk', start_seconds: 10, end_seconds: 50,
  headline: 'Council approves a test item', outcome: 'Approved', vote_yes: 4, vote_no: 1, jurisdiction_id: 'testville_1',
  jurisdiction_name: 'Testville city', state_code: 'AL', body_name: 'City Council', meeting_date: null,
}
const list = (items: ReelClip[]) => ({ items, total: items.length, limit: 12, offset: 0 })

const wrap = (qc: QueryClient, url: string, node: React.ReactNode) =>
  renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>{node}</MemoryRouter>
    </QueryClientProvider>,
  )
const draw = (over: Partial<ReelClip> = {}, playing = false) =>
  wrap(new QueryClient(), '/reels', <ReelStage reel={reelFromClip({ ...clip, ...over })!} playing={playing} following={false} onPlay={() => {}} onAction={() => {}} />)

/** The Following tab with the given follows, each already answered with `items`. */
async function following(follows: ReelSource[], items: ReelClip[] = []) {
  reader.signedIn = true
  reader.follows = follows
  vi.mocked(fetchReels).mockResolvedValue(list(items))
  const qc = new QueryClient()
  for (const f of follows) await qc.prefetchQuery(followQuery(f))
  return wrap(qc, '/reels?tab=following', <ReelsPage />)
}

beforeEach(() => {
  Object.assign(reader, { signedIn: false, follows: [], pending: false, failed: false })
  vi.mocked(fetchReels).mockReset()
})

describe('/reels', () => {
  it('is a route with its own title', () => {
    expect(readFileSync(new URL('../App.tsx', import.meta.url), 'utf8')).toContain('path="/reels"')
    expect(routeMeta('/reels').page).toBe('Reels')
  })
  it('shows a served clip with its place, body and a headline that opens the decision', async () => {
    vi.mocked(fetchReels).mockResolvedValue(list([clip]))
    const qc = new QueryClient()
    await qc.prefetchInfiniteQuery(feedQuery)
    const html = wrap(qc, '/reels', <ReelsPage />)
    expect(fetchReels).toHaveBeenCalledWith({ limit: 12, offset: 0 })
    expect(html).toContain('Testville, AL')
    expect(html).toContain('City Council')
    expect(html).toMatch(/href="\/decisions\/d1"[^>]*>AI summary: Council approves a test item</)
    expect(html).toContain('href="/meetings/5?t=10"')
  })
  it('shows the outcome, with a tally only when both counts are recorded', () => {
    expect(draw()).toContain('aria-label="Outcome: Approved, 4 to 1"')
    expect(draw()).toContain('4–1')
    const one = draw({ vote_no: null })
    expect(one).toContain('aria-label="Outcome: Approved"')
    expect(one).not.toContain('4–')
    expect(draw({ outcome: null })).not.toContain('reel-outcome')
  })
  it('loads no player until Play, then plays the clip’s start to end', () => {
    expect(draw()).not.toContain('<iframe')
    expect(draw({}, true)).toContain('start=10&amp;end=50')
  })
  it('follows the clip’s town, and says that turns its weekly email on', () => {
    const html = draw()
    expect(html).toContain('aria-label="Skip: not interested"')
    expect(html).toContain('aria-label="Follow Testville"')
    expect(html).toContain('right to follow Testville (turns on its weekly email)')
  })
  it('has no follow button, and a shorter hint, for a clip with no town id', () => {
    const html = draw({ jurisdiction_id: null })
    expect(html).not.toContain('Follow Testville')
    expect(html).toContain('Swipe left to skip · up for next')
  })
  it('asks a signed-out or unfollowing reader to follow a town on the Following tab', async () => {
    const words = 'Follow a town to fill this tab. Tap the check on a clip under For you.'
    expect(wrap(new QueryClient(), '/reels?tab=following', <ReelsPage />)).toContain(words)
    expect(await following([])).toContain(words)
  })
  it('says so when the followed towns and topics have no clips', async () => {
    const html = await following([{ target_type: 'place', target_id: 'testville_1' }, { target_type: 'topic', target_id: 'test-topic' }])
    expect(html).toContain('No clips yet from the towns and topics you follow.')
    expect(fetchReels).toHaveBeenCalledWith({ place: 'testville_1', limit: 12 })
    expect(fetchReels).toHaveBeenCalledWith({ topic: 'test-topic', limit: 12 })
  })
  it('takes an unknown followed topic as no clips, and any other failure as a failure', async () => {
    vi.mocked(fetchReels).mockRejectedValue({ response: { status: 404 } })
    await expect(followQuery({ target_type: 'topic', target_id: 'gone' }).queryFn()).resolves.toEqual([])
    vi.mocked(fetchReels).mockRejectedValue({ response: { status: 503 } })
    await expect(followQuery({ target_type: 'topic', target_id: 'gone' }).queryFn()).rejects.toBeTruthy()
  })
})
