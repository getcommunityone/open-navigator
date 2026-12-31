// @vitest-environment node
// Desktop & mobile Reels search (#5834): full-width sidebar + picture-card grid, own towns first, in-search topic toggle,
// dark scrollbars, no sideways topic scroll, and no unlabeled raw start timestamp on clip cards.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import type { ReelsOverview } from '../../api/reelMap'
import type { ReelClip } from '../../api/reels'
import ReelSearch from './ReelSearch'
import { activeSearchChoice, toggleSearchTopic } from './reelSearchHelpers'
import { choiceFeed, followQuery } from './useReels'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))

const clip = (id: string, over: Partial<ReelClip> = {}): ReelClip => ({
  reel_id: id,
  kind: 'topic',
  event_decision_id: null,
  event_meeting_id: null,
  video_id: 'abcdefghijk',
  player: 'youtube',
  media_url: null,
  start_seconds: 3020, // 50:20 — must NOT appear as an unlabeled raw timestamp on search cards
  end_seconds: 3080,
  headline: 'Zoning & housing',
  jurisdiction_id: 'tuscaloosa_0177256',
  jurisdiction_name: 'Tuscaloosa city',
  state_code: 'AL',
  state: 'Alabama',
  body_name: 'City Council',
  meeting_date: '2026-12-01',
  topics: [{ slug: 'housing', name: 'Housing' }],
  topic_mentions: 5,
  matched_phrases: ['housing'],
  ...over,
})

const overview: ReelsOverview = {
  kinds: ['decision', 'topic'],
  total: 24482,
  places: [],
  meetings: 1400,
  first_date: '2025-01-01',
  latest_date: '2026-12-30',
  themes: [],
  towns: [],
  topics: Array.from({ length: 15 }, (_, i) => ({
    slug: `topic-${i + 1}`,
    name: `Topic ${i + 1}`,
    moments: 100 - i,
  })),
}

const renderSearch = (qc: QueryClient, props: Partial<Parameters<typeof ReelSearch>[0]> = {}) =>
  renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <ReelSearch currentId="" onPlay={() => {}} onClose={() => {}} {...props} />
      </MemoryRouter>
    </QueryClientProvider>,
  )

describe('in-search topic toggle helpers (#5834)', () => {
  it('selects a topic on first press and clears it on second press', () => {
    expect(toggleSearchTopic(null, 'housing')).toBe('housing')
    expect(toggleSearchTopic('housing', 'housing')).toBeNull()
    expect(toggleSearchTopic('housing', 'zoning')).toBe('zoning')
  })

  it('prefers an active topic filter over empty text and uses q when typing without a topic', () => {
    expect(activeSearchChoice('', null)).toBeNull()
    expect(activeSearchChoice('', 'housing')).toEqual({ kind: 'topic', value: 'housing' })
    expect(activeSearchChoice('water', null)).toEqual({ kind: 'q', value: 'water' })
    expect(activeSearchChoice('wa', 'housing')).toEqual({ kind: 'topic', value: 'housing' })
  })
})

describe('desktop & mobile Reels search layout (#5834)', () => {
  it('uses desktop two-column sidebar + picture-card grid, dark scrollbars, no sideways scroll, and omits raw 50:20 timestamp', () => {
    const qc = new QueryClient()
    qc.setQueryData(['reels', 'overview'], overview)
    qc.setQueryData(choiceFeed(null).queryKey, {
      pages: [{ items: [clip('c1')], total: 24482, kinds: ['decision', 'topic'], limit: 12, offset: 0 }],
      pageParams: [0],
    })
    const html = renderSearch(qc)
    // Two-column desktop layout + dark scrollbars + no sideways-scrolling topic row.
    expect(html).toContain('lg:flex lg:gap-6 lg:overflow-hidden')
    expect(html).toContain('lg:w-72 lg:shrink-0 lg:overflow-y-auto')
    expect(html).toContain('[color-scheme:dark]')
    expect(html).not.toContain('overflow-x-auto')
    // Wrapped topics on phone + toggle for >12 topics so every topic is reachable without sideways scroll.
    expect(html).toContain('flex-wrap')
    expect(html).toContain('Show all 15 topics')
    // Picture card grid (not single narrow list), with no unlabeled 50:20 start timestamp.
    expect(html).toContain('grid-cols-1')
    expect(html).toContain('data-testid="search-clip-card"')
    expect(html).not.toContain('50:20')
    expect(html).not.toContain('Plays from')
  })

  it('shows the reader’s own towns first when nothing is typed, named, with Clips from everywhere one press away', () => {
    const qc = new QueryClient()
    qc.setQueryData(['reels', 'overview'], overview)
    const tuscaloosa = { id: 'tuscaloosa_0177256', name: 'Tuscaloosa, AL', town: true }
    const mb = { id: 'mountain_brook_0151696', name: 'Mountain Brook, AL', town: true }
    qc.setQueryData(followQuery({ target_type: 'place', target_id: tuscaloosa.id }).queryKey, {
      items: [clip('t1', { headline: 'Tuscaloosa water plan' })],
      total: 42,
      kinds: ['decision', 'topic'],
      limit: 12,
      offset: 0,
    })
    qc.setQueryData(followQuery({ target_type: 'place', target_id: mb.id }).queryKey, {
      items: [clip('m1', { headline: 'Mountain Brook park lighting', jurisdiction_name: 'Mountain Brook city' })],
      total: 18,
      kinds: ['decision', 'topic'],
      limit: 12,
      offset: 0,
    })
    qc.setQueryData(choiceFeed(null).queryKey, {
      pages: [{ items: [clip('a1', { headline: 'Atlanta highway', jurisdiction_name: 'Atlanta city', state_code: 'GA' })], total: 24482, kinds: ['decision', 'topic'], limit: 12, offset: 0 }],
      pageParams: [0],
    })
    const html = renderSearch(qc, { everywhere: true, own: [tuscaloosa, mb] })
    expect(html).toContain('data-testid="reels-everywhere"')
    expect(html).toContain('Clips from your 2 towns')
    expect(html).toContain('Tuscaloosa water plan')
    expect(html).toContain('Mountain Brook park lighting')
    expect(html).not.toContain('Atlanta highway')
  })

  it('filters in place when a topic is active and shows Play all for that topic', () => {
    const qc = new QueryClient()
    qc.setQueryData(['reels', 'overview'], overview)
    qc.setQueryData(choiceFeed({ kind: 'topic', value: 'topic-1' }).queryKey, {
      pages: [{ items: [clip('t1', { headline: 'Topic 1 discussion' })], total: 100, kinds: ['decision', 'topic'], limit: 12, offset: 0 }],
      pageParams: [0],
    })
    const html = renderSearch(qc, { initialTopic: 'topic-1' })
    expect(html).toContain('aria-pressed="true"')
    expect(html).toContain('Topic 1 discussion')
    expect(html).toContain('Play all 100')
  })
})
