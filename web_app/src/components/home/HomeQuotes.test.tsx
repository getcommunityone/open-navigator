import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import HomeQuotes, { commentMetricsQuery, HomeQuotesView, QUOTES_NOTE, quotePairs, quotePlace, quotesQuery, quotesScope } from './HomeQuotes'
import { fetchHomeQuotes, type HomeQuote } from '../../api/meetingQuotes'
import type { DataCenterCommentMetrics } from '../../api/dataCenters'

vi.mock('../../api/meetingQuotes', () => ({ fetchHomeQuotes: vi.fn(async () => ({ items: [], reason: 'no quotes yet' })) }))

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

/** Another question, with its own pair. */
const pair = (topic: string, n: number): HomeQuote[] => [
  quote(n, { topic_name: topic, proposition_slug: `${topic}.q` }),
  quote(n + 1, { topic_name: topic, proposition_slug: `${topic}.q` }),
]

describe('quotePairs', () => {
  it('groups the quotes by question, in the API’s order', () => {
    expect(quotePairs([...pair('Water', 1), ...pair('Zoning', 3)]).map((qs) => qs.map((q) => q.meeting_reading_side_id))).toEqual([['side-1', 'side-2'], ['side-3', 'side-4']])
  })

  it('leaves out a question with one side only: a side is never shown alone', () => {
    expect(quotePairs([quote(1), quote(3)])).toEqual([])
    expect(quotePairs([quote(1), ...pair('Zoning', 3)])).toHaveLength(1)
  })
})

describe('what people say at meetings (#5492, #5532)', () => {
  const html = draw([quote(1), quote(2)])

  it('is drawn at every width, and says who speaks and what it covers', () => {
    expect(html).toContain('What people say at meetings')
    expect(html).toContain('Public speakers, in their own words · National')
    expect(quotesScope('AL')).toBe('Public speakers, in their own words · Alabama')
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
    // The picture beside a quote is the recording's, so it could be read as the speaker's.
    expect(QUOTES_NOTE).toContain('a picture is from the meeting, not of the speaker')
  })

  it('draws one card a topic, with both of its speakers in it, so neither side is ever on screen alone', () => {
    const two = draw([...pair('Water', 1), ...pair('Zoning', 3)])
    const cards = two.split('data-testid="home-quote-topic"').slice(1)
    expect(cards).toHaveLength(2)
    for (const card of cards) expect(card.split('data-testid="home-quote"').length - 1).toBe(2)
    expect(cards[0]).toContain('>Water</h3>')
    expect(cards[1]).toContain('>Zoning</h3>')
  })

  it('gives a quote its side in the question’s own words, the place and the date', () => {
    expect(html).toContain('Test quote number 1 about the cameras on our street.')
    expect(html).toContain('Testville, AL · Dec 7, 2026')
    expect(html).toContain('<q ')
    expect(html.indexOf('Wants the cameras')).toBeGreaterThan(-1)
    expect(html.indexOf('Against the cameras')).toBeGreaterThan(html.indexOf('Wants the cameras'))
  })

  it('draws both sides the same way: one chip style, no colour for a side', () => {
    const chips = [...html.matchAll(/<span class="([^"]*)" data-testid="home-quote-side"/g)].map((m) => m[1])
    expect(chips).toHaveLength(2)
    expect(chips[0]).toBe(chips[1])
    expect(chips[0]).not.toMatch(/green|red|emerald|rose/)
  })

  it('never names a speaker, even when an answer carries a name', () => {
    const named = { ...quote(1), speaker_display: 'Pat Q.', speaker_label: 'S3' } as HomeQuote
    const out = draw([named, quote(2)])
    expect(out).not.toContain('Pat Q.')
    expect(out).not.toContain('S3')
  })

  it('opens our own meeting page at that second, in the same tab, from the whole quote', () => {
    expect(html).toContain('href="/meetings/video/abcdefghij1?t=462"')
    expect(html).toContain('href="/meetings/video/abcdefghij2?t=462"')
    // Said to a screen reader; the play mark on the picture says it to everyone else.
    expect(html).toContain('<span class="sr-only">. Hear it at 7:42</span>')
    expect(html).not.toContain('target="_blank"')
    expect(html).not.toContain('youtube.com')
  })

  it('draws no picture and no link for a recording it cannot open, and keeps the quote', () => {
    const out = draw([quote(1, { video_id: 'facebook:123' }), quote(2)])
    expect(out.split('data-testid="home-quote-hear"').length - 1).toBe(1)
    expect(out.split('<img ').length - 1).toBe(1)
    expect(out).toContain('Test quote number 1')
  })

  it('draws three topics at the most, on a phone too: the quotes come after the first decisions now (#5566)', () => {
    const out = draw([...pair('A', 1), ...pair('B', 3), ...pair('C', 5), ...pair('D', 7)])
    const cards = [...out.matchAll(/<li class="([^"]*)" data-testid="home-quote-topic"/g)].map((m) => m[1])
    expect(cards.map((c) => c!.includes('hidden'))).toEqual([false, false, false])
  })
})

