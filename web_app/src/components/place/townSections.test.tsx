// #5595: who decides, what was decided by topic and where the taxes go, on a town's front page. Every name, place and figure
// here is made up.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import type { DecisionListResponse, PlaceDecisionTopics } from '../../api/decisions'
import { bodiesQuery } from '../../api/governingBodies'
import type { LocalFinance } from '../../api/localFinance'
import type { PlaceIdentity } from '../../api/places'
import type { PublicSafetyNewsItem } from '../../api/placePublicSafety'
import { memberCards, type BodyMember, type GoverningBody, type JurisdictionBodies } from '../../lib/governingBodies'
import TownFrontPage, { safetyHeadlines } from '../../pages/town/TownFrontPage'
import MemberCards from '../bodies/MemberCards'
import PhoneFold from '../PhoneFold'
import { DecisionTopicsView, topicChips, topicsBasis } from './DecisionTopics'
import { latestResults, LatestResultsView } from './LatestResults'
import TownLinks from './TownLinks'
import { largestShares, taxesTitle, WhereTaxesGoView } from './WhereTaxesGo'
import { WhoDecidesView } from './WhoDecides'

const auth = { isAuthenticated: false }
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ ...auth, isLoading: false, login: () => undefined }) }))
vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null, setLocation: () => {} }) }))

const place = { jurisdiction_id: 'testville_0100001', name: 'Testville', jurisdiction_type: 'city', state_code: 'AL', state: 'Alabama', county_name: 'Test County', county_geoid: '01125', geoid: '0100001', shares_city_name: false } as PlaceIdentity
const draw = (node: React.ReactNode) => renderToStaticMarkup(<MemoryRouter>{node}</MemoryRouter>)
const count = (html: string, what: string) => html.split(what).length - 1

const member = (name: string, over: Partial<BodyMember> = {}): BodyMember => ({
  body_membership_id: name + (over.role ?? ''),
  person_id: `p-${name.split(' ')[0]!.toLowerCase()}`,
  member_name: name,
  role: 'council_member',
  role_title: 'City Councilor',
  district: null,
  start_date: null,
  end_date: null,
  is_current: true,
  source: 'officials',
  ...over,
})
const bodies = (members: BodyMember[], over: Partial<JurisdictionBodies> = {}) =>
  ({
    jurisdiction_id: place.jurisdiction_id,
    jurisdiction_name: 'Testville',
    bodies: [{ governing_body_id: 'g', body_name: 'City Council', body_type: 'council', is_primary: true, meeting_count: 1, member_count: 0, members, recent_speakers: [] } as unknown as GoverningBody],
    ...over,
  }) as JurisdictionBodies
const council = bodies([
  member('Ada Alder', { role: 'mayor', role_title: 'Mayor' }),
  member('Ben Birch', { district: 'District 1', photo_url: 'https://city.example.gov/birch.png' }),
  member('Cy Cedar', { district: 'District 2' }),
  member('Di Elm', { district: 'District 3', person_id: null }),
  member('Ed Fir', { district: 'District 4' }),
  member('Ed Fir', { district: 'District 4', role: 'president', role_title: 'President' }),
  member('Flo Gum', { is_current: false }),
])

