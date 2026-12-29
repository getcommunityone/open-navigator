import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import HomeQuotes, { HomeQuotesView, QUOTES_NOTE, QUOTES_SCOPE, SPEAKER_WORDS, quotePlace, quotesQuery } from './HomeQuotes'
import { fetchHomeQuotes, type HomeQuote } from '../../api/meetingQuotes'
import { stripQuery } from '../reels/ReelsStrip'

vi.mock('../../api/meetingQuotes', () => ({ fetchHomeQuotes: vi.fn(async () => ({ items: [], reason: 'no quotes yet' })) }))
vi.mock('../../api/reels', () => ({ fetchReels: vi.fn(async () => ({ items: [], total: 0, limit: 3, offset: 0 })) }))

// Test values only: none of this is served.
const quote = (n: number, over: Partial<HomeQuote> = {}): HomeQuote => ({
  meeting_reading_side_id: `side-${n}`,
  quote: `Test quote number ${n} about the cameras on our street.`,
  side: n % 2 === 1 ? 'for' : 'against',
  side_label: n % 2 === 1 ? 'Wants the cameras' : 'Against the cameras',
  speaker_group: 'public',
  topic_id: 100004,
  topic_name: 'Test cameras',
  proposition_slug: 'cameras.q-install',
  jurisdiction_id: 'testville_0100001',
  jurisdiction_name: 'Testville',
  state_code: 'AL',
  meeting_date: '2026-12-07',
  video_id: `abcdefghij${n}`,
  start_seconds: 462,
  ...over,
})

const draw = (quotes: HomeQuote[], pending = false) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <HomeQuotesView quotes={quotes} pending={pending} />
    </MemoryRouter>,
  )

/** The class of the element that carries a test id, whichever side of the id React wrote it. */
const classOf = (html: string, testId: string) =>
  html.match(new RegExp(`<[^>]*data-testid="${testId}"[^>]*>`))?.[0].match(/class="([^"]*)"/)?.[1] ?? ''

describe('quotePlace', () => {
  it('adds the state when the record has one', () => {
    expect(quotePlace({ jurisdiction_name: 'Testville', state_code: 'AL' })).toBe('Testville, AL')
    expect(quotePlace({ jurisdiction_name: 'Testville', state_code: null })).toBe('Testville')
  })
})

describe('the quotes row under the band (#5492)', () => {
  const html = draw([quote(1), quote(2)])

  it('is drawn at every width, and says what it covers', () => {
    expect(html).toContain('What people say at meetings')
    expect(html).toContain(QUOTES_SCOPE)
    expect(QUOTES_SCOPE).toBe('From meetings we’ve read · National')
    // No class hides the row at a width: it is one layout for every screen.
    expect(classOf(html, 'home-quotes')).not.toBe('')
    expect(classOf(html, 'home-quotes')).not.toMatch(/hidden/)
  })

  it('says how the quotes are picked, where the reader sees it, and claims no more than is true', () => {
    expect(html).toContain(QUOTES_NOTE)
    expect(QUOTES_NOTE).toContain('one speaker for and one against')
    expect(QUOTES_NOTE).toContain('sorted by AI')
    expect(QUOTES_NOTE).toContain('Captions can mishear')
    // A quote may hold a place's or a body's name, so the row says only that the speaker isn't named.
    expect(QUOTES_NOTE).toContain('Speakers aren’t named')
    expect(QUOTES_NOTE).not.toMatch(/no one is named/i)
  })

  it('draws a card for each quote: the topic, its side in the question’s own words, the quote, the place and the date', () => {
    expect(html.split('data-testid="home-quote"').length - 1).toBe(2)
    expect(html).toContain('Test cameras')
    expect(html).toContain('“Test quote number 1 about the cameras on our street.”')
    expect(html).toContain('Testville, AL · Dec 7, 2026')
    expect(html).toContain('<blockquote')
    expect(html).toContain('<figcaption')
  })

  it('shows which side each card took, so a reader can see the pair is one for and one against', () => {
    expect(html.split('data-testid="home-quote-side"').length - 1).toBe(2)
    expect(html.indexOf('Wants the cameras')).toBeGreaterThan(-1)
    expect(html.indexOf('Against the cameras')).toBeGreaterThan(html.indexOf('Wants the cameras'))
  })

  it('draws both sides the same way: one chip style, no colour for a side', () => {
    const chips = [...html.matchAll(/data-testid="home-quote-side"[^>]*><span class="([^"]*)"/g)].map((m) => m[1])
    expect(chips).toHaveLength(2)
    expect(chips[0]).toBe(chips[1])
    expect(chips[0]).not.toMatch(/green|red|emerald|rose/)
  })

  it('says who spoke as "A public speaker", on every card, and never a name', () => {
    expect(SPEAKER_WORDS).toBe('A public speaker')
    expect(html.split('>A public speaker<').length - 1).toBe(2)
    const named = { ...quote(1), speaker_display: 'Pat Q.', speaker_label: 'S3' } as HomeQuote
    const out = draw([named, quote(2)])
    expect(out).not.toContain('Pat Q.')
    expect(out).not.toContain('S3')
  })

  it('links each quote to our own meeting page at that second, in the same tab', () => {
    expect(html).toContain('href="/meetings/video/abcdefghij1?t=462"')
    expect(html).toContain('href="/meetings/video/abcdefghij2?t=462"')
    expect(html).toContain('Hear it at 7:42')
    expect(html).toContain('aria-label="Hear it at 7:42: A public speaker, Wants the cameras, Testville, AL · Dec 7, 2026"')
    expect(html).not.toContain('target="_blank"')
    expect(html).not.toContain('youtube.com')
    // A finger can hit it (44 px).
    expect(classOf(html, 'home-quote-hear')).toContain('min-h-[44px]')
  })

  it('scrolls inside the row, not the page', () => {
    expect(html).toMatch(/<ul class="[^"]*overflow-x-auto[^"]*"/)
  })

  it('draws no link for a recording it cannot open, and keeps the quote', () => {
    const out = draw([quote(1, { video_id: 'facebook:123' }), quote(2)])
    expect(out.split('data-testid="home-quote-hear"').length - 1).toBe(1)
    expect(out).toContain('Test quote number 1')
  })
})

