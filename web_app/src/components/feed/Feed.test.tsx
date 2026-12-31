// @vitest-environment node
// The feed: whose decisions, which topic, and what is between the cards. Every record here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
// The Reels strip and tile read the reader's town: none here (ReelsStrip.test covers one).
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ user: null, isAuthenticated: false }) }))
vi.mock('./BlockFeed', () => ({ default: ({ town }: { town: string }) => <p>block feed beside {town}</p> }))
vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }), savedNow: () => null }))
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

import { feedScope, type FeedSource } from '../../utils/feed'
import { entryValueId, keepEntryValue, keptEntryValue } from '../../hooks/useEntryState'
import Feed, { feedAsks, FEED_SHOWN, FILTER_ROW, filterScrollLeft, showChosenFilter, topicButtons, whyTown, type FilterRowBox } from './Feed'
import type { FeedPost } from './posts'

const TOPICS = ['Housing and zoning', 'Public safety', 'Taxes and spending', 'Health and social services', 'Schools and education', 'Streets and transit', 'Jobs']
  .map((label) => ({ slug: label.toLowerCase().replace(/ /g, '-'), label }))
const town: FeedSource = { kind: 'place', jurisdictionId: 'testville_0100001', name: 'Testville, AL', followed: true }
const other: FeedSource = { kind: 'place', jurisdictionId: 'otherton_0100002', name: 'Otherton, AL', followed: true }
const topicSource: FeedSource = { kind: 'topic', slug: 'data-centers', topicId: 7, name: 'Data centers' }

const post: FeedPost = {
  key: 'f', date: '2026-01-02', place: 'Testville, AL', placeUrl: null, body: null, topic: null, headline: 'Test decision', sentence: null, excerpt: 'the <mark>data center</mark> vote',
  excerptLabel: 'Data centers', outcome: null, vote: null, note: null, videoId: 'abcdefghijk', startSeconds: 90, meetingUrl: '/meetings/video/abcdefghijk?t=90',
  decisionUrl: null, decisionId: null, subject: null, placeId: null, townName: null, stateCode: null,
}
const PLACE_KEY = ['place', town.jurisdictionId, { decided: true }]
const NATIONAL_KEY = ['all', null, 'places', { decided: true }]

afterEach(() => {
  reader.value = null
})

interface Drawn { from?: FeedSource[]; notice?: string | null; ownTown?: string | null; lists?: [readonly unknown[], FeedPost[]][]; afterFirst?: React.ReactNode; afterSecond?: React.ReactNode; key?: string; limit?: number }

/** The feed with these lists already loaded: `lists` pairs a list's key (after `feed`, before its length) with its cards. */
function draw(query: string, { from = [town], notice = null, ownTown = from.some((s) => s.kind === 'place') ? 'Testville' : null, lists = [[PLACE_KEY, [post]]], afterFirst, afterSecond, key = 'k', limit = 6 }: Drawn = {}) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  for (const [k, posts] of lists) qc.setQueryData(['feed', ...k, limit], posts)
  qc.setQueryData(['decision-topics', 'national'], TOPICS)
  for (const s of from) if (s.kind === 'place') qc.setQueryData(['decision-topics', { jurisdictionId: s.jurisdictionId }], TOPICS.slice(0, 3))
  const params = new URLSearchParams(query)
  const html = renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[{ pathname: '/', key }]}>
        <Feed scope={feedScope(params, from)} params={params} sources={from} own={{ label: 'My town', list: from.length > 0, town: ownTown }} notice={notice} between={{ afterFirst, afterSecond }} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return { html, limits: qc.getQueryCache().getAll().filter((q) => q.queryKey[0] === 'feed').map((q) => q.queryKey[q.queryKey.length - 1]) }
}
const nav = (html: string, id: string) => new RegExp(`<nav [^>]*data-testid="${id}"[\\s\\S]*?</nav>`).exec(html)?.[0] ?? ''
const chosen = (html: string) => [...html.matchAll(/<a ([^>]*)>([^<]+)<\/a>/g)].filter((m) => m[1]!.includes('aria-current="true"')).map((m) => m[2])
const hrefOf = (html: string, words: string) => [...html.matchAll(/<a ([^>]*)>([^<]+)<\/a>/g)].filter((m) => m[2] === words).map((m) => /href="([^"]+)"/.exec(m[1]!)![1]!.replace(/&amp;/g, '&'))[0]