describe('who decides', () => {
  const html = draw(<WhoDecidesView place={place} data={council} />)

  it('shows the first four current members with a photo or initials, their office and their own page', () => {
    expect(count(html, 'data-testid="who-decides-member"')).toBe(4)
    for (const words of ['Who decides in Testville', 'City Council', 'Ada Alder', 'Mayor', 'City Councilor · District 1', '>CC<']) expect(html).toContain(words)
    expect(html).toContain('src="https://city.example.gov/birch.png"')
    expect(html).toContain('href="/person/p-ada"')
    // No person id is held for this one: a card with no link.
    expect(html).toMatch(/<div class="[^"]*">(?:(?!<\/li>).)*Di Elm/)
    expect(html).not.toContain('Flo Gum')
  })

  it('counts a person listed twice once, and says the number of cards the Government tab draws', () => {
    expect(memberCards(council.bodies)).toHaveLength(5)
    expect(html).toContain('Show all 5')
    expect(html).toContain('href="/jurisdiction/testville_0100001/government"')
    expect(count(draw(<MemberCards data={council} />), '<li ')).toBe(5)
  })

  it('has no score, rating or order of merit', () => {
    expect(html).not.toMatch(/score|rating|rank|grade/i)
  })

  it('is left out when no current member is on record', () => {
    for (const data of [undefined, bodies([]), bodies([member('Flo Gum', { is_current: false })]), bodies([], { bodies: [] })]) expect(draw(<WhoDecidesView place={place} data={data} />)).toBe('')
  })

  it('names the government that governs a community with none of its own', () => {
    const county = { ...council, jurisdiction_id: 'test_01125', jurisdiction_name: 'Test County', bodies: [{ ...council.bodies[0]!, body_name: 'County Commission' }] }
    expect(draw(<WhoDecidesView place={place} data={county} />)).toContain('Test County County Commission, which governs Testville')
  })
})

const topics: PlaceDecisionTopics = {
  jurisdiction_id: place.jurisdiction_id,
  total: 1300,
  meetings: 270,
  topics: ['a', 'b', 'c', 'd', 'e', 'f', 'g'].map((slug, i) => ({ slug, label: `Topic ${slug}`, decisions: 200 - i * 10 })),
}
const card = (n: number, outcome: string | null = 'Approved') => ({ headline: `Test item ${n}`, url: `/decisions/d${n}`, date: '2026-12-15', meeting_type: 'City Council', outcome }) as DecisionListResponse['items'][number]
const list = { items: [card(1), card(2, 'Denied'), card(3, 'Tabled to January')], total: 1300, failed: false, busy: false, onRetry: () => {}, onMore: () => {} }
const drawTopics = (data: PlaceDecisionTopics | undefined, asked: string | null = null, over: Partial<typeof list> = {}) =>
  draw(<DecisionTopicsView placeName="Testville" data={data} asked={asked} onPick={() => {}} list={{ ...list, ...over }} />)

describe('what a town decided, by topic', () => {
  it('has the six largest topics and then all decisions, which starts pressed', () => {
    const html = drawTopics(topics)
    expect([...html.matchAll(/aria-pressed="(\w+)"[^>]*>([^<]+)<span[^>]*>([\d,]+)</g)].map((m) => [m[1], m[2]!.trim(), m[3]])).toEqual([
      ...['a', 'b', 'c', 'd', 'e', 'f'].map((t, i) => ['false', `Topic ${t}`, String(200 - i * 10)]),
      ['true', 'All decisions', '1,300'],
    ])
    expect(html).toContain('What Testville decided, by topic')
    expect(html).toContain('1,300 decisions we have read, from 270 meetings')
  })

  it('presses the topic the address names, a smaller one too, and ignores one it doesn’t know', () => {
    expect(topicChips(topics, 'g').chips.map((t) => t.slug)).toEqual(['a', 'b', 'c', 'd', 'e', 'f', 'g'])
    expect(drawTopics(topics, 'g')).toMatch(/aria-pressed="true"[^>]*>Topic g/)
    expect(topicChips(topics, 'nope')).toEqual({ chips: topics.topics.slice(0, 6), picked: null })
  })

  it('opens our own page for each decision, with its result and date', () => {
    const html = drawTopics(topics)
    for (const words of ['href="/decisions/d1"', '>Approved<', '>Denied<', '>On hold<', 'Dec 15, 2026', 'Show more']) expect(html).toContain(words)
    expect(drawTopics(topics, null, { onMore: undefined as never })).not.toContain('Show more')
  })

  it('puts a result that is a whole sentence under the title, not on a chip', () => {
    const long = 'Staff directed to draft an ordinance for taking part by telephone'
    const html = drawTopics(topics, null, { items: [card(1, long)] })
    expect(html).toMatch(new RegExp(`Test item 1</a></h3><p [^>]*>${long}</p>`))
    expect(html).not.toContain('rounded-full border px-2.5')
  })

  it('only lists the decisions of a town with fewer than five', () => {
    const few = { ...topics, total: 4, meetings: 1, topics: [{ slug: 'a', label: 'Topic a', decisions: 4 }] }
    const html = drawTopics(few, 'a')
    expect(html).not.toContain('aria-pressed')
    expect(html).not.toContain('by topic')
    expect(html).toContain('4 decisions we have read, from 1 meeting<')
    expect(count(html, 'data-testid="topic-decision"')).toBe(3)
  })

  it('is left out for a place whose decisions we haven’t read', () => {
    expect(drawTopics(undefined)).toBe('')
    expect(drawTopics({ ...topics, total: 0, meetings: 0, topics: [] })).toBe('')
  })

  it('says behind the ⓘ what is counted and how many fit no topic', () => {
    const basis = topicsBasis(topics, 'Testville')
    expect(basis).toContain('from 270 recorded meetings of Testville’s own government')
    expect(basis).toContain('110 of them fit no topic and are only under All decisions.')
    expect(topicsBasis({ ...topics, total: 1190 }, 'Testville')).not.toContain('fit no topic')
  })
})