describe('the link to Reels beside the heading (#5498)', () => {
  const withLink = renderToStaticMarkup(
    <MemoryRouter>
      <HomeQuotesView quotes={[quote(1), quote(2)]} reels={<a href="/reels" data-testid="test-reels-link">Watch Reels (12)</a>} />
    </MemoryRouter>,
  )

  it('is drawn in the heading, after the title and before the cards', () => {
    const at = ['What people say at meetings', 'data-testid="test-reels-link"', 'data-testid="home-quote"'].map((t) => withLink.indexOf(t))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
  })

  /** The box the link is drawn in: the element right before the link. */
  const slot = /<div class="([^"]*)"><a href="\/reels" data-testid="test-reels-link"/.exec(withLink)?.[1] ?? ''

  it('has a line of its own under the heading below 480 px, whatever its label, and is beside the heading from there', () => {
    // The heading row wraps instead of squeezing the title or scrolling the page.
    expect(withLink).toMatch(/<div class="[^"]*flex-wrap[^"]*"><div class="min-w-0">/)
    // A fixed breakpoint, not the label's width, decides: a count that arrives after the quotes can't move the cards.
    expect(slot).toContain('max-[479px]:basis-full')
    expect(slot).toContain('justify-end')
    expect(slot).not.toMatch(/hidden/)
  })

  it('the room held while the quotes load is taller below the same 480 px', () => {
    const waiting = draw([], true)
    expect(waiting).toContain('h-[468px]')
    expect(waiting).toContain('min-[480px]:h-[416px]')
  })

  it('without a link the heading has no empty box where one would be', () => {
    const plain = draw([quote(1), quote(2)])
    expect(plain).not.toContain('max-[479px]:basis-full')
    expect(plain).toMatch(/What people say at meetings<\/h2><\/div><\/div>/)
  })

  it('is part of the row: with no quotes, or while they load, the row draws no link either', () => {
    const link = <a href="/reels">Watch Reels (12)</a>
    const none = renderToStaticMarkup(<MemoryRouter><HomeQuotesView quotes={[]} reels={link} /></MemoryRouter>)
    const waiting = renderToStaticMarkup(<MemoryRouter><HomeQuotesView quotes={[]} pending reels={link} /></MemoryRouter>)
    expect(none).toBe('')
    expect(waiting).not.toContain('Watch Reels')
    // The same link is drawn once there are quotes: the checks above are not passing on a missing feature.
    expect(withLink).toContain('Watch Reels (12)')
  })
})

describe('no quotes', () => {
  it('draws nothing: no heading, no empty box', () => {
    expect(draw([])).toBe('')
  })
})

describe('while the quotes load', () => {
  it('holds the row’s room, hidden from a screen reader, so the page under it does not jump', () => {
    const html = draw([], true)
    expect(html).toContain('data-testid="home-quotes-wait"')
    expect(html).toContain('aria-hidden="true"')
    expect(html).not.toContain('What people say at meetings')
  })
})

describe('the request', () => {
  const page = (client: QueryClient) =>
    renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <HomeQuotes />
        </MemoryRouter>
      </QueryClientProvider>,
    )
  const filled = (items: HomeQuote[]) => {
    const client = new QueryClient()
    client.setQueryData(quotesQuery.queryKey, { items, reason: items.length ? null : 'no quotes yet' })
    return client
  }

  it('is the quotes client, under a key of its own', () => {
    // The URL itself is checked in src/api/meetingQuotes.test.ts, where the HTTP client is the mock.
    expect(quotesQuery.queryFn).toBe(fetchHomeQuotes)
    expect(quotesQuery.queryKey).toEqual(['meeting-quotes', 'home'])
  })

  it('draws the answer’s quotes in the order it gave', () => {
    const html = page(filled([quote(1), quote(2), quote(3)]))
    const at = ['number 1', 'number 2', 'number 3'].map((t) => html.indexOf(t))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
  })

  it('draws nothing when the answer has no quote', () => {
    expect(page(filled([]))).toBe('')
  })

  it('draws the link to Reels in its heading, with the count the clips request gave (#5498)', () => {
    const client = filled([quote(1), quote(2)])
    client.setQueryData(stripQuery.queryKey, { items: [], total: 2325, limit: 3, offset: 0 })
    const html = page(client)
    expect(html).toContain('data-testid="home-reels-watch"')
    expect(html).toContain('Watch Reels (2,325)')
    expect(html.indexOf('home-reels-watch')).toBeLessThan(html.indexOf('data-testid="home-quote"'))
  })

  it('holds the row while the answer is on its way', () => {
    expect(page(new QueryClient())).toContain('data-testid="home-quotes-wait"')
  })
})
