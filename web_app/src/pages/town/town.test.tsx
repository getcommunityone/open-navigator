// Your town pages (#4204). Names, figures and contacts here are test fixtures, not records.
import { readFileSync } from 'node:fs'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import type { EditionDetail, EditionLine } from '../../api/editions'
import type { NewsItem, NewsResponse } from '../../api/news'
import type { PlaceIdentity } from '../../api/places'
import { placeTabs } from '../../components/FollowTheMoney'
import { RecordingList } from '../../components/place/PastRecordings'
import { MoneyAndTalkChart, moneyTalkTitle } from '../../components/place/PlaceMoneyAndTalk'
import type { PlaceMoneyTalk } from '../../api/moneyTalk'
import TownFollow from '../../components/place/TownFollow'
import { cardTitle, comingUp, frontWeeks, linesComingUp, meetingsComingUp, storyLink, topStories, storyWeeks, TIME_NOT_POSTED, weekAgo } from '../../utils/townFront'
import type { UpcomingMeeting } from '../../api/townUpcomingMeetings'
import { shortDate, townCrumbs, townDateline, townPath, townPlaceholderTitle, townTabs } from '../../utils/townPaths'
import { DocumentYears } from '../MeetingDocuments'
import { ComingUp, LatestNews, NextEvents, TopStories } from './TownFrontPage'
import TownLayout, { isFrontPage, TownMasthead } from './TownLayout'
import TownNews from './TownNews'
import { ContactOfficials, contactLevel, LocalLaws, TownCommunity, TownMoney, TownMeetings } from './TownSections'
import { DistrictCard, SchoolsBody } from './TownSchools'
import {
  directionsHref,
  isPublicSafetyEvent,
  PublicSafetyBody,
  PublicSafetyEventsSection,
  PublicSafetyNewsSection,
} from './TownPublicSafety'
import { yourTownTarget } from './YourTown'

vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => undefined }),
}))

// The PDF viewer needs Promise.withResolvers, which CI's Node 20 doesn't have; these tests don't open a document.
// No saved town: the row of the reader's towns has its own test (components/place/myTowns.test.tsx, #5524).
vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null, setLocation: () => {} }) }))
vi.mock('../../components/DocumentViewer', () => ({ default: () => null }))
// The maps load lazily, and leaflet needs a window: it can finish loading after the tests and fail the run (#4118, #5971).
vi.mock('../../components/stance/StationClusterMap', () => ({ FireEmsStationMap: () => null, PoliceStationMap: () => null }))
vi.mock('../../components/place/HelpMap', () => ({ default: () => null }))
vi.mock('../../components/block/AroundMap', () => ({ default: () => null }))
// The tax steps need the reader's saved place; their own tests cover them.
vi.mock('../../components/MoneyGameModal', () => ({ default: () => null }))
// The control's own tests cover what it says; here it only has to be where the page ends.
vi.mock('../../components/actions/GiveLine', () => ({
  default: ({ action, stateCode }: { action: string; stateCode: string | null }) => <i data-give-line={stateCode} data-action={action} />,
}))

const town: PlaceIdentity = {
  jurisdiction_id: 'testville_0100001',
  name: 'Testville',
  jurisdiction_type: 'city',
  state_code: 'AL',
  state: 'Alabama',
  county_name: 'Test County',
  county_geoid: '01001',
  geoid: '0100001',
  shares_city_name: false,
}

const draw = (node: React.ReactNode, at = '/') =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[at]}>{node}</MemoryRouter>
    </QueryClientProvider>,
  )

const line = (over: Partial<EditionLine>): EditionLine =>
  ({
    weekly_edition_item_id: String(over.title),
    title: 'A title',
    summary: null,
    source_kind: 'meeting',
    source_id: 'x',
    source_url: 'https://example.gov/agenda',
    occurred_on: '2026-01-05',
    rank_in_section: 1,
    body_name: null,
    outcome: null,
    votes_yes: null,
    votes_no: null,
    from_name: null,
    ...over,
  }) as EditionLine

const edition = (sections: Partial<Record<'decisions' | 'meetings' | 'next_week', EditionLine[]>>, over = {}) =>
  ({ week_start: '2026-01-05', edition_kind: 'place', sections: { decisions: [], meetings: [], next_week: [], ...sections }, ...over }) as unknown as EditionDetail

describe('addresses and tabs', () => {
  it('names six tabs at most and keeps the rest behind More, each with its own address (#5765)', () => {
    const tabs = townTabs('testville_0100001')
    expect(tabs.map((t) => t.label)).toEqual(['Front Page', 'Meetings', 'Government', 'Taxes', 'Community', 'Our Town Weekly'])
    expect(new Set(tabs.map((t) => t.to)).size).toBe(tabs.length)
    expect(townTabs('testville_0100001', { weekly: false }).map((t) => t.label)).not.toContain('Our Town Weekly')
    // #4223: the Events tab is there only when the town has upcoming events.
    expect(tabs.map((t) => t.label)).not.toContain('Events')
    expect(townTabs('testville_0100001', { events: true }).map((t) => t.label).slice(2, 5)).toEqual(['Government', 'Events', 'Taxes'])
    // Owner, 2026-12-29 (#5628): News is second, and only when we hold a story about the town.
    expect(tabs.map((t) => t.label)).not.toContain('News')
    expect(townTabs('testville_0100001', { news: true }).slice(0, 2)).toMatchObject([{ label: 'Front Page' }, { label: 'News', to: '/jurisdiction/testville_0100001/news' }])
    // #4221: and the Schools tab only when it has public schools on file.
    expect(tabs.map((t) => t.label)).not.toContain('Schools')
    expect(townTabs('testville_0100001', { schools: true }).filter((t) => t.more).map((t) => t.label)).toEqual(['Schools', 'Community', 'Our Town Weekly'])
    // #4225: and the Public Safety tab only when it has a fire, EMS or police station on file.
    expect(tabs.map((t) => t.label)).not.toContain('Public Safety')
    expect(townTabs('testville_0100001', { schools: true, publicSafety: true }).filter((t) => t.more).map((t) => t.label)).toEqual([
      'Schools',
      'Public Safety',
      'Community',
      'Our Town Weekly',
    ])
    const all = townTabs('testville_0100001', { events: true, news: true, schools: true, publicSafety: true })
    expect(all.filter((t) => !t.more).map((t) => t.label)).toEqual(['Front Page', 'News', 'Meetings', 'Government', 'Events', 'Taxes'])
    expect(townPath('testville_0100001', 'meetings')).toBe('/jurisdiction/testville_0100001/meetings')
  })

  it('links the state and the county, and stops at a county for a county', () => {
    expect(townCrumbs(town).map((c) => c.label)).toEqual(['Alabama', 'Test County', 'Testville'])
    expect(townCrumbs(town)[1]!.to).toBe('/jurisdiction/01001')
    expect(townCrumbs({ ...town, name: 'Test County', jurisdiction_type: 'county' }).map((c) => c.label)).toEqual(['Alabama', 'Test County'])
    expect(townCrumbs({ ...town, county_name: null, county_geoid: null }).map((c) => c.label)).toEqual(['Alabama', 'Testville'])
  })

  it('knows the front page from the pages under it', () => {
    expect(isFrontPage('/jurisdiction/testville_0100001')).toBe(true)
    expect(isFrontPage('/jurisdiction/testville_0100001/meetings')).toBe(false)
    expect(isFrontPage('/this-week/testville_0100001')).toBe(false)
  })

  it('opens the place in the address, then the saved one, then asks', () => {
    const saved = { state: 'AL', city: 'Testville' }
    expect(yourTownTarget(new URLSearchParams('state=ga&city=Other'), saved)).toEqual({ state: 'GA', city: 'Other' })
    expect(yourTownTarget(new URLSearchParams(), saved)).toEqual({ state: 'AL', city: 'Testville' })
    expect(yourTownTarget(new URLSearchParams(), { state: 'AL', county: 'Test County' })).toEqual({ state: 'AL', city: 'Test County' })
    expect(yourTownTarget(new URLSearchParams('state=GA'), saved)).toBeNull()
    expect(yourTownTarget(new URLSearchParams('state=AL'), saved)).toEqual({ state: 'AL', city: 'Testville' })
    expect(yourTownTarget(new URLSearchParams(), { state: 'AL' })).toBeNull()
    expect(yourTownTarget(new URLSearchParams(), null)).toBeNull()
  })
})