describe('the reader’s own towns (#5532, #5566)', () => {
  it('opens on their decisions, and the heading names the town in effect', () => {
    const { html } = draw('')
    expect(html).toContain('data-testid="feed-scope">Recent decisions · Testville, AL</h2>')
    expect(html).toContain('Test decision')
    expect(html).toContain('Watch at 1:30')
    // Every meeting, decided or not, is the town's own list.
    expect(hrefOf(html, 'All meetings')).toBe('/jurisdiction/testville_0100001/meetings')
  })

  it('has a button for each town with two or more, and none with one', () => {
    expect(nav(draw('').html, 'feed-towns')).toBe('')
    const two = draw('', { from: [town, other], lists: [[PLACE_KEY, [post]], [['place', other.jurisdictionId, { decided: true }], []]] }).html
    const row = nav(two, 'feed-towns')
    expect([...row.matchAll(/>([^<]+)<\/a>/g)].map((m) => m[1])).toEqual(['All my towns', 'Testville, AL', 'Otherton, AL'])
    expect(chosen(row)).toEqual(['All my towns'])
    expect(hrefOf(row, 'Otherton, AL')).toBe('/?town=otherton_0100002')
    expect(two).toContain('Recent decisions · Testville, AL · Otherton, AL</h2>')
  })

  it('narrowed to one town, asks for that town alone, and the heading and the button say so', () => {
    const { html, limits } = draw('town=testville_0100001', { from: [town, other] })
    expect(html).toContain('Recent decisions · Testville, AL</h2>')
    expect(chosen(nav(html, 'feed-towns'))).toEqual(['Testville, AL'])
    expect(limits).toEqual([6])
  })

  it('says on each card why it is there', () => {
    expect(whyTown(town, 2)).toBe('Because you follow Testville')
    expect(whyTown({ ...town, followed: false }, 2)).toBe('Because Testville is your town')
    // The list's one town, followed or picked: the heading already says it (#5798).
    expect(whyTown(town, 1)).toBeNull()
    expect(whyTown({ ...town, followed: false }, 1)).toBeNull()
  })

  it('holds a followed topic to those towns, and asks across the country only for a reader with no town', () => {
    const asks = (query: string, from: FeedSource[]) => feedAsks(feedScope(new URLSearchParams(query), from), query.includes('split') ? 'split' : 'decided', null, from).asks.map((a) => a.key)
    expect(asks('', [town, topicSource])).toEqual([['place', 'testville_0100001', { decided: true }], ['topic', 7, { city: 'Testville', stateCode: 'AL' }]])
    expect(asks('', [topicSource])).toEqual([['topic', 7, null]])
    // A topic's meetings aren't sorted by their votes.
    expect(asks('feed=split', [town, topicSource])).toEqual([['place', 'testville_0100001', { split: true }]])
  })

  it('never keeps a town’s decisions waiting for a followed topic, and says when more are coming (#5566)', () => {
    // The town's list is in and the topic's isn't: a topic's search took 6 seconds while the page showed no card.
    const { html } = draw('', { from: [town, topicSource] })
    expect(html).toContain('Test decision')
    expect(html).toContain('Adding meetings on the topics you follow…')
    expect(html).not.toContain('Loading the meetings')
    // Both in: one list, and nothing more to come.
    const topicKey = ['topic', 7, { city: 'Testville', stateCode: 'AL' }]
    const both = draw('', { from: [town, topicSource], lists: [[PLACE_KEY, [post]], [topicKey, [{ ...post, key: 't', videoId: 'topicvideo1', headline: 'Topic meeting' }]]] }).html
    expect(both).toContain('Test decision')
    expect(both).toContain('Topic meeting')
    expect(both).not.toContain('Adding meetings')
    // A second town's own list is waited for, and so is the topic while the town has nothing to show.
    expect(draw('', { from: [town, other] }).html).toContain('Loading the meetings')
    expect(draw('', { from: [town, topicSource], lists: [[PLACE_KEY, []]] }).html).toContain('Loading the meetings')
  })

  it('with no decision on record, shows the newest recorded meetings and says so', () => {
    const { html } = draw('', { lists: [[PLACE_KEY, []], [['place', town.jurisdictionId, {}], [{ ...post, headline: 'City council' }]]] })
    expect(html).toContain('We have no decisions on record for Testville, AL yet. These are its newest recorded meetings.')
    expect(html).toContain('City council')
  })

  it('with nothing on record at all, says so and offers the whole country', () => {
    const { html } = draw('', { lists: [[PLACE_KEY, []], [['place', town.jurisdictionId, {}], []]] })
    expect(html).toContain('No decisions on record for Testville, AL yet.')
    expect(hrefOf(html, 'See decisions from everywhere')).toBe('/?scope=national')
  })

  it('has no tabs and never says National: everyone’s decisions are one link at the end of the list (#5637)', () => {
    for (const from of [[town], [town, other], [town, topicSource]]) {
      const { html } = draw('', { from, lists: [[PLACE_KEY, [post]], [['place', other.jurisdictionId, { decided: true }], []]] })
      expect(nav(html, 'feed-tabs')).toBe('')
      // The Reels strip reads the reader's town itself, and has none here: its own test covers one.
      expect(html.replace('Clips from public meetings · National', '')).not.toContain('National')
      expect(html).not.toContain('data-testid="feed-back"')
      expect(hrefOf(html, 'Decisions from everywhere')).toBe('/?scope=national')
      expect(html.indexOf('data-testid="feed-everywhere"')).toBeGreaterThan(html.lastIndexOf('Test decision'))
    }
  })

  it('on everyone’s decisions, reads Everywhere and has the way back to their town (#5637)', () => {
    const { html } = draw('scope=national', { lists: [[NATIONAL_KEY, [post]]] })
    expect(html).toContain('Recent decisions · Everywhere</h2>')
    expect(nav(html, 'feed-tabs')).toBe('')
    expect(html).toMatch(/<a [^>]*data-testid="feed-back"[^>]*href="\/"[^>]*>.*?Back to Testville<\/a>/)
    expect(html).not.toContain('data-testid="feed-everywhere"')
    // On another place's decisions too, with no National offered beside them.
    const place = draw('state=AL&city=Exampleton', { lists: [[['all', { stateCode: 'AL', city: 'Exampleton' }, 'recent', { decided: true }], [post]]] }).html
    expect(place).toContain('Back to Testville')
    expect(place).not.toContain('Show all of the U.S.')
  })

  it('goes by the menu’s count of towns and the words Reels uses, so a followed school district is no second town', async () => {
    const { readFileSync } = await import('node:fs')
    const page = readFileSync(new URL('../../pages/HomeV9.tsx', import.meta.url), 'utf8')
    expect(page).toContain("label: reelsTabLabel(towns.length, sources.filter((s) => s.kind === 'topic').length)")
    expect(page).toContain('const { towns } = useMyTowns()')
    // While the town is still being looked up the tab is not the town picker.
    expect(page).toContain('list: sources.length > 0 || own.pending || reader.pending')
  })

  it('gives a signed-out reader on a phone the way to change the town: Home’s header has no town button there', () => {
    expect(draw('').html).toMatch(/<button [^>]*class="min-\[768px\]:hidden[^"]*"[^>]*>\s*Change town\s*<\/button>/)
    reader.value = { signedIn: true, follows: [], pending: false, failed: false }
    expect(draw('').html).not.toContain('Change town')
  })
})

