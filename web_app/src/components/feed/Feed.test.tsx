// @vitest-environment node
// The feed lists what the reader follows. Every record here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
vi.mock('../../instrumentation', () => ({ tracer: { startSpan: () => ({ end: () => {} }) } }))
// The cards read the reader's follows for their Follow button (#5479); this reader is signed out unless a test says so.
const SIGNED_OUT = { signedIn: false, follows: [] as { target_type: string; target_id: string }[], pending: false, failed: false }
const reader = vi.hoisted(() => ({ value: null as unknown }))
vi.mock('./useReaderFollows', () => ({ useReaderFollows: () => reader.value ?? SIGNED_OUT }))
// The site's own Follow button, drawn as what the card tells it: what it asks the server is its own test's business.
vi.mock('../FollowTargetButton', () => ({
  default: (p: Record<string, unknown>) => (
    <button type="button" data-testid="follow" data-target={`${p.targetType}:${p.targetId}`} data-following={String(p.following)} />
  ),
}))

import type { MeetingHighlightsData } from '../../hooks/useMeetingHighlights'
import { feedScope, type FeedSource } from '../../utils/feed'
import { entryValueId, keepEntryValue, keptEntryValue } from '../../hooks/useEntryState'
import Feed, { FEED_SHOWN, FILTER_ROW, filterScrollLeft, showChosenFilter, type FilterRowBox } from './Feed'
import type { FeedPost } from './posts'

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

const post: FeedPost = { key: 'f', date: followed.date, place: 'Testville, AL', body: null, headline: followed.title, summary: null, excerpt: followed.excerpt, excerptLabel: 'Data centers', outcome: null, note: null, videoId: followed.video_id, startSeconds: 90, meetingUrl: '/meetings/video/abcdefghijk?t=90', decisionUrl: null, decisionId: null, placeId: null, townName: null, stateCode: null }

afterEach(() => {
  reader.value = null
})

function draw(query: string, posts: FeedPost[] = [post], from: FeedSource[] = sources, notice: string | null = null) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['feed', 'topic', 7, 10], posts)
  const params = new URLSearchParams(query)
  const html = renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <Feed scope={feedScope(params, from)} params={params} own={{ label: 'My town', list: from.length > 0 }} notice={notice} highlights={{ lensById: {}, lensesPending: true } as unknown as MeetingHighlightsData} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return { html, keys: qc.getQueryCache().getAll().map((q) => q.queryKey.slice(0, 2).join(':')).filter((k) => k !== 'reels:strip') }
}

describe('the feed filtered to followed topics', () => {
  it('names the topic, lists only its meetings with the matched words and the moment, and asks for no national list', () => {
    const { html, keys } = draw('')
    expect(html).toContain('Newest meetings · Data centers')
    expect(html).toContain('Followed meeting')
    expect(html).toContain('<mark')
    expect(html).toContain('Watch at 1:30')
    expect(keys).toEqual(['feed:topic'])
  })

  it('leaves the follows for National’s Latest filter, and the label says National', () => {
    const { html, keys } = draw('feed=latest')
    expect(html).toContain('Latest meetings · National')
    expect(html).not.toContain('Followed meeting')
    expect(keys).toContain('feed:all')
  })
})