describe('money and talk on the Government tab (#4226)', () => {
  const cat = (category: string, budget: number, decisions: number) => ({
    category, budget_amount: budget * 1000, budget_share_pct: budget, decision_count: decisions, decision_share_pct: decisions,
  })
  const data = (over: Partial<PlaceMoneyTalk> = {}): PlaceMoneyTalk => ({
    jurisdiction_id: town.jurisdiction_id, available: true, fiscal_year: '2023', total_decisions: 100,
    first_month: '2024-06', last_month: '2026-12', source: 'Census; meetings',
    categories: [cat('Public Safety', 30, 6), cat('Infrastructure & Highways', 10, 19)], ...over,
  })

  it('says where the money goes and where the decisions are, from the figures', () => {
    expect(moneyTalkTitle(data(), 'Testville')).toBe(
      'Testville spends the most on public safety, but its meetings decide most often on infrastructure and highways',
    )
    expect(moneyTalkTitle(data({ categories: [cat('Education', 40, 20), cat('Utilities', 5, 2)] }), 'Testville')).toBe(
      'Testville spends the most on education, and its meetings decide on it most too',
    )
  })

  it('draws both shares for each category, with the key, the year and the span', () => {
    const html = draw(<MoneyAndTalkChart data={data()} placeName="Testville" />)
    expect(html).toContain('data-chart-legend')
    expect(html).toContain('Share of spending')
    expect(html).toContain('Share of decisions')
    expect(html).toContain('fiscal year 2023')
    expect(html).toContain('100 decisions its meetings made from June 2024 to December 2026')
    expect(html).toContain('30%')
    expect(html).toContain('19%')
  })

  it('draws nothing when the town lacks either side', () => {
    expect(draw(<MoneyAndTalkChart data={data({ available: false, categories: [] })} placeName="Testville" />)).toBe('')
  })
})

describe('local news on the front page (#4219)', () => {
  const story = (n: number, over: Partial<NewsItem> = {}) =>
    ({ news_story_id: `s${n}`, title: `Council story ${n}`, title_marked: '', url: `https://news.example/${n}`, url_kind: 'article', publisher: 'Example Times', story_at: '2026-12-01T12:00:00Z', ...over }) as NewsItem
  const page = (items: NewsItem[]) => ({ items, total: items.length, checked_through: null, topic_tracked: null }) as unknown as NewsResponse

  it('shows three stories with a clean pager and no inner scrollbar', () => {
    const html = draw(<LatestNews data={page([1, 2, 3, 4].map((n) => story(n)))} place={town} />)
    expect(html).toContain('Testville in the news')
    expect(html).not.toContain('overflow-y-auto')
    expect(html).toContain('data-testid="latest-news-pager"')
    expect(html).toContain('Showing 1–3 of 4')
    expect(html).toContain('Page 1 of 2')
    expect(html).toContain('href="/news/s1"')
    expect(html).not.toContain('href="https://news.example/1"')
    expect(html).toContain('Example Times')
    expect(html).not.toContain('Council story 4')
    expect(html).not.toContain('href="/jurisdiction/testville_0100001/news"')
  })

  it('never shows a search as the story itself', () => {
    const html = draw(<LatestNews data={page([story(1, { url_kind: 'search', url: 'https://search.example/?q=1' })])} place={town} />)
    expect(html).toMatch(/<h3[^>]*><a [^>]*href="\/news\/s1"[^>]*>Council story 1<\/a><\/h3>/)
    expect(html).toContain('Search for this story')
  })

  it('draws nothing when there is no story', () => {
    expect(draw(<LatestNews data={page([])} place={town} />)).toBe('')
    expect(draw(<LatestNews data={undefined} place={town} />)).toBe('')
  })

  it('shows a custom heading and subtitle when falling back to state news', () => {
    const html = draw(
      <LatestNews
        data={page([story(1)])}
        place={town}
        title="GA news"
        subtitle="No stories matched Testville directly yet. Recent stories from across GA:"
      />,
    )
    expect(html).toContain('GA news')
    expect(html).toContain('No stories matched Testville directly yet. Recent stories from across GA:')
  })

  it('says under the heading when the news was last checked, and nothing when unknown (#5673)', () => {
    const checked = { ...page([story(1)]), checked_at: '2026-12-15T12:00:00Z' }
    const html = draw(<LatestNews data={checked} place={town} />)
    expect(html).toMatch(/in the news<\/h2><p [^>]*data-testid="news-checked">News last checked Dec 15/)
    expect(draw(<LatestNews data={page([story(1)])} place={town} />)).not.toContain('News last checked')
  })

  it('says it on the Local News tab too, even with no story to show (#5673)', () => {
    const client = new QueryClient()
    client.setQueryData(['town', 'news', town.jurisdiction_id], { ...page([]), checked_at: '2026-12-15T12:00:00Z' })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={['/jurisdiction/testville_0100001/news']}>
          <Routes>
            <Route path="/jurisdiction/:jurisdictionId" element={<Outlet context={town} />}>
              <Route path="news" element={<TownNews />} />
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('News last checked Dec 15')
    expect(html).toContain('data-testid="no-news"')
  })

  it('mixes the lead news card into TopStories above the fold with its own kicker (#5053)', () => {
    const edition = {
      jurisdiction_id: town.jurisdiction_id,
      week_start: '2026-12-07',
      edition_kind: 'town',
      is_live: false,
      sections: {
        decisions: [],
        meetings: [
          { weekly_edition_item_id: 'm1', source_id: 'openpublica:m1', source_kind: 'meeting', section: 'meetings', title: 'Council Meeting 1', occurred_on: '2026-12-08', body_name: 'City Council', rank_in_section: 1 },
          { weekly_edition_item_id: 'm2', source_id: 'openpublica:m2', source_kind: 'meeting', section: 'meetings', title: 'Council Meeting 2', occurred_on: '2026-12-09', body_name: 'Zoning Board', rank_in_section: 2 },
          { weekly_edition_item_id: 'm3', source_id: 'openpublica:m3', source_kind: 'meeting', section: 'meetings', title: 'Council Meeting 3', occurred_on: '2026-12-10', body_name: 'Planning Board', rank_in_section: 3 },
        ],
      },
    } as unknown as EditionDetail
    const html = draw(
      <TopStories
        edition={edition}
        place={town}
        today="2026-12-21"
        leadNews={story(99, { title: 'Major transit vote scheduled', publisher: 'Metro Daily' })}
        newsLabel="GA news"
      />,
    )
    expect(html).toContain('data-testid="top-story-news-card"')
    expect(html).toContain('GA news')
    expect(html).toContain('Major transit vote scheduled')
    expect(html).toContain('href="/news/s99"')
    expect(html).toContain('From Testville meetings and GA news')
  })
})