describe('National, and a place in the address', () => {
  const national = (query = 'scope=national', from: FeedSource[] = []) => draw(query, { from, lists: [[NATIONAL_KEY, [post]]] }).html

  it('is labelled National, each place’s newest first, and says so', () => {
    const html = national()
    expect(chosen(nav(html, 'feed-tabs'))).toEqual(['National'])
    expect(html).toContain('Recent decisions · National</h2>')
    expect(html).toContain('Each place’s newest first, so one busy town doesn’t fill the list.')
    // A reader who follows topics and has no town keeps both tabs.
    const topics = draw('', { from: [topicSource], lists: [[['topic', 7, null], [post]]] }).html
    expect(chosen(nav(topics, 'feed-tabs'))).toEqual(['My town'])
    expect(hrefOf(nav(topics, 'feed-tabs'), 'National')).toBe('/?scope=national')
    expect(topics).not.toContain('data-testid="feed-everywhere"')
  })

  it('with no town yet, the first tab is a button that opens the town picker, never a link to an empty list', () => {
    expect(nav(national(), 'feed-tabs')).toMatch(/<button type="button"[^>]*>My town<\/button>/)
  })

  it('says why, over the list, when a reader with a town is shown the whole country', () => {
    const notice = 'We have no recorded meetings for Nowhere, AL yet.'
    const instead = draw('', { from: [], notice, ownTown: 'Nowhere', lists: [[NATIONAL_KEY, [post]]] }).html
    // Its way back would open the same list, and a reader with a town has no tabs.
    expect(instead).not.toContain('Back to Nowhere')
    expect(nav(instead, 'feed-tabs')).toBe('')
    expect(instead).toMatch(/<p role="status"[^>]*data-testid="feed-notice">We have no recorded meetings for Nowhere, AL yet\.<\/p>/)
    expect(national()).not.toContain('data-testid="feed-notice"')
  })

  it('for a reader with no town, marks neither tab for a place the address names, and offers the way back to the whole country', () => {
    const { html } = draw('state=AL&city=Exampleton', { from: [], lists: [[['all', { stateCode: 'AL', city: 'Exampleton' }, 'recent', { decided: true }], [post]]] })
    expect(chosen(nav(html, 'feed-tabs'))).toEqual([])
    expect(html).toContain('Recent decisions · Exampleton, AL')
    expect(hrefOf(html, 'Show all of the U.S.')).toBe('/?scope=national')
  })
})

