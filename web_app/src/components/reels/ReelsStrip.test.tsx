import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import ReelsStrip, { ReelsStripView, STRIP_ASKS, STRIP_CLIPS, STRIP_SCOPE, clipOutcome, reelsAllLabel, stripQuery, stripState, variedClips } from './ReelsStrip'
import { fetchReels, type ReelClip } from '../../api/reels'
import HomeTiles from '../home/HomeTiles'
import type { Reel } from '../../utils/reels'

vi.mock('../../api/reels', () => ({ fetchReels: vi.fn(async () => ({ items: [], total: 0, limit: 40, offset: 0 })) }))

// Test values only: none of this is served.
const reel = (n: number, over: Partial<Reel> = {}): Reel => ({
  id: `d${n}`,
  meetingId: n,
  videoId: `vid0000000${n}`.slice(0, 11),
  start: 10,
  end: 40,
  headline: `Council votes on test item ${n}`,
  outcome: 'Approved',
  voteYes: 4,
  voteNo: 1,
  theme: null,
  summary: null,
  jurisdictionId: 'testville_0100000',
  stateCode: 'AL',
  townName: 'Testville',
  place: 'Testville, AL',
  bodyName: 'Testville City Council',
  date: '2026-12-01',
  meetingUrl: `/meetings/m${n}?t=10`,
  decisionUrl: `/decisions/d${n}`,
  ...over,
})

const draw = (reels: Reel[], total = 2325, pending = false) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <ReelsStripView reels={reels} total={total} pending={pending} />
    </MemoryRouter>,
  )

/** The class of the element that carries a test id, whichever side of the id React wrote it. */
const classOf = (html: string, testId: string) =>
  html.match(new RegExp(`<[^>]*data-testid="${testId}"[^>]*>`))?.[0].match(/class="([^"]*)"/)?.[1] ?? ''

describe('reelsAllLabel', () => {
  it('shows the count the API gave, with a thousands comma', () => {
    expect(reelsAllLabel(2325)).toBe('See all (2,325)')
    expect(reelsAllLabel(17)).toBe('See all (17)')
  })

  it('shows no number it was not given: never a zero, never a guess', () => {
    expect(reelsAllLabel(null)).toBe('See all')
    expect(reelsAllLabel(0)).toBe('See all')
  })
})

describe('variedClips: one long meeting can fill the newest page by itself (#5532)', () => {
  const at = (n: number, place: string) => reel(n, { place })

  it('takes the newest clip of each place first, in the order given', () => {
    const clips = [at(1, 'A'), at(2, 'A'), at(3, 'B'), at(4, 'A'), at(5, 'C'), at(6, 'D'), at(7, 'E')]
    expect(variedClips(clips).map((r) => r.id)).toEqual(['d1', 'd3', 'd5', 'd6'])
  })

  it('fills up with the other clips when there are too few places', () => {
    expect(variedClips([at(1, 'A'), at(2, 'A'), at(3, 'B'), at(4, 'A')]).map((r) => r.id)).toEqual(['d1', 'd3', 'd2', 'd4'])
    expect(variedClips([at(1, 'A')]).map((r) => r.id)).toEqual(['d1'])
    expect(variedClips([])).toEqual([])
  })
})

describe('clipOutcome', () => {
  it('adds the tally only when the record has both counts', () => {
    expect(clipOutcome({ outcome: 'Approved', voteYes: 4, voteNo: 1 })).toBe('Approved 4–1')
    expect(clipOutcome({ outcome: 'Deferred', voteYes: null, voteNo: null })).toBe('Deferred')
    expect(clipOutcome({ outcome: 'Approved', voteYes: 4, voteNo: null })).toBe('Approved')
  })

  it('is null when the record has no outcome: a tally alone is never shown', () => {
    expect(clipOutcome({ outcome: null, voteYes: 4, voteNo: 1 })).toBeNull()
  })
})