describe('the dateline (#4326)', () => {
  const at = new Date(2026, 11, 17)
  it('names the county and state only as far as the record goes', () => {
    expect(townDateline(town, at)).toBe('Thursday, December 17 • Test County, AL')
    expect(townDateline({ ...town, county_name: null }, at)).toBe('Thursday, December 17 • Alabama')
    expect(townDateline({ ...town, jurisdiction_type: 'county' }, at)).toBe('Thursday, December 17 • Alabama')
    expect(townDateline({ ...town, jurisdiction_type: 'state' }, at)).toBe('Thursday, December 17')
  })
})

describe('the masthead', () => {
  const at = new Date(2026, 11, 16)
  it('has the date, the name as the heading, a link per tab, and one subscribe action (release review 2026-12-18)', () => {
    const html = draw(<TownMasthead place={town} photo={null} front today={at} />, '/jurisdiction/testville_0100001')
    expect(html).toContain('Wednesday, December 16 • Test County, AL')
    expect(html).toMatch(/<h1[^>]*>Testville<\/h1>/)
    for (const t of townTabs(town.jurisdiction_id)) expect(html).toContain(`href="${t.to}"`)
    expect(html.match(/aria-current="page"/g)).toHaveLength(2) // the crumb and the open tab
    expect(html.match(/Get weekly updates/g)).toHaveLength(1)
    // One button for choosing a town, and no menu (#5803).
    expect(html.match(/data-testid="(make-my-town|change-town)"/g)).toHaveLength(1)
    for (const gone of ['>Map<', 'Find another town', 'Manage towns and topics', 'aria-label="Save Testville']) expect(html).not.toContain(gone)
    // Follow and topic alerts are in the box Get weekly updates opens (TownFollow), not beside it.
    expect(html).not.toContain('aria-label="Follow Testville"')
    expect(html).not.toContain('Get alerts')
  })

  it('names the open section on More when it is one of those behind it (#5765)', () => {
    const at0 = at
    const more = (at: string) => draw(<TownMasthead place={town} photo={null} front={false} today={at0} />, at).split('data-testid="town-more"')[1]!
    const front = more('/jurisdiction/testville_0100001')
    expect(front).toMatch(/aria-expanded="false"[^>]*>More</)
    expect(front).toMatch(/<ul id="town-more-list" hidden=""/)
    expect(more('/jurisdiction/testville_0100001/community')).toMatch(/More, open: <\/span>Community</)
  })

  it('keeps three tabs in the row on a phone and lists the rest behind More there, each once at any width (#5863)', () => {
    const html = draw(<TownMasthead place={town} photo={null} front={false} news today={at} />, '/jurisdiction/testville_0100001/government')
    const [row, more] = html.split('data-testid="town-more"') as [string, string]
    const tab = (part: string, label: string) => new RegExp(`<li class="([^"]*)"><a [^>]*>${label}</a>`).exec(part)?.[1]
    for (const label of ['Front Page', 'News', 'Meetings']) {
      expect(tab(row, label), label).not.toContain('hidden')
      expect(tab(more, label), label).toBeUndefined()
    }
    for (const label of ['Government', 'Taxes']) {
      expect(tab(row, label), label).toContain('max-sm:hidden')
      expect(tab(more, label), label).toBe('sm:hidden')
    }
    // The open one's name is on the button on a phone alone: from 640 px it is in the row.
    expect(more).toMatch(/<span class="sm:hidden"><span class="sr-only">More, open: <\/span>Government<\/span><span class="max-sm:hidden">More<\/span>/)
  })

  it('says "Around" the approved nickname, linked to its source, and nothing without one (#4212)', () => {
    const html = draw(
      <TownMasthead place={{ ...town, nickname: 'T-Town', nickname_source_url: 'https://www.wikidata.org/wiki/Q1' }} photo={null} front today={at} />,
      '/jurisdiction/testville_0100001',
    )
    expect(html).toMatch(/Around <a [^>]*href="https:\/\/www.wikidata.org\/wiki\/Q1"[^>]*>T-Town<\/a>/)
    expect(draw(<TownMasthead place={town} photo={null} front today={at} />, '/jurisdiction/testville_0100001')).not.toContain('Around')
  })

  it('links to no weekly edition when the town has none', () => {
    const html = draw(<TownMasthead place={town} photo={null} front weekly={false} today={at} />, '/jurisdiction/testville_0100001')
    expect(html).not.toContain('/this-week/')
    expect(html).toContain('Get weekly updates')
  })

  it('draws no photo when there is none, and leaves the heading to a section page', () => {
    const html = draw(<TownMasthead place={town} photo={null} front={false} today={at} />, '/jurisdiction/testville_0100001/money')
    expect(html).not.toContain('<img')
    expect(html).not.toContain('<h1')
  })
})