const finance = {
  level: 'city',
  matched: true,
  fiscal_year: '2023',
  source: 'U.S. Census Bureau',
  categories: [
    { category: 'Administration & Government', amount: 9, share_pct: 34.6 },
    { category: 'Public Safety', amount: 8, share_pct: 29.1 },
    { category: 'Utilities', amount: 7, share_pct: 11.2 },
    { category: 'Infrastructure & Highways', amount: 6, share_pct: 10.6 },
    { category: 'Parks & Recreation', amount: 5, share_pct: 7.7 },
    { category: 'Education', amount: 4, share_pct: 4.2 },
    { category: 'Other & Debt', amount: 0, share_pct: null },
  ],
} as LocalFinance

describe('where your taxes go', () => {
  it('draws the five largest shares as served, with the year, the source and one way to the taxes tab', () => {
    const html = draw(<WhereTaxesGoView place={place} finance={finance} />)
    expect(count(html, 'data-testid="taxes-share"')).toBe(5)
    for (const words of ['Testville spends the most on administration and government', '34.6%', 'width:34.6%', '29.1%', '7.7%', 'Share of spending, fiscal year 2023', 'U.S. Census Bureau']) expect(html).toContain(words)
    expect(html).not.toContain('Education')
    expect(new Set([...html.matchAll(/href="([^"]+)"/g)].map((m) => m[1]))).toEqual(new Set(['/jurisdiction/testville_0100001/money']))
  })

  it('shows no figure when the government has none of its own on file', () => {
    for (const none of [undefined, null, { ...finance, matched: false }, { ...finance, categories: [] }]) {
      const html = draw(<WhereTaxesGoView place={place} finance={none} />)
      expect(largestShares(none)).toEqual([])
      expect(html).toContain('data-testid="taxes-banner"')
      expect(html).not.toMatch(/\d%/)
    }
  })

  it('makes no claim about the catch-all, nor before the figures are in', () => {
    expect(taxesTitle([{ name: 'Other & Debt', pct: 60 }], 'Testville')).toBe('What Testville spends its money on')
    expect(draw(<WhereTaxesGoView place={place} finance={undefined} pending />)).not.toContain('taxes-banner')
  })
})

describe('results of the latest meetings', () => {
  const read = [
    [{ headline: 'Approve the minutes', outcome: 'Approved' }, { headline: 'Test paving', outcome: 'Approved', vote_yes: 5, vote_no: 2 }],
    [{ headline: 'Test rezoning', outcome: 'Denied' }, { headline: 'Test grant', outcome: 'Tabled' }, { headline: 'Test briefing', outcome: 'Presented' }],
  ]
  it('counts them by result, without the votes on agendas and minutes, and says how many meetings', () => {
    const data = latestResults(read)
    expect(data).toEqual({ total: 4, meetings: 2, by: { approved: 1, denied: 1, held: 1, neutral: 1 }, votes: { yes: 5, no: 2, decisions: 1 } })
    const html = draw(<LatestResultsView data={data} placeName="Testville" />)
    for (const words of ['1 of 4 decisions approved in Testville’s latest 2 meetings', 'Approved: 1', 'Denied: 1', 'On hold: 1', 'Votes recorded on 1 of them: 5 yes, 2 no.']) expect(html).toContain(words)
  })
  it('is left out when no decision was read', () => {
    expect(draw(<LatestResultsView data={latestResults([])} placeName="Testville" />)).toBe('')
  })
})

describe('a section that starts folded on a phone', () => {
  const html = draw(<PhoneFold title="Test section" link={{ to: '/x', label: 'All of it' }}>inside</PhoneFold>)
  it('is a real button that says it is closed and names what it opens', () => {
    const [, controls] = /<button type="button" aria-expanded="false" aria-controls="([^"]+)"/.exec(html)!
    expect(html).toContain(`<div id="${controls}" class="max-sm:hidden">`)
    expect(html).toMatch(/<h2[^>]*>[\s\S]*Test section[\s\S]*<\/h2>/)
  })
  it('folds on a phone only: the button is hidden on a wider screen, and nothing else is', () => {
    expect(html).toMatch(/<button[^>]*class="[^"]*\bsm:hidden\b/)
    expect(html).toContain('inside')
  })
})