describe('the strip of clips in the feed (#5487, #5532)', () => {
  const html = draw(Array.from({ length: 4 }, (_, i) => reel(i + 1)))

  it('is drawn at every width, with its clips and the link to all of them', () => {
    expect(classOf(html, 'home-reels-strip')).not.toBe('')
    expect(classOf(html, 'home-reels-strip')).not.toMatch(/hidden/)
    expect(html.split('href="/reels?reel=').length - 1).toBe(4)
    expect(html).toMatch(/<a[^>]*data-testid="home-reels-all"[^>]*href="\/reels"|<a[^>]*href="\/reels"[^>]*data-testid="home-reels-all"/)
    expect(html).toContain('See all (2,325)')
    expect(html).not.toContain('target="_blank"')
    // A finger can hit it (44 px).
    expect(classOf(html, 'home-reels-all')).toContain('min-h-[44px]')
  })

  it('names the national scope beside its count', () => {
    expect(STRIP_SCOPE).toContain('National')
    expect(html).toContain(STRIP_SCOPE)
  })

  it('draws every clip as one link to that clip on Reels, with its still picture and place, named for a screen reader', () => {
    expect(html).toContain('href="/reels?reel=d3"')
    expect(html).toContain('https://i.ytimg.com/vi/vid00000001/hqdefault.jpg')
    // The words on the clip come first in its name (WCAG 2.5.3).
    expect(html).toContain('aria-label="Testville, AL, Clip: AI summary: Council votes on test item 3, Approved 4–1"')
    expect(html.split('loading="lazy"').length - 1).toBe(4)
  })

  it('leaves out an outcome and a place the record lacks', () => {
    const bare = draw([reel(1, { outcome: null, voteYes: null, voteNo: null, place: '', townName: null })])
    expect(bare).not.toContain('Approved')
    expect(bare).not.toContain('Testville')
    expect(bare).toContain('aria-label="Clip: AI summary: Council votes on test item 1"')
  })

  it('keeps its room while the clips load, with no number, so the cards under it don’t move', () => {
    const waiting = draw([], 0, true)
    expect(waiting.split('aspect-[3/4]').length - 1).toBe(STRIP_CLIPS)
    expect(waiting).toContain('See all')
    expect(waiting).not.toMatch(/\(\d/)
  })

  it('draws nothing with no clip: no heading, no empty box, no count', () => {
    expect(draw([], 0)).toBe('')
  })
})

describe('the request', () => {
  // A served clip, as GET /api/reels gives it. Test values only.
  const clip = (n: number): ReelClip => ({
    event_decision_id: `d${n}`, event_meeting_id: n, video_id: `abcdefghij${n}`, start_seconds: 10, end_seconds: 50,
    headline: `Council votes on test item ${n}`, outcome: 'Approved', vote_yes: 4, vote_no: 1, jurisdiction_id: 'testville_1',
    jurisdiction_name: 'Testville city', state_code: 'AL', state: 'Alabama', body_name: 'City Council', meeting_date: '2026-01-02',
  })
  const page = (client: QueryClient) =>
    renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <ReelsStrip />
          <HomeTiles town={null} placeId={undefined} photo={null} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
  const filled = (items: ReelClip[], total: number) => {
    const client = new QueryClient()
    client.setQueryData(stripQuery.queryKey, { items, total, limit: STRIP_ASKS, offset: 0 })
    return client
  }

  it('asks for more clips than it shows, to choose them from different places', async () => {
    await stripQuery.queryFn()
    expect(fetchReels).toHaveBeenCalledWith({ limit: STRIP_ASKS })
    expect(STRIP_ASKS).toBeGreaterThan(STRIP_CLIPS)
  })

  it('the strip and the Reels tile read one answer, so their counts are the same number (#5103)', () => {
    const client = filled([clip(1), clip(2), clip(3)], 2325)
    const html = page(client)
    expect(html.split('href="/reels?reel=').length - 1).toBe(3)
    expect(html).toContain('See all (2,325)')
    expect(html).toContain('2,325 clips from public meetings')
    // One key, so one request for the two of them.
    expect(client.getQueryCache().getAll().filter((q) => q.queryKey[0] === 'reels')).toHaveLength(1)
  })

  it('draws neither when the answer has no clip', () => {
    const html = page(filled([], 0))
    expect(html).not.toContain('home-reels-strip')
    expect(html).not.toContain('home-tile-reels')
  })

  it('draws no strip when none of the clips can be played', () => {
    expect(page(filled([{ ...clip(1), end_seconds: 12 }], 1))).not.toContain('home-reels-strip')
  })

  it('after a failed request there is no answer: a total of 0 and no clip, so no strip', () => {
    // A request that has ended with no answer, as a failed load leaves it.
    const failed = stripState(undefined, false)
    expect(failed).toEqual({ reels: [], total: 0, pending: false })
    expect(draw(failed.reels, failed.total, failed.pending)).toBe('')
    // The same call with an answer draws it: the check above is not passing on a missing feature.
    const loaded = stripState({ items: [clip(1)], total: 17, limit: STRIP_ASKS, offset: 0 }, false)
    expect(draw(loaded.reels, loaded.total)).toContain('See all (17)')
  })
})