describe('the front page', () => {
  const video = 'https://www.youtube.com/watch?v=abcdefghijk'
  it('leads with decisions, then meetings none of them came from', () => {
    const e = edition({
      decisions: [line({ title: 'Second', rank_in_section: 2, source_kind: 'decision' }), line({ title: 'First', source_kind: 'decision', source_url: video })],
      meetings: [line({ title: 'Same meeting', source_url: video }), line({ title: 'Other meeting', rank_in_section: 2 })],
    })
    expect(topStories(e).map((l) => l.title)).toEqual(['First', 'Second', 'Other meeting'])
    expect(topStories(null)).toEqual([])
    expect(draw(<TopStories edition={edition({})} place={town} today="2026-12-17" />)).toBe('')
  })

  it('puts every story on a card with its picture, its own words and its link (#4369)', () => {
    const e = edition({
      decisions: [
        line({ title: 'Brewery permit', source_kind: 'decision', source_id: 'd1', subject: 'ZONING_AND_LAND_USE', outcome: 'Approved', occurred_on: '2026-12-08' }),
        line({ title: 'Agreement 12', source_kind: 'decision', subject: 'Public Works', rank_in_section: 2 }),
      ],
      meetings: [line({ title: 'Pre-Council Briefing - Dec 08, 2026', occurred_on: '2026-12-08', source_url: video })],
    })
    const html = draw(<TopStories edition={e} place={town} today="2026-12-17" />)
    expect([...html.matchAll(/data-story-picture="([^"]+)"/g)].map((m) => m[1])).toEqual(['bars-and-restaurants', 'construction', 'public-meeting'])
    expect(html).toContain('href="/decisions/d1"')
    expect(html).toContain('href="/meetings/video/abcdefghijk"')
    expect(html).toContain('>Zoning and land use<')
    expect(html).toContain('>Public meeting<')
    expect(html).toContain('data-testid="story-card-outcome">Approved<')
    expect(html).toContain('Tue, Dec 8')
    expect(html).toContain('>Pre-Council Briefing</a>') // the date is on the line under it
    expect(html).not.toContain('not photos of real places') // the line under the cards is gone (#4788)
  })

  it('names the meeting, colours only the outcome chip, and never titles a held item "Approve" (#5093)', () => {
    const client = new QueryClient()
    client.setQueryData(['meeting-headline', 'v1'], {
      event_decision_id: 'd1',
      headline: 'Approve outdoor festival review ordinance substitute',
      outcome: 'Held',
      primary_theme: 'Parks and Recreation',
      vote_tally: { yes: 5, no: 0 },
      approvedCount: 3,
      deniedCount: 0,
      heldCount: 4,
      otherCount: 0,
    })
    const body = 'Community Development and Human Services Committee'
    const e = edition({ meetings: [line({ title: 'Community Dev. Committee Meeting', source_id: 'v1', source_url: video, body_name: body, occurred_on: '2026-12-16' })] })
    const news = { news_story_id: 'n1', title: 'A headline', publisher: 'Test Paper' } as NewsItem
    const html = renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <TopStories edition={e} place={town} today="2026-12-23" leadNews={news} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('>Outdoor festival review</a>')
    expect(html).toContain(`data-testid="story-card-meeting-name">${body} · Wed, Dec 16<`)
    expect(html).toContain('story-card__chip--held" data-testid="story-card-outcome">On hold<')
    expect(html).toContain('5–0 vote')
    expect(html).toContain('7 decisions: 3 approved, 4 on hold')
    expect(html).toContain('data-story-picture="events"')
    expect(html).not.toContain('story-card__title--')
    expect([...html.matchAll(/story-card__tag--(\w+)/g)].map((m) => m[1])).toEqual(['meeting', 'news'])
    const css = readFileSync(new URL('../../components/place/StoryCard.css', import.meta.url), 'utf8')
    expect(css.match(/\.story-card__subtitle \{([^}]*)\}/)?.[1]).not.toContain('nowrap')
  })

  it('credits each card picture in its corner: AI, CC0, with links to how it is made and the licence (#4788)', () => {
    const e = edition({ decisions: [line({ title: 'Brewery permit', source_kind: 'decision', source_id: 'd1' })] })
    const html = draw(<TopStories edition={e} place={town} today="2026-12-17" />)
    const credit = html.match(/<p class="story-card__credit"[^>]*>(.*?)<\/p>/)?.[1] ?? ''
    expect(credit.replace(/<[^>]+>/g, '')).toBe('AI illustration, CC0, via Google Gemini')
    expect(credit).toContain('/development/story-pictures#where-the-pictures-come-from')
    expect(credit).toContain('href="https://creativecommons.org/publicdomain/zero/1.0/"')
    expect(credit.match(/target="_blank" rel="noopener noreferrer"/g)).toHaveLength(2)
    // It sits above the card's own link (the headline's ::after fills the card from the words' layer, z-index 1), and
    // nothing clips its links' focus ring.
    const css = readFileSync(new URL('../../components/place/StoryCard.css', import.meta.url), 'utf8')
    const rule = css.match(/\.story-card__credit \{([^}]*)\}/)?.[1] ?? ''
    expect(rule).toContain('position: absolute')
    expect(rule).toContain('z-index: 2')
    expect(rule).not.toContain('overflow')
    expect(css).toMatch(/\.story-card__text \{[^}]*z-index: 1/)
  })

  it('leads with this week so far when the week is still going (#4584)', () => {
    const sections = { meetings: [line({ title: 'City Council', occurred_on: '2026-12-15', source_url: video })] }
    const live = draw(<TopStories edition={edition(sections, { week_start: '2026-12-14', is_live: true })} place={town} today="2026-12-18" />)
    expect(live).toContain('this week so far (')
    const done = draw(<TopStories edition={edition(sections, { week_start: '2026-12-07' })} place={town} today="2026-12-18" />)
    expect(done).toContain('last week (')
    expect(done).not.toContain('so far')
  })

  it('says how long ago the week was, and offers pills for the other weeks (#4395)', () => {
    expect(weekAgo('2026-12-14', '2026-12-17')).toBe('This week')
    expect(weekAgo('2026-12-07', '2026-12-17')).toBe('Last week')
    expect(weekAgo('2026-12-07', '2026-12-14')).toBe('Last week') // a Monday
    expect(weekAgo('2026-12-07', '2026-12-20')).toBe('Last week') // a Sunday
    expect(weekAgo('2026-11-23', '2026-12-17')).toBe('3 weeks ago')
    expect(weekAgo('2026-11-02', '2026-12-17')).toBeNull()
    expect(storyWeeks([
      { week_start: '2026-12-07', is_quiet: false },
      { week_start: '2026-11-30', is_quiet: true },
      { week_start: '2026-11-23', is_quiet: false },
      { week_start: '2026-11-16', is_quiet: false },
      { week_start: '2026-11-09', is_quiet: false },
    ])).toEqual(['2026-12-07', '2026-11-23', '2026-11-16'])
    const e = edition({ meetings: [line({ title: 'A meeting' })] }, { week_start: '2026-12-07' })
    const html = draw(<TopStories edition={e} place={town} today="2026-12-17" weeks={['2026-12-07', '2026-11-23']} onPick={() => {}} />)
    expect(html).toContain('From Testville meetings, last week (7–13 December 2026)')
    expect(html).toMatch(/aria-pressed="true"[^>]*>Last week</)
    expect(html).toMatch(/aria-pressed="false"[^>]*>3 weeks ago</)
    expect(draw(<TopStories edition={e} place={town} today="2026-12-17" weeks={['2026-12-07']} onPick={() => {}} />)).not.toContain('aria-pressed')
    const empty = edition({}, { week_start: '2026-11-23' })
    expect(draw(<TopStories edition={empty} place={town} today="2026-12-17" weeks={['2026-12-07', '2026-11-23']} onPick={() => {}} />)).toContain('No top stories that week')
  })

  it("drops a date from a card's title only when it is the date the card shows", () => {
    expect(cardTitle({ title: 'Board Meeting - Dec 08, 2026', occurred_on: '2026-12-08' })).toBe('Board Meeting')
    expect(cardTitle({ title: 'Board Meeting - Dec 08, 2026', occurred_on: '2026-12-09' })).toBe('Board Meeting - Dec 08, 2026')
    expect(cardTitle({ title: 'Contract for May 1, 2026', occurred_on: '2026-05-01' })).toBe('Contract for May 1, 2026')
    expect(cardTitle({ title: null, occurred_on: null })).toBe('')
  })

  it("says a county's stories come from the places in it", () => {
    const sections = { meetings: [line({ title: 'A meeting', from_name: 'Testville, Alabama' })] }
    expect(draw(<TopStories edition={edition(sections)} place={town} today="2026-12-17" />)).toContain('From Testville meetings')
    const html = draw(<TopStories edition={edition(sections, { edition_kind: 'county_rollup' })} place={{ name: 'Test County' }} today="2026-12-17" />)
    expect(html).toContain('From meetings across Test County')
    expect(html).toContain('Testville, Alabama')
  })

  it('opens our own page for a decision or a meeting, and never an off-site page (#4890)', () => {
    expect(storyLink(line({ source_kind: 'decision', source_id: 'd1' }))).toBe('/decisions/d1')
    expect(storyLink(line({ source_url: video }))).toBe('/meetings/video/abcdefghijk')
    const op = line({ source_id: 'openpublica:6a8e5d4821c997fc88e9f3c9', source_url: 'https://www.openpublica.com/meetings/6a8e5d4821c997fc88e9f3c9' })
    expect(storyLink(op)).toBe('/meetings/openpublica/6a8e5d4821c997fc88e9f3c9')
    expect(storyLink(line({ source_id: 'granicus:dakota.granicus.com:clip1129', source_url: 'https://dakota.granicus.com/MediaPlayer.php?clip_id=1129' }))).toBeNull()
    expect(storyLink(line({}))).toBeNull()
    const topic = (over: Partial<EditionLine>) => line({ source_kind: 'topic', source_id: 'md5', start_seconds: 95, ...over })
    expect(storyLink(topic({ source_url: video }))).toBe('/meetings/video/abcdefghijk?t=95')
    expect(storyLink(topic({ source_url: 'https://www.openpublica.com/meetings/6a8e5d4821c997fc88e9f3c9' }))).toBe('/meetings/openpublica/6a8e5d4821c997fc88e9f3c9?t=95')
    expect(storyLink(topic({}))).toBeNull()
    expect(storyLink(topic({ source_url: 'https://www.openpublica.com/meetings/abc123', start_seconds: 95.6 }))).toBe('/meetings/openpublica/abc123?t=95')
    expect(storyLink(line({ source_kind: 'upcoming', source_url: video }))).toBeNull()
  })

  it('draws a tile that opens our meeting page in the same tab, or no link at all (#4890)', () => {
    const op = line({ title: 'Council meeting', source_id: 'openpublica:6a8e5d4821c997fc88e9f3c9', source_url: 'https://www.openpublica.com/meetings/6a8e5d4821c997fc88e9f3c9' })
    const title = (html: string) => html.match(/<h3 class="story-card__title">(.*?)<\/h3>/)?.[1] ?? ''
    const linked = draw(<TopStories edition={edition({ meetings: [op] })} place={town} today="2026-12-17" />)
    expect(title(linked)).toContain('href="/meetings/openpublica/6a8e5d4821c997fc88e9f3c9"')
    expect(title(linked)).not.toContain('_blank')
    expect(linked).not.toContain('openpublica.com')
    expect(linked).toContain('story-card--linked')
    const clip = line({ title: 'Board clip', source_id: 'granicus:dakota.granicus.com:clip1129', source_url: 'https://dakota.granicus.com/MediaPlayer.php?clip_id=1129' })
    const plain = draw(<TopStories edition={edition({ meetings: [clip] })} place={town} today="2026-12-17" />)
    expect(title(plain)).not.toContain('<a')
    expect(title(plain)).toContain('Board clip')
    expect(plain).not.toContain('story-card--linked')
    expect(plain).not.toContain('granicus.com')
  })

  it('lists only what is today or later, and nothing when there is none', () => {
    const e = edition({ next_week: [line({ title: 'Past', occurred_on: '2026-01-01' }), line({ title: 'Later', occurred_on: '2026-01-09' }), line({ title: 'Now', occurred_on: '2026-01-06' })] })
    const up = comingUp(e, '2026-01-06')
    expect(up.map((l) => l.title)).toEqual(['Now', 'Later'])
    expect(draw(<ComingUp items={linesComingUp(up)} today="2026-01-06" place={town} />)).toContain('Today')
    expect(draw(<ComingUp items={[]} today="2026-01-06" place={town} />)).toBe('')
  })

  // Release review 2026-12-18: a place's Coming up is its posted meetings, with the time (or that none is posted) and room.
  const meeting = (over: Partial<UpcomingMeeting> = {}): UpcomingMeeting => ({
    upcoming_meeting_id: 'm1', date: '2026-12-22', time: null, body_name: 'City Council', title: 'City Council Meeting',
    location: 'Council Chamber', source_url: 'https://example.gov/notice', tentative: false, canceled: false, ...over,
  }) // prettier-ignore

  it('lists posted meetings with their time, or "Time not posted", and their room', () => {
    const items = meetingsComingUp([meeting(), meeting({ upcoming_meeting_id: 'm2', date: '2026-12-29', time: '5:30 PM', location: null })], '2026-12-18')
    const html = draw(<ComingUp items={items} today="2026-12-18" place={town} />)
    // The date is on the badge (#5402); the line under the title gives the time and room.
    expect(html).toContain('dateTime="2026-12-22"')
    expect(html).toContain('Time not posted')
    expect(html).toContain('Council Chamber')
    expect(html).toContain('dateTime="2026-12-29"')
    expect(html).toContain('5:30 PM')
    expect(html).toContain('href="https://example.gov/notice"')
    expect(TIME_NOT_POSTED).toBe('Time not posted')
  })

  it('shows a coming meeting\'s title as plain words, with its source as a link of its own (#4912)', () => {
    const items = meetingsComingUp([meeting(), meeting({ upcoming_meeting_id: 'm2', agenda_url: 'https://example.gov/agenda.pdf' })], '2026-12-18')
    const html = draw(<ComingUp items={items} today="2026-12-18" place={town} />)
    expect(html).toContain('>City Council Meeting</h3>')
    expect(html).toMatch(/<a href="https:\/\/example\.gov\/notice" target="_blank" rel="noopener noreferrer"[^>]*>.*View the meeting notice.*<\/a>/)
    expect(html).toMatch(/<a href="https:\/\/example\.gov\/agenda\.pdf" target="_blank" rel="noopener noreferrer"[^>]*>.*View the agenda.*<\/a>/)
    expect(html).not.toMatch(/>City Council Meeting<\/a>/)
    const rollup = linesComingUp([line({ title: 'Board', source_kind: 'upcoming', source_url: 'https://example.gov/x' })])
    expect(rollup[0]).toMatchObject({ href: 'https://example.gov/x', hrefLabel: 'View the source' })
  })

  it('drops a meeting before today, and marks a canceled one', () => {
    const items = meetingsComingUp([meeting({ date: '2026-12-15', title: 'Past' }), meeting({ upcoming_meeting_id: 'm3', canceled: true })], '2026-12-18')
    expect(items.map((m) => m.title)).toEqual(['City Council Meeting'])
    expect(draw(<ComingUp items={items} today="2026-12-18" place={town} />)).toContain('Canceled')
    expect(meetingsComingUp(undefined, '2026-12-18')).toEqual([])
  })

  it('a county edition keeps its agenda items, each naming its place', () => {
    const items = linesComingUp([line({ title: 'Board', occurred_on: '2026-12-22', from_name: 'Testville, Alabama' })])
    const html = draw(<ComingUp items={items} today="2026-12-18" place={town} />)
    expect(html).toContain('dateTime="2026-12-22"')
    expect(html).toContain('Testville, Alabama')
  })

  it('leads with the newest week that had meetings', () => {
    expect(frontWeeks([{ week_start: 'b', is_quiet: true }, { week_start: 'a', is_quiet: false }])).toEqual({ lead: 'a', newest: 'b' })
    expect(frontWeeks([])).toEqual({ lead: undefined, newest: undefined })
  })

  it('hides the local events badge at 0 and labels it clearly above 0 (#5094)', () => {
    const e = edition({ meetings: [line({ title: 'Story' })] })
    const hidden = draw(<TopStories edition={e} place={town} today="2026-12-18" eventsBadge={{ count: 0, to: '/place/t/events', label: 'Local events' }} />)
    expect(hidden).not.toContain('upcoming-events-badge')
    const shown = draw(
      <TopStories
        edition={e}
        place={town}
        today="2026-12-18"
        eventsBadge={{ count: 4, to: '/place/t/events', label: 'Local events', title: 'Shows, festivals, city and nonprofit events.' }}
      />,
    )
    expect(shown).toContain('upcoming-events-badge')
    expect(shown).toContain('Local events')
    expect(shown).toContain('Shows, festivals, city and nonprofit events.')
    expect(shown).toContain('>4<')
  })

  it('labels Coming up as public meetings (#5094)', () => {
    const html = draw(<ComingUp items={meetingsComingUp([meeting()], '2026-12-18')} today="2026-12-18" place={town} />)
    expect(html).toContain('Public meetings')
  })
})

