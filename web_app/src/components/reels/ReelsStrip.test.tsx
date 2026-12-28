import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import ReelsStrip, { ReelsStripView, STRIP_CLIPS, STRIP_SCOPE, clipOutcome, reelsAllLabel, stripQuery } from './ReelsStrip'
import { fetchReels, type ReelClip } from '../../api/reels'
import type { Reel } from '../../utils/reels'

vi.mock('../../api/reels', () => ({ fetchReels: vi.fn(async () => ({ items: [], total: 0, limit: 8, offset: 0 })) }))

// Test values only: none of this is served.
const reel = (n: number, over: Partial<Reel> = {}): Reel => ({
  id: `d${n}`,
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

const draw = (layout: 'row' | 'column', reels: Reel[], total = 2325) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <ReelsStripView layout={layout} reels={reels} total={total} />
    </MemoryRouter>,
  )

describe('reelsAllLabel', () => {
  it('shows the count the API gave, with a thousands comma', () => {
    expect(reelsAllLabel(2325)).toBe('See all (2,325)')
    expect(reelsAllLabel(17)).toBe('See all (17)')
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

describe('the clips row under the band (#5487)', () => {
  const reels = Array.from({ length: STRIP_CLIPS }, (_, i) => reel(i + 1))
  const html = draw('row', reels)

  it('is drawn below 1200px only, and says what it covers', () => {
    expect(html).toContain('data-testid="home-reels-row"')
    expect(html).toContain('min-[1200px]:hidden')
    expect(html).toContain(STRIP_SCOPE)
    expect(html).toContain('>Watch Reels</h2>')
  })

  it('links to all the clips with the real count', () => {
    expect(html).toMatch(/<a[^>]*data-testid="home-reels-all"[^>]*href="\/reels"|<a[^>]*href="\/reels"[^>]*data-testid="home-reels-all"/)
    expect(html).toContain('See all (2,325)')
  })

  it('draws every clip as one link to that clip on Reels, with its still picture, outcome, place and headline', () => {
    expect(html.split('href="/reels?reel=').length - 1).toBe(STRIP_CLIPS)
    expect(html).toContain('href="/reels?reel=d3"')
    expect(html).toContain('https://i.ytimg.com/vi/vid00000001/hqdefault.jpg')
    expect(html).toContain('Approved 4–1')
    expect(html).toContain('Testville, AL')
    expect(html).toContain('Council votes on test item 3')
    expect(html).toContain('aria-label="Clip: AI summary: Council votes on test item 3, Approved 4–1, Testville, AL"')
  })

  it('says the headlines are AI summaries', () => {
    expect(html).toContain('Headlines are AI summaries of the meeting record.')
  })

  it('loads the pictures only when they come into view, and scrolls inside the row, not the page', () => {
    expect(html.split('loading="lazy"').length - 1).toBe(STRIP_CLIPS)
    expect(html).toContain('overflow-x-auto')
  })

  it('leaves out an outcome and a place the record lacks', () => {
    const bare = draw('row', [reel(1, { outcome: null, voteYes: null, voteNo: null, place: '', townName: null })])
    expect(bare).not.toContain('Approved')
    expect(bare).not.toContain('Testville')
    expect(bare).toContain('aria-label="Clip: AI summary: Council votes on test item 1"')
  })
})

describe('the clips card in the right column', () => {
  const html = draw('column', Array.from({ length: STRIP_CLIPS }, (_, i) => reel(i + 1)))

  it('is drawn from 1200px only, with three clips and the same link to all', () => {
    expect(html).toMatch(/<section class="hidden [^"]*min-\[1200px\]:block[^"]*"[^>]*data-testid="home-reels-column"/)
    expect(html.split('href="/reels?reel=').length - 1).toBe(3)
    expect(html).toContain('See all (2,325)')
  })
})

describe('the clips card says what it covers too', () => {
  it('names the national scope beside its count', () => {
    expect(draw('column', [reel(1)])).toContain(STRIP_SCOPE)
  })
})

describe('no clips', () => {
  it('draws nothing: no heading, no empty box, no count', () => {
    expect(draw('row', [], 0)).toBe('')
    expect(draw('column', [], 0)).toBe('')
  })
})

describe('while the clips load', () => {
  const wait = (layout: 'row' | 'column') =>
    renderToStaticMarkup(
      <MemoryRouter>
        <ReelsStripView layout={layout} reels={[]} total={0} pending />
      </MemoryRouter>,
    )

  it('the row holds its room, hidden from a screen reader, so the feed under it does not jump', () => {
    const html = wait('row')
    expect(html).toContain('data-testid="home-reels-wait"')
    expect(html).toContain('aria-hidden="true"')
    expect(html).toContain('min-[1200px]:hidden')
    expect(html).not.toContain('Watch Reels')
  })

  it('the card in the right column draws nothing until there is a clip', () => {
    expect(wait('column')).toBe('')
  })
})

describe('the request', () => {
  // A served clip, as GET /api/reels gives it. Test values only.
  const clip = (n: number): ReelClip => ({
    event_decision_id: `d${n}`, event_meeting_id: n, video_id: `abcdefghij${n}`, start_seconds: 10, end_seconds: 50,
    headline: `Council votes on test item ${n}`, outcome: 'Approved', vote_yes: 4, vote_no: 1, jurisdiction_id: 'testville_1',
    jurisdiction_name: 'Testville city', state_code: 'AL', state: 'Alabama', body_name: 'City Council', meeting_date: '2026-01-02',
  })
  const page = (client: QueryClient, layout: 'row' | 'column') =>
    renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <ReelsStrip layout={layout} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
  const filled = (items: ReelClip[], total: number) => {
    const client = new QueryClient()
    client.setQueryData(stripQuery.queryKey, { items, total, limit: STRIP_CLIPS, offset: 0 })
    return client
  }

  it('asks for eight clips', async () => {
    await stripQuery.queryFn()
    expect(fetchReels).toHaveBeenCalledWith({ limit: 8 })
    expect(STRIP_CLIPS).toBe(8)
  })

  it('draws both layouts from the one answer, with the total it gave', () => {
    const client = filled([clip(1), clip(2), clip(3), clip(4)], 2325)
    const row = page(client, 'row')
    const column = page(client, 'column')
    expect(row.split('href="/reels?reel=').length - 1).toBe(4)
    expect(column.split('href="/reels?reel=').length - 1).toBe(3)
    expect(row).toContain('See all (2,325)')
    expect(column).toContain('See all (2,325)')
    expect(row).toContain('Testville, AL')
  })

  it('draws nothing when the answer has no clip, or none that can be played', () => {
    expect(page(filled([], 0), 'row')).toBe('')
    expect(page(filled([{ ...clip(1), end_seconds: 12 }], 1), 'row')).toBe('')
  })

  it('holds the row while the answer is on its way', () => {
    expect(page(new QueryClient(), 'row')).toContain('data-testid="home-reels-wait"')
    expect(page(new QueryClient(), 'column')).toBe('')
  })
})