describe('the topic buttons (#5566)', () => {
  const all = { mode: 'all', place: null } as const

  it('come from the one short list, as links that keep the scope, with the chosen one marked', () => {
    const row = nav(draw('scope=national&topic=public-safety', { from: [], lists: [[['all', null, 'places', { topic: 'public-safety' }], [post]]] }).html, 'feed-topics')
    expect([...row.matchAll(/>([^<]+)<\/a>/g)].map((m) => m[1])).toEqual(['All', 'Split votes', ...TOPICS.map((t) => t.label), 'Latest meetings', 'Minutes compared with our video summary'])
    expect(chosen(row)).toEqual(['Public safety'])
    expect(hrefOf(row, 'Housing and zoning')).toBe('/?scope=national&topic=housing-and-zoning')
    expect(hrefOf(row, 'Split votes')).toBe('/?scope=national&feed=split')
    expect(hrefOf(row, 'All')).toBe('/?scope=national')
  })

  it('names the topic over the list', () => {
    const { html } = draw('scope=national&topic=public-safety', { from: [], lists: [[['all', null, 'places', { topic: 'public-safety' }], [post]]] })
    expect(html).toContain('The latest on public safety · National</h2>')
  })

  it('shows a town only the topics it has decisions on, and none of National’s other lists', () => {
    const row = nav(draw('').html, 'feed-topics')
    expect([...row.matchAll(/>([^<]+)<\/a>/g)].map((m) => m[1])).toEqual(['All', 'Split votes', 'Housing and zoning', 'Public safety', 'Taxes and spending'])
  })

  it('on a computer shows three topics, one row, and puts the rest under "More topics"; the chosen one is always in sight', () => {
    const { first, rest } = topicButtons(TOPICS, all, true)
    expect(first).toHaveLength(5)
    expect(rest.map((b) => b.id)).toEqual(['health-and-social-services', 'schools-and-education', 'streets-and-transit', 'jobs', 'followed', 'latest', 'flags'])
    const row = nav(draw('scope=national&feed=latest', { from: [], lists: [[['all', null, 'recent', {}], [post]]] }).html, 'feed-topics')
    const classOf = (label: string) => [...row.matchAll(/<a ([^>]*)>([^<]+)<\/a>/g)].filter((m) => m[2] === label)[0]![1]
    expect(classOf('Jobs')).toContain('min-[640px]:hidden')
    expect(classOf('Latest meetings')).not.toContain('min-[640px]:hidden')
    expect(row).toMatch(/<button [^>]*aria-expanded="false"[^>]*>More topics<\/button>/)
  })

  it('offers "Topics you follow" across the country only to a reader who follows one', () => {
    expect(topicButtons(TOPICS, all, false).rest.map((b) => b.id)).not.toContain('followed')
  })
})