describe('what each tab ends in', () => {
  it('Front Page: the weekly email, with links to the editions', () => {
    const html = draw(<TownFollow place={town} kind="weekly" />)
    expect(html).toContain('Set up alerts') // moved here from the masthead (release review 2026-12-18)
    expect(html).toContain('href="/settings?section=account&amp;tab=following"')
    expect(html).toContain('What&#x27;s happening in Testville?')
    expect(html).toContain('every Monday')
    expect(html).toContain('href="/this-week/testville_0100001/archive"')
  })

  it('Front Page: lists recent and prior weekly issues when editions are cached (#5394)', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    qc.setQueryData(['editions', 'list', town.jurisdiction_id], {
      jurisdiction_id: town.jurisdiction_id,
      display_name: 'Testville, Alabama',
      edition_kind: 'place',
      editions: [
        {
          week_start: '2026-12-14',
          week_end: '2026-12-20',
          meeting_count: 2,
          decision_count: 1,
          pending_analysis_count: 0,
          upcoming_count: 0,
          topic_count: 3,
          is_quiet: false,
          is_live: false,
          published_at: '2026-12-21T12:00:00Z',
        },
        {
          week_start: '2026-12-07',
          week_end: '2026-12-13',
          meeting_count: 0,
          decision_count: 0,
          pending_analysis_count: 0,
          upcoming_count: 0,
          topic_count: 0,
          is_quiet: true,
          is_live: false,
          published_at: '2026-12-14T12:00:00Z',
        },
      ],
      reason: null,
    })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <TownFollow place={town} kind="weekly" />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('data-testid="town-prior-issues"')
    expect(html).toContain('href="/this-week/testville_0100001/2026-12-14"')
    expect(html).toContain('14–20 December 2026')
    expect(html).toContain('Latest')
    expect(html).toContain('href="/this-week/testville_0100001/2026-12-07"')
    expect(html).toContain('7–13 December 2026')
    expect(html).toContain('no meetings')
  })

  it('Meetings and Show me my money: the weekly email, with no edition links', () => {
    const html = draw(<TownFollow place={town} kind="follow" />)
    expect(html).toContain('What&#x27;s happening in Testville?')
    expect(html).not.toContain('/this-week/')
  })

  const official = {
    official_id: 'o1', name: 'Pat Example', office: 'Mayor', level: 'local' as const, district: null, phone: '205-555-0100',
    email: 'mayor@example.gov', contact_url: null, source_url: null, jurisdiction: 'Testville Government', state_code: 'AL',
  }
  const contacts = { state_code: 'AL', city: 'Testville', available: true, officials: [official], office_contact: null }

  it('Government: calling or emailing an official', () => {
    const html = draw(<ContactOfficials contacts={contacts} place={town} />)
    expect(html).toContain('Contact your officials')
    expect(html).toContain('Mayor Pat Example')
    expect(html).toContain('Call')
    expect(html).toContain('Email')
  })

  it('Government: the general office when no official has a contact, and nothing when neither is on record', () => {
    const office = { phone: '205-555-0199', email: null, source_url: null }
    expect(draw(<ContactOfficials contacts={{ ...contacts, officials: [], office_contact: office }} place={town} />)).toContain('tel:2055550199')
    expect(draw(<ContactOfficials contacts={{ ...contacts, officials: [] }} place={town} />)).toBe('')
    expect(draw(<ContactOfficials contacts={{ ...contacts, available: false }} place={town} />)).toBe('')
  })

  it('Government: the council is named when we hold no phone or email for its members (#5794)', () => {
    const members = [
      { official_id: 'official_page:1', name: 'Lee Sample', office: 'Council Member - Place 2', contact_url: 'https://example.gov' },
      { official_id: 'official_page:2', name: 'Ann Example', office: null, contact_url: null },
    ]
    const html = draw(<ContactOfficials contacts={{ ...contacts, officials: [], members }} place={town} />)
    expect(html).toContain('Who represents you')
    expect(html).toContain('Lee Sample')
    expect(html).toContain('Council Member - Place 2')
    expect(html).toContain('We have no official phone or email for these officials')
    expect(html).not.toContain('Source:')
    expect(html).toContain('https://example.gov')
    expect(html).not.toContain('Contact your officials')
    expect(html).not.toMatch(/tel:|mailto:/)
    // both lists when some officials do have a contact
    const both = draw(<ContactOfficials contacts={{ ...contacts, members }} place={town} />)
    expect(both).toContain('Who represents you')
    expect(both).toContain('Contact your officials')
  })

  it('Government: a mayor from an outside list shows with its source (#5934)', () => {
    const members = [{ official_id: 'uscm:1', name: 'Pat Sample', office: 'Mayor', contact_url: null, source_name: 'U.S. Conference of Mayors' }]
    const html = draw(<ContactOfficials contacts={{ ...contacts, officials: [], members }} place={town} />)
    expect(html).toContain('Pat Sample')
    expect(html).toContain('Source: U.S. Conference of Mayors')
    expect(html).toContain('for this official')
  })

  it('asks only the list that covers the place: a county its officers, a town its own', () => {
    const level = (jurisdiction_type: string, shares_city_name = false) => contactLevel({ jurisdiction_type, shares_city_name })
    expect([level('county'), level('city'), level('town'), level('school_district')]).toEqual(['county', 'city', 'city', null])
    expect(level('town', true)).toBeNull()
  })

  const tab = (path: string, page: JSX.Element) =>
    draw(
      <Routes>
        <Route path="/jurisdiction/:jurisdictionId" element={<Outlet context={town} />}>
          <Route path={path} element={page} />
        </Route>
      </Routes>,
      `/jurisdiction/testville_0100001/${path}`,
    )

  it('Community never asks for money: a reader there may need help now (#4288)', () => {
    const html = tab('community', <TownCommunity />)
    expect(html).toContain('Community in Testville')
    expect(html).not.toContain('data-give-line')
  })

  it('Where your taxes go: ends with the $1 ask, in this state, tied to no earlier action (#4288)', () => {
    expect(tab('money', <TownMoney />)).toMatch(/<i data-give-line="AL" data-action=""><\/i><\/div>$/)
  })
})