describe('the two tabs: whose meetings (#5532)', () => {
  const tabs = (query: string, from?: FeedSource[]) => /<nav aria-label="Whose meetings"[\s\S]*?<\/nav>/.exec(draw(query, [post], from).html)![0]
  const town: FeedSource = { kind: 'place', jurisdictionId: 'testville_0100001', name: 'Testville, AL' }
  const chosen = (html: string) => [...html.matchAll(/<a ([^>]*)>([^<]+)<\/a>/g)].filter((m) => m[1].includes('aria-current="true"')).map((m) => m[2])

  it('opens on the reader’s own, with no filters of National’s over it', () => {
    const { html } = draw('', [post], [town])
    expect(chosen(tabs('', [town]))).toEqual(['My town'])
    expect(html).not.toContain('aria-label="Feed filter"')
    expect(html).toContain('Newest meetings · Testville, AL')
  })

  it('goes by the menu’s count of towns and the words Reels uses, so a followed school district is no second town', async () => {
    const { readFileSync } = await import('node:fs')
    const page = readFileSync(new URL('../../pages/HomeV9.tsx', import.meta.url), 'utf8')
    expect(page).toContain("label: reelsTabLabel(towns.length, sources.filter((s) => s.kind === 'topic').length)")
    expect(page).toContain('const { towns } = useMyTowns()')
    // While the town is still being looked up the tab is not the town picker.
    expect(page).toContain('list: sources.length > 0 || own.pending || reader.pending')
  })

  it('says why, over the list, when a reader with a town is shown the whole country', () => {
    expect(draw('', [post], [], 'We have no recorded meetings for Nowhere, AL yet.').html).toMatch(/<p role="status"[^>]*data-testid="feed-notice">We have no recorded meetings for Nowhere, AL yet\.<\/p>/)
    expect(draw('', [post], []).html).not.toContain('data-testid="feed-notice"')
  })

  it('opens National on the meetings with decisions, and shows its filters', () => {
    const { html } = draw('feed=decided', [post], [town])
    expect(chosen(tabs('feed=decided', [town]))).toEqual(['National'])
    expect(tabs('', [town])).toContain('href="/?feed=decided"')
    expect(html).toContain('aria-label="Feed filter"')
    expect(html).toContain('Meetings with decisions · National')
  })

  it('with no town yet, the first tab is a button that opens the town picker, never a link to an empty list', () => {
    const html = tabs('', [])
    expect(html).toMatch(/<button type="button"[^>]*>My town<\/button>/)
    expect(chosen(html)).toEqual(['National'])
  })

  it('marks neither for a place the address names, and offers the way back to the whole country', () => {
    const { html } = draw('state=AL&city=Exampleton', [post], [town])
    expect(chosen(tabs('state=AL&city=Exampleton', [town]))).toEqual([])
    expect(html).toContain('Latest meetings · Exampleton, AL')
    expect(html).toContain('Show all of the U.S.')
    expect(html).not.toContain('>Meetings with decisions</a>')
  })

  it('gives a signed-out reader on a phone the way to change the town: Home’s header has no town button there', () => {
    expect(draw('', [post], [town]).html).toMatch(/<button [^>]*class="min-\[768px\]:hidden[^"]*"[^>]*>Change town<\/button>/)
    reader.value = { signedIn: true, follows: [], pending: false, failed: false }
    expect(draw('', [post], [town]).html).not.toContain('>Change town</button>')
  })
})

describe('the Reels strip in the feed (#5532)', () => {
  const posts = (n: number): FeedPost[] => Array.from({ length: n }, (_, i) => ({ ...post, key: `p${i}`, headline: `Meeting number ${i + 1}` }))

  it('comes after the third card, or after the last of fewer, and once', () => {
    const at = (html: string, n: number) => html.indexOf(`Meeting number ${n}<`)
    const five = draw('', posts(5)).html
    expect(five.split('data-testid="feed-reels"').length - 1).toBe(1)
    expect(five.indexOf('data-testid="feed-reels"')).toBeGreaterThan(at(five, 3))
    expect(five.indexOf('data-testid="feed-reels"')).toBeLessThan(at(five, 4))
    const two = draw('', posts(2)).html
    expect(two.indexOf('data-testid="feed-reels"')).toBeGreaterThan(at(two, 2))
  })
})

describe('a card’s Follow, told what the reader follows from the page’s own list (#5479)', () => {
  const town = (key: string, placeId: string, townName: string): FeedPost => ({ ...post, key, placeId, townName, stateCode: 'AL' })

  it('is told a followed place is followed, and another is not; a followed topic is not a place', () => {
    reader.value = {
      signedIn: true,
      follows: [
        { target_type: 'place', target_id: 'testville_0100001' },
        { target_type: 'topic', target_id: 'otherville_0100002' },
      ],
      pending: false,
      failed: false,
    }
    const { html } = draw('', [town('a', 'testville_0100001', 'Testville'), town('b', 'otherville_0100002', 'Otherville')])
    expect(html).toContain('data-target="place:testville_0100001" data-following="true"')
    expect(html).toContain('data-target="place:otherville_0100002" data-following="false"')
  })

  it('signed out, no card is told it is followed', () => {
    const { html } = draw('', [town('a', 'testville_0100001', 'Testville')])
    expect(html).toContain('data-target="place:testville_0100001" data-following="false"')
  })
})