describe('the banner (#5567)', () => {
  it('opens the full page, and gives no count until there is one', () => {
    const html = draw([quote(1), quote(2)])
    expect(html).toMatch(/<a [^>]*data-testid="home-quotes-banner"[^>]*href="\/what-people-say\?topic=data-centers"|<a [^>]*href="\/what-people-say\?topic=data-centers"[^>]*data-testid="home-quotes-banner"/)
    expect(html).not.toContain('home-quotes-count')
  })

  it('names the topic and prints the comment counts the topic page has, from the same answer', () => {
    const client = new QueryClient()
    client.setQueryData(quotesQuery(null).queryKey, { items: pair('Water', 1), reason: null })
    client.setQueryData(commentMetricsQuery(null).queryKey, {
      year: '2026', comments: 1234, meetings: 56, governments: 7, concerns: [{ key: 'a', label: 'Test noise', count: 9, share: null }],
    } as unknown as DataCenterCommentMetrics)
    const html = renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <HomeQuotes />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('Data centers: 1,234 speakers at 56 meetings in 2026. Test noise came up most.')
    // CommentMetricsBlock's key, so the topic page and Home share one answer.
    expect(commentMetricsQuery(null).queryKey).toEqual(['dc-comment-metrics', 2026, 'national', ''])
  })
})

describe('no quotes', () => {
  it('draws nothing: no heading, no empty box, also when one side is all there is', () => {
    expect(draw([])).toBe('')
    expect(draw([quote(1)])).toBe('')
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
    client.setQueryData(quotesQuery(null).queryKey, { items, reason: items.length ? null : 'no quotes yet' })
    return client
  }

  it('is the quotes client, under a key of its own', () => {
    // The URL itself is checked in src/api/meetingQuotes.test.ts, where the HTTP client is the mock.
    void quotesQuery(null).queryFn()
    expect(fetchHomeQuotes).toHaveBeenLastCalledWith(null)
    void quotesQuery('AL').queryFn()
    expect(fetchHomeQuotes).toHaveBeenLastCalledWith('AL')
    expect(quotesQuery(null).queryKey).toEqual(['meeting-quotes', 'home', 'national'])
    expect(quotesQuery('AL').queryKey).toEqual(['meeting-quotes', 'home', 'AL'])
  })

  // #5633: the reader's own state first. The label, the count and the page it opens all follow the answer, not the ask.
  const asked = (served: string | null) => {
    const client = new QueryClient()
    client.setQueryData(quotesQuery('AL').queryKey, { items: pair('Water', 1), reason: null, state_code: served })
    client.setQueryData(commentMetricsQuery('AL').queryKey, { year: '2026', comments: 12, meetings: 3, concerns: [] } as unknown as DataCenterCommentMetrics)
    client.setQueryData(commentMetricsQuery(null).queryKey, { year: '2026', comments: 999, meetings: 88, concerns: [] } as unknown as DataCenterCommentMetrics)
    return renderToStaticMarkup(<QueryClientProvider client={client}><MemoryRouter><HomeQuotes state="AL" /></MemoryRouter></QueryClientProvider>)
  }

  it('is labelled with the reader’s state when the quotes are that state’s', () => {
    const html = asked('AL')
    expect(html).toContain('· Alabama')
    expect(html).toContain('12 speakers at 3 meetings')
    expect(html).toContain('state=AL')
    expect(html).not.toContain('National')
  })

  it('is labelled National when the state had none and the whole country’s came instead', () => {
    const html = asked(null)
    expect(html).toContain('· National')
    expect(html).toContain('999 speakers at 88 meetings')
    expect(html).not.toContain('state=AL')
  })

  it('draws the answer’s quotes in the order it gave', () => {
    const html = page(filled([...pair('Water', 1), ...pair('Zoning', 3)]))
    const at = ['number 1', 'number 2', 'number 3', 'number 4'].map((t) => html.indexOf(t))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
  })

  it('draws nothing when the answer has no quote', () => {
    expect(page(filled([]))).toBe('')
  })

  it('holds the row while the answer is on its way', () => {
    expect(page(new QueryClient())).toContain('data-testid="home-quotes-wait"')
  })
})