describe('sections', () => {
  it('folds the agendas into one line per year', () => {
    const meeting = { doc_date: '2026-01-05', body_name: 'Council', event_meeting_id: null, documents: [] }
    const html = draw(<DocumentYears years={[{ year: '2026', meetings: [meeting, { ...meeting, body_name: 'Board' }] as never }]} jurisdictionId="testville_0100001" />)
    expect(html).toContain('2 meetings')
    expect(html).toContain('<details')
    expect(html).not.toMatch(/<details[^>]* open/)
  })

  it('draws nothing on Meetings for a link that asked for help: it moves to Community', () => {
    const at = (url: string) =>
      draw(
        <Routes>
          <Route path="/jurisdiction/:jurisdictionId" element={<Outlet context={town} />}>
            <Route path="meetings" element={<TownMeetings />} />
          </Route>
        </Routes>,
        url,
      )
    expect(at('/jurisdiction/testville_0100001/meetings?help=food_pantry')).toBe('')
    expect(at('/jurisdiction/testville_0100001/meetings')).toContain('Meetings in Testville')
  })

  it('puts the agendas and minutes above the long meeting list, at #documents (#5714)', () => {
    const qc = new QueryClient()
    qc.setQueryData(['openpublica-meetings', 'testville_0100001', 0, ''], { items: [], pagination: { total: 1, limit: 10, offset: 0 }, attribution: '' })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/jurisdiction/testville_0100001/meetings']}>
          <Routes>
            <Route path="/jurisdiction/:jurisdictionId" element={<Outlet context={town} />}>
              <Route path="meetings" element={<TownMeetings />} />
            </Route>
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('id="documents"')
    expect(html.indexOf('data-testid="town-documents"')).toBeLessThan(html.indexOf('Past meetings in Testville'))
  })

  it('shows no local laws section without any', () => {
    expect(draw(<LocalLaws items={[]} total={0} placeName="Testville" />)).toBe('')
  })

  it('links internal local law pages from the title and keeps external sources as a separate link', () => {
    const html = draw(
      <LocalLaws
        total={2}
        placeName="Testville"
        items={[
          {
            legislative_item_id: 'i1',
            item_type: 'ordinance',
            item_subtype: 'ordinance',
            level: 'local',
            identifier: 'Ord. 1',
            title: 'Noise rules',
            status: 'passed',
            introduced_date: '2026-01-01',
            final_action_date: '2026-02-01',
            jurisdiction_name: 'Testville',
            state_code: 'AL',
            state: 'Alabama',
            source_url: 'https://city.test/ord1',
            url: '/ordinances/abc123',
          },
          {
            legislative_item_id: 'i2',
            item_type: 'resolution',
            item_subtype: 'resolution',
            level: 'local',
            identifier: 'Res. 2',
            title: 'Park hours',
            status: 'passed',
            introduced_date: '2026-01-02',
            final_action_date: null,
            jurisdiction_name: 'Testville',
            state_code: 'AL',
            state: 'Alabama',
            source_url: 'https://city.test/res2',
            url: 'https://city.test/res2',
          },
        ]}
      />,
    )
    expect(html).toContain('href="/ordinances/abc123"')
    expect(html).toContain('Ord. 1: Noise rules</a>')
    expect(html).toContain('<span class="font-medium text-gray-900">Res. 2: Park hours</span>')
    expect(html).toContain('href="https://city.test/res2"')
    expect(html).toContain('View the source')
    expect(html).not.toContain('Res. 2: Park hours</a>')
  })

  it('offers the town\'s own money lenses, including approved public spending (#4217)', () => {
    const on = { placeholder: false }
    const off = { placeholder: true }
    expect(placeTabs({ government: on, spending: on, grants: off, economy: on }).map((t) => t.key)).toEqual([
      'government',
      'spending',
      'economy',
    ])
    expect(placeTabs({ government: off, spending: on, grants: off, economy: off }).map((t) => t.key)).toEqual(['spending'])
    expect(placeTabs({ government: off, spending: off, grants: off, economy: off })).toEqual([])
  })
})