describe('My block and the town, signed in (#5624)', () => {
  const signedIn = () => { reader.value = { ...SIGNED_OUT, signedIn: true } }

  it('are two tabs, the town first in effect', () => {
    signedIn()
    const { html } = draw('')
    const tabs = nav(html, 'feed-own-tabs')
    expect([...tabs.matchAll(/>([^<]+)<\/a>/g)].map((m) => m[1])).toEqual(['My block', 'Testville'])
    expect(chosen(tabs)).toEqual(['Testville'])
    expect(hrefOf(tabs, 'My block')).toBe('/?scope=block')
    expect(html).not.toContain('block feed')
  })

  it('My block has its own list, with none of the town’s cards or filters', () => {
    signedIn()
    const { html } = draw('scope=block')
    expect(chosen(nav(html, 'feed-own-tabs'))).toEqual(['My block'])
    expect(html).toContain('block feed beside')
    expect(html).not.toContain('Test decision')
    expect(html).not.toContain('data-testid="feed-topics"')
  })

  it('is not offered signed out, and its address then opens the town', () => {
    const { html } = draw('scope=block')
    expect(html).not.toContain('My block')
    expect(html).not.toContain('block feed')
    expect(html).toContain('Test decision')
    expect(hrefOf(nav(html, 'feed-topics'), 'Split votes')).toBe('/?feed=split')
  })
})

describe('what is between the cards', () => {
  const posts = (n: number): FeedPost[] => Array.from({ length: n }, (_, i) => ({ ...post, key: `p${i}`, headline: `Meeting number ${i + 1}` }))
  const at = (html: string, n: number) => html.indexOf(`Meeting number ${n}<`)

  it('is, on a computer, the talking banner after the second card and Reels after the third, or the last of fewer', () => {
    const five = draw('', { lists: [[PLACE_KEY, posts(5)]] }).html
    const reels = five.indexOf('data-testid="feed-reels"'), talking = five.indexOf('data-testid="home-talking"')
    expect(five.split('data-testid="feed-reels"').length - 1).toBe(1)
    expect([at(five, 2), talking, at(five, 3), reels, at(five, 4)]).toEqual([at(five, 2), talking, at(five, 3), reels, at(five, 4)].sort((a, b) => a - b))
    const one = draw('', { lists: [[PLACE_KEY, posts(1)]] }).html
    expect(one.indexOf('data-testid="feed-reels"')).toBeGreaterThan(at(one, 1))
  })

  it('is, on a phone, the weekly email and the next meeting right after the first decision, then Reels', () => {
    const html = draw('', { lists: [[PLACE_KEY, posts(4)]], afterFirst: <p>WEEKLY AND NEXT</p> }).html
    const order = [at(html, 1), html.indexOf('WEEKLY AND NEXT'), html.indexOf('data-testid="feed-reels"'), at(html, 2)]
    expect([...order].sort((a, b) => a - b)).toEqual(order)
    expect(order).not.toContain(-1)
  })

  it('is, on a phone, how officials voted after the second decision, or after the only one (#5633)', () => {
    for (const n of [4, 1]) {
      const html = draw('', { lists: [[PLACE_KEY, posts(n)]], afterFirst: <p>WEEKLY AND NEXT</p>, afterSecond: <p>THE VOTES</p> }).html
      const order = [at(html, Math.min(n, 2)), html.indexOf('THE VOTES'), html.indexOf('What people are talking about')]
      expect([...order].sort((a, b) => a - b), String(n)).toEqual(order)
      expect(order).not.toContain(-1)
    }
    expect(draw('', { lists: [[PLACE_KEY, []], [['place', town.jurisdictionId, {}], []]], afterFirst: <p>WEEKLY AND NEXT</p>, afterSecond: <p>THE VOTES</p> }).html).toContain('THE VOTES')
  })

  it('keeps the weekly email and the next meeting on a phone when the list is empty', () => {
    expect(draw('', { lists: [[PLACE_KEY, []], [['place', town.jurisdictionId, {}], []]], afterFirst: <p>WEEKLY AND NEXT</p> }).html).toContain('WEEKLY AND NEXT')
  })

  it('ends with one plain line on AI, linked to how it works', () => {
    expect(draw('').html).toMatch(/AI helped write these summaries and can make mistakes\. <a [^>]*href="\/how-it-works\/ai"[^>]*>How it works<\/a>/)
  })
})