describe('the links under a town’s name', () => {
  const links = () => [...draw(<TownLinks place={place} />).matchAll(/href="([^"]+)"/g)].map((m) => m[1]!.replace(/&amp;/g, '&'))
  it('opens the map on this state and county, and the town finder', () => {
    const [map, find, ...rest] = links()
    expect(map).toContain('map_state=AL')
    expect(map).toContain('county=01125')
    expect(find).toBe('/your-town?find=1')
    expect(rest).toEqual([])
  })
  it('adds the towns and topics a signed-in reader follows', () => {
    auth.isAuthenticated = true
    expect(links()[2]).toBe('/alerts')
    auth.isAuthenticated = false
  })
})

describe('the front page as a whole', () => {
  const page = (at: PlaceIdentity, seed: [readonly unknown[], unknown][]) => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    for (const [key, value] of seed) client.setQueryData(key, value)
    return renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <Routes>
            <Route element={<Outlet context={at} />}>
              <Route index element={<TownFrontPage />} />
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    )
  }
  const id = place.jurisdiction_id
  const everything: [readonly unknown[], unknown][] = [
    [bodiesQuery(id).queryKey, council],
    [['town', 'decision-topics', id], topics],
    [['local-finance', 'place', id], finance],
    [['town', 'latest-results', id], latestResults([[{ headline: 'Test paving', outcome: 'Approved' }]])],
  ]
  const at = (html: string, testId: string) => html.indexOf(`data-testid="${testId}"`)

  it('goes weekly email, who decides, topics, taxes, results, then the ways into the sections', () => {
    const html = page(place, everything)
    const order = [html.indexOf('id="town-follow"'), ...['who-decides', 'decision-topics', 'town-taxes', 'latest-results', 'town-teasers'].map((t) => at(html, t))]
    expect(order.every((i) => i > 0)).toBe(true)
    expect(order).toEqual([...order].sort((a, b) => a - b))
  })

  it('keeps the rest of the page for a town with no officials and no decisions', () => {
    const html = page(place, [[bodiesQuery(id).queryKey, bodies([])], [['town', 'decision-topics', id], { ...topics, total: 0, topics: [] }]])
    expect(at(html, 'who-decides')).toBe(-1)
    expect(at(html, 'decision-topics')).toBe(-1)
    for (const t of ['town-taxes', 'town-teasers']) expect(at(html, t)).toBeGreaterThan(0)
  })
})

describe('the public-safety headlines', () => {
  const news = (id: string, topic_slug: string) => ({ news_item_id: id, topic_slug, title: id }) as PublicSafetyNewsItem
  it('takes one from each topic in turn, so one topic never fills the list', () => {
    const items = [news('a1', 'a'), news('a2', 'a'), news('a3', 'a'), news('a4', 'a'), news('b1', 'b'), news('c1', 'c')]
    expect(safetyHeadlines(items).map((i) => i.news_item_id)).toEqual(['a1', 'b1', 'c1', 'a2'])
    expect(safetyHeadlines([])).toEqual([])
  })
})