describe('schools and older recordings (#4221)', () => {
  const district = { jurisdiction_id: 'test_school_district_0100009', name: 'Test School District', website_url: null, schools: 2, meetings: 16, last_meeting_date: '2026-01-13' }
  const school = (n: number) => ({ ncessch: String(n), name: `Test School ${n}`, school_type: null, is_charter: false, district_name: 'Testville City', school_district_jurisdiction_id: district.jurisdiction_id, address: null, city: 'Testville', zip: null, phone: null, website_url: null })

  it('lists the districts with their recorded meetings, then the schools and the source', () => {
    const html = draw(<SchoolsBody data={{ total: 2, districts: [district], schools: [school(1), school(2)], school_year: '2024-2025' }} place={town} />)
    expect(html).toContain('/jurisdiction/test_school_district_0100009/meetings')
    expect(html).toContain('16 recorded board meetings')
    // The district's own name, not the federal list's "Testville City", which reads as the city's government.
    expect(html).toContain('Run by Test School District')
    expect(html).toContain('January 13, 2026')
    expect(html).toContain('Test School 2')
    expect(html).toContain('2024-2025 school year')
    expect(html).not.toContain('Show all')
  })

  it('shows 30 schools first and offers the rest', () => {
    const schools = Array.from({ length: 31 }, (_, i) => school(i + 100))
    const html = draw(<SchoolsBody data={{ total: 31, districts: [], schools, school_year: null }} place={town} />)
    expect(html).toContain('Show all 31')
    expect(html).not.toContain('Test School 130')
  })

  it('says so when a place has no schools, or a district has no recording', () => {
    expect(draw(<SchoolsBody data={{ total: 0, districts: [], schools: [], school_year: null }} place={town} />)).toContain('no public schools on file')
    expect(draw(<DistrictCard d={{ ...district, meetings: 0, last_meeting_date: null }} own={false} />)).toContain('no recorded board meetings')
  })

  it('lists older recordings by date, and how many there are', () => {
    const data = { total: 16, recordings: [{ video_id: 'abcdefghijk', title: 'School board meeting', meeting_date: '2026-01-13' }] }
    const at = (today: string) => draw(<RecordingList placeName="Test School District" data={data} today={new Date(today)} />)
    const html = at('2026-12-17T12:00:00')
    expect(html).toContain('We have 16 recordings for Test School District, and none from the last few months.')
    expect(at('2026-01-20T12:00:00')).toContain('We have 16 recordings for Test School District.')
    expect(html).toContain('/meetings/video/abcdefghijk')
    expect(shortDate('2026-01-13')).toBe('January 13, 2026')
  })
})