describe('Back returns the reader to the feed as they left it (#5496)', () => {
  const posts = (n: number): FeedPost[] => Array.from({ length: n }, (_, i) => ({ ...post, key: `p${i}`, headline: `Meeting number ${i + 1}` }))

  function back(key: string, loaded: Record<number, FeedPost[]>) {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    for (const [limit, list] of Object.entries(loaded)) qc.setQueryData(['feed', 'topic', 7, Number(limit)], list)
    const params = new URLSearchParams('')
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[{ pathname: '/', key }]}>
          <Feed scope={feedScope(params, sources)} params={params} highlights={{ lensById: {}, lensesPending: true } as unknown as MeetingHighlightsData} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    return { html, limits: qc.getQueryCache().getAll().filter((q) => q.queryKey[0] === 'feed').map((q) => q.queryKey[3]) }
  }

  it('shows the cards "Show more" had loaded on that visit, so the card they opened is there', () => {
    keepEntryValue(entryValueId('visited', '/', FEED_SHOWN), 30)
    const { html, limits } = back('visited', { 30: posts(30) })
    expect(html.match(/<article /g)).toHaveLength(30)
    expect(html).toContain('Meeting number 30')
    expect(limits).toEqual([30])
    expect(html).toContain('Show more')
  })

  it('starts a new visit with the first ten, and keeps that count for the visit as it is drawn', () => {
    const { html, limits } = back('new-visit', { 10: posts(10), 30: posts(30) })
    expect(html.match(/<article /g)).toHaveLength(10)
    expect(html).not.toContain('Meeting number 11')
    expect(limits).toEqual([10, 30])
    expect(keptEntryValue(entryValueId('new-visit', '/', FEED_SHOWN))).toBe(10)
  })
})

describe('the row of filters (#5500)', () => {
  const nav = (query: string) => /<nav aria-label="Feed filter"[\s\S]*?<\/nav>/.exec(draw(query).html)![0]

  it('is one line that scrolls sideways inside itself on a phone, and wraps as before from 640 px', () => {
    const row = nav('feed=latest')
    expect(row).toContain(`class="${FILTER_ROW}"`)
    // One line: no wrap until 640 px, and the scrolling stays inside the row.
    expect(FILTER_ROW).toContain('overflow-x-auto')
    expect(FILTER_ROW).toContain('min-[640px]:flex-wrap')
    expect(FILTER_ROW).toContain('min-[640px]:overflow-visible')
    expect(FILTER_ROW.split(' ')).not.toContain('flex-wrap')
    // Nothing hides it at any width.
    expect(FILTER_ROW).not.toMatch(/hidden/)
  })

  it('keeps every filter whole on its line: none shrinks or breaks, and each is a 44 px target', () => {
    const chips = [...nav('feed=latest').matchAll(/<a [^>]*class="([^"]*)"/g)].map((m) => m[1])
    expect(chips).toHaveLength(4)
    for (const c of chips) {
      expect(c).toContain('shrink-0')
      expect(c).toContain('whitespace-nowrap')
      expect(c).toContain('min-h-[44px]')
    }
  })

  it('still lists the four filters in order, as links, with the chosen one marked', () => {
    const row = nav('feed=flags')
    const links = [...row.matchAll(/<a ([^>]*)>([^<]+)<\/a>/g)].map((m) => [m[2], /href="([^"]+)"/.exec(m[1])![1], /aria-current="true"/.test(m[1])])
    expect(links).toEqual([
      ['Meetings with decisions', '/?feed=decided', false],
      ['Latest meetings', '/?feed=latest', false],
      ['Disputed decisions', '/?feed=contested', false],
      ['Minutes compared with our video summary', '/?feed=flags', true],
    ])
  })
})

