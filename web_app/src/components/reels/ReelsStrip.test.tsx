import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import ReelsStrip, { ReelsStripView, STRIP_CLIPS, STRIP_SCOPE, WatchReelsLink, WatchReelsLinkView, clipOutcome, reelsAllLabel, reelsWatchLabel, stripQuery, stripState } from './ReelsStrip'
import { fetchReels, type ReelClip } from '../../api/reels'
import type { Reel } from '../../utils/reels'

vi.mock('../../api/reels', () => ({ fetchReels: vi.fn(async () => ({ items: [], total: 0, limit: 8, offset: 0 })) }))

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

const draw = (reels: Reel[], total = 2325) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <ReelsStripView reels={reels} total={total} />
    </MemoryRouter>,
  )

const link = (total: number, pending = false) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <WatchReelsLinkView total={total} pending={pending} />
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
})

describe('reelsWatchLabel (#5498)', () => {
  it('shows the count the API gave, with a thousands comma', () => {
    expect(reelsWatchLabel(2325)).toBe('Watch Reels (2,325)')
    expect(reelsWatchLabel(17)).toBe('Watch Reels (17)')
  })

  it('shows no number it was not given: never a zero, never a guess', () => {
    expect(reelsWatchLabel(null)).toBe('Watch Reels')
    expect(reelsWatchLabel(0)).toBe('Watch Reels')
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

describe('the link to Reels in the quotes heading (#5498)', () => {
  const html = link(2325)

  it('opens Reels in the same tab, with the real count', () => {
    expect(html).toMatch(/<a[^>]*href="\/reels"/)
    expect(html).toContain('data-testid="home-reels-watch"')
    expect(html).toContain('Watch Reels (2,325)')
    expect(html).not.toContain('target="_blank"')
  })

  it('is drawn at every width, and a finger can hit it (44 px)', () => {
    expect(classOf(html, 'home-reels-watch')).toContain('min-h-[44px]')
    expect(classOf(html, 'home-reels-watch')).not.toMatch(/hidden/)
  })

  it('shows no number while the count loads, and keeps its place so the heading does not jump', () => {
    const waiting = link(0, true)
    expect(waiting).toContain('data-testid="home-reels-watch"')
    expect(waiting).toContain('Watch Reels')
    expect(waiting).not.toMatch(/\(\d/)
  })

  it('is not drawn when we hold no clip or the load failed: no link to an empty page', () => {
    expect(link(0)).toBe('')
  })
})

describe('the clips card in the right column (#5487)', () => {
  const html = draw(Array.from({ length: 8 }, (_, i) => reel(i + 1)))

  it('is drawn from 1200px only, with three clips and the link to all', () => {
    expect(html).toMatch(/<section class="hidden [^"]*min-\[1200px\]:block[^"]*"[^>]*data-testid="home-reels-column"/)
    expect(html.split('href="/reels?reel=').length - 1).toBe(3)
    expect(html).toMatch(/<a[^>]*data-testid="home-reels-all"[^>]*href="\/reels"|<a[^>]*href="\/reels"[^>]*data-testid="home-reels-all"/)
    expect(html).toContain('See all (2,325)')
  })

  it('names the national scope beside its count', () => {
    expect(html).toContain(STRIP_SCOPE)
  })

  it('draws every clip as one link to that clip on Reels, with its still picture and place, named for a screen reader', () => {
    expect(html).toContain('href="/reels?reel=d3"')
    expect(html).toContain('https://i.ytimg.com/vi/vid00000001/hqdefault.jpg')
    expect(html).toContain('Testville, AL')
    expect(html).toContain('aria-label="Clip: AI summary: Council votes on test item 3, Approved 4–1, Testville, AL"')
    expect(html.split('loading="lazy"').length - 1).toBe(3)
  })

  it('leaves out an outcome and a place the record lacks', () => {
    const bare = draw([reel(1, { outcome: null, voteYes: null, voteNo: null, place: '', townName: null })])
    expect(bare).not.toContain('Approved')
    expect(bare).not.toContain('Testville')
    expect(bare).toContain('aria-label="Clip: AI summary: Council votes on test item 1"')
  })

  it('draws nothing with no clip: no heading, no empty box, no count', () => {
    expect(draw([], 0)).toBe('')
  })
})

describe('Home has no row of clips (#5498)', () => {
  it('the strip has one drawing, the column card: nothing is drawn below 1200px', () => {
    const html = draw([reel(1), reel(2)])
    expect(html).not.toContain('home-reels-row')
    expect(html).not.toContain('min-[1200px]:hidden')
    expect(html.split('<section').length - 1).toBe(1)
  })
})

describe('the request', () => {
  // A served clip, as GET /api/reels gives it. Test values only.
  const clip = (n: number): ReelClip => ({
    event_decision_id: `d${n}`, event_meeting_id: n, video_id: `abcdefghij${n}`, start_seconds: 10, end_seconds: 50,
    headline: `Council votes on test item ${n}`, outcome: 'Approved', vote_yes: 4, vote_no: 1, jurisdiction_id: 'testville_1',
    jurisdiction_name: 'Testville city', state_code: 'AL', state: 'Alabama', body_name: 'City Council', meeting_date: '2026-01-02',
  })
  const page = (client: QueryClient, what: 'card' | 'link') =>
    renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <MemoryRouter>{what === 'card' ? <ReelsStrip /> : <WatchReelsLink />}</MemoryRouter>
      </QueryClientProvider>,
    )
  const filled = (items: ReelClip[], total: number) => {
    const client = new QueryClient()
    client.setQueryData(stripQuery.queryKey, { items, total, limit: STRIP_CLIPS, offset: 0 })
    return client
  }

  it('asks for the three clips the card shows', async () => {
    await stripQuery.queryFn()
    expect(fetchReels).toHaveBeenCalledWith({ limit: 3 })
    expect(STRIP_CLIPS).toBe(3)
  })

  it('the card and the link read one answer, so their counts are the same number (#5103)', () => {
    const client = filled([clip(1), clip(2), clip(3)], 2325)
    const card = page(client, 'card')
    const watch = page(client, 'link')
    expect(card.split('href="/reels?reel=').length - 1).toBe(3)
    expect(card).toContain('See all (2,325)')
    expect(watch).toContain('Watch Reels (2,325)')
    expect(card).toContain('Testville, AL')
    // One key, so one request for the two of them.
    expect(client.getQueryCache().getAll()).toHaveLength(1)
  })

  it('draws no card when the answer has no clip, or none that can be played', () => {
    expect(page(filled([], 0), 'card')).toBe('')
    expect(page(filled([{ ...clip(1), end_seconds: 12 }], 1), 'card')).toBe('')
  })

  it('draws no link when the answer has no clip', () => {
    expect(page(filled([], 0), 'link')).toBe('')
  })

  it('after a failed request there is no answer: a total of 0 and no clip, so no link and no card', () => {
    // A request that has ended with no answer, as a failed load leaves it.
    const failed = stripState(undefined, false)
    expect(failed).toEqual({ reels: [], total: 0, pending: false })
    expect(link(failed.total, failed.pending)).toBe('')
    expect(draw(failed.reels, failed.total)).toBe('')
    // The same call with an answer draws both: the checks above are not passing on a missing feature.
    const loaded = stripState({ items: [clip(1)], total: 17, limit: 3, offset: 0 }, false)
    expect(link(loaded.total, loaded.pending)).toContain('Watch Reels (17)')
    expect(draw(loaded.reels, loaded.total)).toContain('See all (17)')
  })

  it('while the answer is on its way: no card, and the link without a number', () => {
    expect(page(new QueryClient(), 'card')).toBe('')
    const watch = page(new QueryClient(), 'link')
    expect(watch).toContain('data-testid="home-reels-watch"')
    expect(watch).not.toMatch(/\(\d/)
  })
})
