// @vitest-environment node
// One side of a decision is followed by the other (#6095). Every record here is a test stand-in.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { fetchReels, type ReelClip } from '../api/reels'
import ClipEnd from '../components/reels/ClipEnd'
import { choiceFeed } from '../components/reels/useReels'
import { choiceLabel, choiceParams, choiceQuery, readChoice } from '../utils/reelChoice'
import { otherSideOf, reelFromClip } from '../utils/reels'
import ReelsPage from './ReelsPage'

vi.mock('../api/reels', () => ({ fetchReels: vi.fn(), fetchReelsNear: vi.fn() }))
vi.mock('../components/feed/useReaderFollows', () => ({ useReaderFollows: () => ({ signedIn: false, follows: [], pending: false, failed: false }) }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ user: null, login: () => {} }) }))
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }) }))
vi.mock('../hooks/useOfferedProviders', () => ({ useOfferedProviders: () => [] }))
vi.mock('../components/SiteHeader', () => ({ default: () => null }))
vi.mock('../components/AuthErrorBanner', () => ({ default: () => null }))
vi.mock('../instrumentation', () => ({ tracer: { startSpan: () => ({ end: () => {} }) } }))

const clip = (side: 'for' | 'against', over: Partial<ReelClip> = {}): ReelClip => ({
  reel_id: `side-pool-${side}`, kind: 'side', event_decision_id: null, event_meeting_id: null, video_id: 'openpublica:abc', player: 'file',
  media_url: 'https://archive.org/download/a/a.mp4', start_seconds: side === 'for' ? 300 : 100, end_seconds: side === 'for' ? 380 : 160,
  headline: `Resident speaks ${side} the pool`, outcome: 'Pool stays shut', vote_yes: 4, vote_no: 5, decided_date: '2026-07-06',
  pair_id: 'pool', side, side_label: `${side === 'for' ? 'For' : 'Against'} the pool`, jurisdiction_id: 'testville_1',
  jurisdiction_name: 'Testville city', state_code: 'AL', body_name: 'Town Council', meeting_date: '2026-07-06', ...over,
})
const [against, forIt] = [reelFromClip(clip('against'))!, reelFromClip(clip('for'))!]

describe('the other side (#6095)', () => {
  it('comes next from either side, once', () => {
    expect(otherSideOf(against, [against, forIt], undefined, [])).toBe(forIt)
    expect(otherSideOf(forIt, [against, forIt], undefined, [])).toBe(against)
    // Just come from it: the two never go round in a circle.
    expect(otherSideOf(forIt, [against, forIt], against, [])).toBeNull()
    expect(otherSideOf(against, [against, forIt], undefined, [forIt.id])).toBeNull()
  })
  it('is none for any other clip, and while the pair is unread', () => {
    const plain = reelFromClip(clip('for', { kind: 'topic', pair_id: null, side: null }))!
    expect(otherSideOf(plain, [against, forIt], undefined, [])).toBeNull()
    expect(otherSideOf(against, [], undefined, [])).toBeNull()
    expect(otherSideOf(undefined, [against], undefined, [])).toBeNull()
  })

  it('is said on the card, with the side, the result, the vote and the date', async () => {
    const both = { items: [clip('against'), clip('for')], total: 2, kinds: [], limit: 12, offset: 0 }
    vi.mocked(fetchReels).mockResolvedValue(both)
    const qc = new QueryClient()
    await qc.prefetchInfiniteQuery(choiceFeed({ kind: 'side', value: 'side' }))
    expect(fetchReels).toHaveBeenCalledWith({ kinds: ['side'], limit: 12, offset: 0 })
    await qc.prefetchQuery({ queryKey: ['reels', 'pair', 'pool'], queryFn: () => both })
    const draw = (url: string) =>
      renderToStaticMarkup(
        <QueryClientProvider client={qc}>
          <MemoryRouter initialEntries={[url]}><ReelsPage /></MemoryRouter>
        </QueryClientProvider>,
      )
    const first = draw('/reels?kinds=side')
    expect(first).toContain('Against the pool')
    expect(first).toContain('Next: the other side')
    expect(first).toContain('aria-label="Outcome: Pool stays shut, 4 to 5"')
    expect(first).toContain('Decided Jul 6, 2026 · Town Council')
    expect(first).toContain('Both sides')
    expect(first).not.toContain('Summary')
    // Opened from the other end, the first is next.
    const second = draw('/reels?kinds=side&reel=side-pool-for')
    expect(second).toContain('For the pool')
    expect(second).toContain('Next: the other side')
  })

  it('plays as soon as this one ends', () => {
    const html = renderToStaticMarkup(<ClipEnd next={forIt} inMeeting otherSide onNext={() => {}} onKeep={() => {}} onAgain={() => {}} />)
    expect(html).toContain('Next, the other side:')
    expect(html).not.toContain('2 seconds')
  })

  it('takes the old player away: no two parts of the card share a key', () => {
    const source = readFileSync(new URL('../components/reels/ReelStage.tsx', import.meta.url), 'utf8')
    const box = source.slice(source.indexOf('data-testid="reel-player"'), source.indexOf('<ClipCaptions'))
    const keys = [...box.matchAll(/<(FileReelPlayer|iframe|ClipEnd)\s+key=\{([^}]*(?:\}`)?)\}/g)].map((m) => m[2])
    expect(keys.length).toBe(4)
    expect(keys[3]).not.toBe(keys[0])
  })

  it('has a list of its own, in the address', () => {
    const sides = { kind: 'side', value: 'side' } as const
    expect(readChoice(new URLSearchParams('kinds=side'))).toEqual(sides)
    expect(choiceParams(sides).toString()).toBe('kinds=side')
    expect(choiceQuery(sides)).toEqual({ kinds: ['side'] })
    expect(choiceLabel(sides, undefined)).toEqual({ kind: 'Clips', name: 'Both sides' })
  })
})