describe('filterScrollLeft: the chosen filter is brought into view when the page opens (#5500)', () => {
  // A 351 px row that starts 12 px from the edge of a phone screen.
  const row = { left: 12, right: 363, scrollLeft: 0 }

  it('leaves the row alone when the whole button is already in view', () => {
    expect(filterScrollLeft({ left: 16, right: 98 }, row)).toBeNull()
    expect(filterScrollLeft({ left: 106, right: 242 }, row)).toBeNull()
  })

  it('scrolls to a button cut off by the edge, leaving a little room before it', () => {
    // "Disputed decisions", cut off at the right edge.
    expect(filterScrollLeft({ left: 250, right: 405 }, row)).toBe(222)
    // The last filter, wholly past the edge.
    expect(filterScrollLeft({ left: 414, right: 727 }, row)).toBe(386)
  })

  it('counts from where the row is already scrolled', () => {
    // The row is scrolled 300 px; the first filter is off to the left.
    expect(filterScrollLeft({ left: -284, right: -202 }, { ...row, scrollLeft: 300 })).toBe(0)
    expect(filterScrollLeft({ left: -50, right: 86 }, { ...row, scrollLeft: 300 })).toBe(222)
  })

  it('never asks for a place before the start of the row', () => {
    expect(filterScrollLeft({ left: 10, right: 92 }, row)).toBe(0)
  })

  it('gives up the room before a button that would not fit with it, so its end is in view too', () => {
    // 345 px wide in a 351 px row: 6 px to spare. It lands 6 px in, and ends exactly at the row's edge.
    expect(filterScrollLeft({ left: 400, right: 745 }, row)).toBe(382)
  })

  it('starts a button wider than the row at the start of the row (a 320 px phone)', () => {
    // The last filter is 313 px wide; the row is 296 px there.
    expect(filterScrollLeft({ left: 414, right: 727 }, { left: 12, right: 308, scrollLeft: 0 })).toBe(402)
  })
})

describe('showChosenFilter: what the feed does with its row of filters', () => {
  /** A stand-in for the row: 351 px wide on screen, 727 px of buttons, with the chosen button at these edges. */
  const rowWith = (chosen: { left: number; right: number } | null, over: Partial<FilterRowBox> = {}) => {
    const asked: string[] = []
    const row: FilterRowBox = {
      scrollWidth: 727,
      clientWidth: 351,
      scrollLeft: 0,
      getBoundingClientRect: () => ({ left: 12, right: 363 }),
      querySelector: (selector) => {
        asked.push(selector)
        return chosen ? { getBoundingClientRect: () => chosen } : null
      },
      ...over,
    }
    return { row, asked }
  }

  it('scrolls the row to a chosen filter that its edge cuts off, and looks for the one marked as current', () => {
    const { row, asked } = rowWith({ left: 414, right: 727 })
    showChosenFilter(row)
    expect(row.scrollLeft).toBe(386)
    expect(asked).toEqual(['[aria-current="true"]'])
  })

  it('leaves the row where the reader left it when the chosen filter is already in view', () => {
    const { row } = rowWith({ left: 106, right: 242 }, { scrollLeft: 40 })
    showChosenFilter(row)
    expect(row.scrollLeft).toBe(40)
  })

  it('does nothing in a row that shows every filter (from 640 px), with no row, or with no chosen filter', () => {
    const wide = rowWith({ left: 700, right: 900 }, { scrollWidth: 351, clientWidth: 351 })
    showChosenFilter(wide.row)
    expect(wide.row.scrollLeft).toBe(0)
    const none = rowWith(null)
    showChosenFilter(none.row)
    expect(none.row.scrollLeft).toBe(0)
    expect(() => showChosenFilter(null)).not.toThrow()
  })
})

describe('the feed brings the chosen filter into view itself', () => {
  it('reads the row and the chosen button, and only moves the row sideways', async () => {
    const { readFileSync } = await import('node:fs')
    const src = readFileSync(new URL('./Feed.tsx', import.meta.url), 'utf8')
    // The row is the <nav> itself, and the feed asks again whenever the filter changes.
    expect(src).toContain('<nav ref={filters} aria-label="Feed filter" className={FILTER_ROW}>')
    expect(src).toContain('useEffect(() => showChosenFilter(filters.current), [view])')
    expect(src).toContain('if (to != null) row.scrollLeft = to')
    // Never scrollIntoView: that could move the page up or down under the reader.
    expect(src).not.toContain('scrollIntoView')
  })
})