describe('public safety (#4225)', () => {
  const station = (n: number, kind: string, extra = {}) => ({
    station_id: `s${n}`,
    kind,
    name: `Station ${n}`,
    address: `${n} Main St`,
    city: 'Testville',
    zip: '35401',
    lat: 33.2,
    lon: -87.5,
    ...extra,
  })
  const data = (stations: ReturnType<typeof station>[]) => ({
    total: stations.length,
    fire_ems: stations.filter((s) => s.kind === 'fire_ems').length,
    police: stations.filter((s) => s.kind === 'police').length,
    stations,
    attribution: 'USGS National Structures Dataset',
    source_url: 'https://www.usgs.gov/national-structures-dataset',
  })

  it('shows summary links on the left first, then drills into list and map with directions and source', () => {
    const sample = data([station(1, 'fire_ems'), station(2, 'fire_ems'), station(3, 'police')])
    const summaryHtml = draw(<PublicSafetyBody data={sample} place={town} />)
    expect(summaryHtml).toContain('stations-summary-links')
    expect(summaryHtml).toContain('2 fire and EMS stations')
    expect(summaryHtml).toContain('1 police station')
    expect(summaryHtml).toContain('?kind=fire_ems')
    expect(summaryHtml).toContain('?kind=police')
    expect(summaryHtml).not.toContain('Station 1')
    expect(summaryHtml).toContain('National Structures Dataset')
    expect(summaryHtml).toContain('call 911')

    const drillHtml = draw(<PublicSafetyBody data={sample} place={town} selectedKind="fire_ems" />)
    expect(drillHtml).toContain('Station 1')
    expect(drillHtml).toContain('Station 2')
    expect(drillHtml).not.toContain('Station 3')
    expect(drillHtml).toContain('stations-map-fire_ems')
    expect(drillHtml).toContain('https://www.google.com/maps/dir/?api=1&amp;destination=33.2,-87.5')
    expect(drillHtml).toContain('National Structures Dataset')
    expect(drillHtml).toContain('call 911')
  })

  it('says so when a place has none, and leaves out directions with no point or address', () => {
    expect(draw(<PublicSafetyBody data={data([])} place={town} />)).toContain('no fire, EMS or police stations on file')
    expect(directionsHref({ lat: null, lon: null, address: null, city: null, zip: null })).toBeNull()
    expect(directionsHref({ lat: null, lon: null, address: '1 Main St', city: 'Testville', zip: null })).toBe(
      'https://www.google.com/maps/dir/?api=1&destination=1%20Main%20St%2C%20Testville',
    )
  })

  it('shows the major story as a single hero card and remaining stories as smaller tiles underneath (#5009)', () => {
    expect(draw(<PublicSafetyNewsSection items={[]} place={town} />)).toBe('')
    const html = draw(
      <PublicSafetyNewsSection
        place={town}
        items={[
          {
            news_item_id: 'n1',
            topic_slug: 'violent-crime',
            title: 'Suspect arrested in connection to Little Rock homicide',
            url: 'https://news.example/homicide',
            publisher: 'Example Times',
            story_at: '2026-12-01T12:00:00Z',
            source_layer: 'jev_classified',
          },
          {
            news_item_id: 'n2',
            topic_slug: 'fire-and-ems',
            title: 'City opens new fire station downtown',
            url: 'https://news.example/fire',
            publisher: 'Example Times',
            story_at: '2026-12-02T12:00:00Z',
            source_layer: 'jev_classified',
          },
        ]}
      />,
    )
    expect(html).toContain('Public safety in the news')
    expect(html).toContain('data-testid="public-safety-hero"')
    expect(html).toContain('data-testid="public-safety-tiles"')
    expect(html).toContain('data-testid="public-safety-tile"')
    expect(html).toContain('Suspect arrested in connection to Little Rock homicide')
    expect(html).toContain('City opens new fire station downtown')
    expect(html).toContain('Violent crime')
    expect(html).toContain('Fire and EMS')
    expect(html.match(/data-testid="public-safety-hero"/g)?.length).toBe(1)
    expect(html).toContain('Headlines naming private people are withheld')
    expect(html).toContain('/jurisdiction/testville_0100001/news')
  })

  it('filters and renders public safety events, omitting non-safety events and empty sections (#5009)', () => {
    const mk = (id: string, title: string, host_name = 'City of Testville') => ({
      local_event_id: id,
      host_kind: 'city' as const,
      host_name,
      jurisdiction_id: 'testville_0100001',
      state_code: 'AL',
      title,
      event_date: '2099-05-01',
      event_end_date: null,
      date_inferred: false,
      start_time: '10:00',
      location: 'City Hall',
      ticket_url: null,
      source_url: 'https://testville.gov/events/' + id,
      fetched_at: '2099-04-01T00:00:00Z',
      more_dates: 0,
    })
    const concert = mk('e1', 'Friday Night Jazz')
    const cop = mk('e2', 'Coffee with a Cop', 'Testville Police Department')
    const fire = mk('e3', 'Fire Safety Open House')
    expect(isPublicSafetyEvent(concert)).toBe(false)
    expect(isPublicSafetyEvent(cop)).toBe(true)
    expect(isPublicSafetyEvent(fire)).toBe(true)
    expect(draw(<PublicSafetyEventsSection events={[concert]} place={town} />)).toBe('')
    const html = draw(<PublicSafetyEventsSection events={[concert, cop, fire]} place={town} />)
    expect(html).toContain('Public safety events')
    expect(html).toContain('Coffee with a Cop')
    expect(html).toContain('Fire Safety Open House')
    expect(html).not.toContain('Friday Night Jazz')
    expect(html).toContain('/jurisdiction/testville_0100001/events')
  })
})

describe('NextEvents credits Ticketmaster (#4556)', () => {
  const show = (id: string, host_kind: string) => ({
    local_event_id: id, host_kind, host_name: 'Test Amphitheater', master_org_id: null, jurisdiction_id: 'testville_0100001',
    state_code: 'AL', state: 'Alabama', title: 'A Test Band', event_date: '2099-04-01', end_date: null, date_inferred: false,
    start_time: null, location_text: 'Test Amphitheater', ticket_url: 'https://www.ticketmaster.com/event/TEST1',
    source_url: 'https://www.ticketmaster.com/event/TEST1', fetched_at: '2099-03-01T00:00:00Z', more_dates: [],
  })
  const place = { jurisdiction_id: 'testville_0100001', name: 'Testville' }
  const html = (kind: string) =>
    renderToStaticMarkup(
      <MemoryRouter>
        <NextEvents data={{ events: [show('a', kind)], total: 1 } as never} place={place} />
      </MemoryRouter>,
    )
  it('only when a Ticketmaster show is listed', () => {
    expect(html('ticketmaster')).toContain('listed from Ticketmaster')
    expect(html('venue')).not.toContain('Ticketmaster')
  })
})

describe('town loading states (#4772)', () => {
  it('derives a readable heading from jurisdictionId while loading', () => {
    expect(townPlaceholderTitle('tuscaloosa_al_01125')).toBe('Our Town: Tuscaloosa')
    expect(townPlaceholderTitle('testville_0100001')).toBe('Our Town: Testville')
    expect(townPlaceholderTitle('01001')).toBe('Our Town')
    expect(townPlaceholderTitle('')).toBe('Our Town')
  })

  it('shows a visible h1 heading while TownLayout is pending', () => {
    const html = draw(
      <Routes>
        <Route path="/jurisdiction/:jurisdictionId" element={<TownLayout />} />
      </Routes>,
      '/jurisdiction/tuscaloosa_al_01125',
    )
    expect(html).toContain('<h1 class="ld-page-title">Our Town: Tuscaloosa</h1>')
    expect(html).toContain('aria-busy="true"')
  })
})