describe('a card’s Follow, told what the reader follows from the page’s own list (#5479)', () => {
  const card = (key: string, placeId: string, townName: string): FeedPost => ({ ...post, key, placeId, townName, stateCode: 'AL' })
  const national = (posts: FeedPost[]) => draw('scope=national', { from: [], lists: [[NATIONAL_KEY, posts]] }).html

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
    const html = national([card('a', 'testville_0100001', 'Testville'), card('b', 'otherville_0100002', 'Otherville')])
    expect(html).toContain('data-target="place:testville_0100001" data-following="true"')
    expect(html).toContain('data-target="place:otherville_0100002" data-following="false"')
  })

  it('signed out, no card is told it is followed', () => {
    const html = national([card('a', 'testville_0100001', 'Testville')])
    expect(html).toContain('data-target="place:testville_0100001" data-following="false"')
  })
})

describe('Back returns the reader to the feed as they left it (#5496)', () => {
  const posts = (n: number): FeedPost[] => Array.from({ length: n }, (_, i) => ({ ...post, key: `p${i}`, headline: `Meeting number ${i + 1}` }))

  const back = (key: string, limit: number) => draw('', { key, limit, lists: [[PLACE_KEY, posts(limit)]] })

  it('shows the cards "Show more" had loaded on that visit, so the card they opened is there', () => {
    keepEntryValue(entryValueId('visited', '/', FEED_SHOWN), 30)
    const { html, limits } = back('visited', 30)
    expect(html.match(/<article /g)).toHaveLength(30)
    expect(html).toContain('Meeting number 30')
    expect(limits).toEqual([30])
    expect(html).toContain('Show more')
  })

  it('starts a new visit with the first six, and keeps that count for the visit as it is drawn', () => {
    const { html, limits } = back('new-visit', 6)
    expect(html.match(/<article /g)).toHaveLength(6)
    expect(limits).toEqual([6])
    expect(keptEntryValue(entryValueId('new-visit', '/', FEED_SHOWN))).toBe(6)
  })
})

describe('the row of filters (#5500)', () => {
  const row = (query: string) => nav(draw(query, { from: [], lists: [[NATIONAL_KEY, [post]], [['all', null, 'recent', {}], [post]]] }).html, 'feed-topics')

  it('is one line that scrolls sideways inside itself on a phone, and wraps as before from 640 px', () => {
    expect(row('feed=latest')).toContain(`class="${FILTER_ROW}"`)
    // One line: no wrap until 640 px, and the scrolling stays inside the row.
    expect(FILTER_ROW).toContain('overflow-x-auto')
    expect(FILTER_ROW).toContain('min-[640px]:flex-wrap')
    expect(FILTER_ROW).toContain('min-[640px]:overflow-visible')
    expect(FILTER_ROW.split(' ')).not.toContain('flex-wrap')
    // Nothing hides it at any width.
    expect(FILTER_ROW).not.toMatch(/hidden/)
  })

  it('keeps every button whole on its line: none shrinks or breaks, and each is a 44 px target', () => {
    const chips = [...row('feed=latest').matchAll(/<a [^>]*class="([^"]*)"/g)].map((m) => m[1])
    expect(chips.length).toBeGreaterThan(8)
    for (const c of chips) {
      expect(c).toContain('shrink-0')
      expect(c).toContain('whitespace-nowrap')
      expect(c).toContain('min-h-[44px]')
    }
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
    expect(src).toContain('<nav ref={filters} aria-label="Topics" data-testid="feed-topics" className={FILTER_ROW}>')
    expect(src).toContain('useEffect(() => showChosenFilter(filters.current), [chosen, count])')
    expect(src).toContain('if (to != null) row.scrollLeft = to')
    // Never scrollIntoView: that could move the page up or down under the reader.
    expect(src).not.toContain('scrollIntoView')
  })
})
