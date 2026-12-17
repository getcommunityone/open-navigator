// Your town pages (#4204). Names, figures and contacts here are test fixtures, not records.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Outlet, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import type { EditionDetail, EditionLine } from '../../api/editions'
import type { PlaceIdentity } from '../../api/places'
import { placeTabs } from '../../components/FollowTheMoney'
import { RecordingList } from '../../components/place/PastRecordings'
import TownFollow from '../../components/place/TownFollow'
import { comingUp, frontWeeks, storyLink, topStories } from '../../utils/townFront'
import { shortDate, townCrumbs, townDateline, townPath, townTabs } from '../../utils/townPaths'
import { DocumentYears } from '../MeetingDocuments'
import { ComingUp, TopStories } from './TownFrontPage'
import { isFrontPage, TownMasthead } from './TownLayout'
import { ContactOfficials, contactLevel, LocalLaws, TownCommunity, TownMoney, TownMeetings } from './TownSections'
import { DistrictCard, SchoolsBody } from './TownSchools'
import { yourTownTarget } from './YourTown'

vi.mock('../../contexts/AuthContext', () => ({
  useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => undefined }),
}))

// The PDF viewer needs Promise.withResolvers, which CI's Node 20 doesn't have; these tests don't open a document.
vi.mock('../../components/DocumentViewer', () => ({ default: () => null }))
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
  it('names the tabs in the site map order, each with its own address', () => {
    const tabs = townTabs('testville_0100001')
    expect(tabs.map((t) => t.label)).toEqual(['Front Page', 'Government', 'Community', 'Meetings', 'Where your taxes go', 'Our Town Weekly'])
    expect(new Set(tabs.map((t) => t.to)).size).toBe(tabs.length)
    expect(townTabs('testville_0100001', { weekly: false }).map((t) => t.label)).not.toContain('Our Town Weekly')
    // #4223: the Events tab is there only when the town has upcoming events.
    expect(tabs.map((t) => t.label)).not.toContain('Events')
    expect(townTabs('testville_0100001', { events: true }).map((t) => t.label).slice(2, 5)).toEqual(['Community', 'Events', 'Meetings'])
    // #4221: and the Schools tab only when it has public schools on file.
    expect(tabs.map((t) => t.label)).not.toContain('Schools')
    expect(townTabs('testville_0100001', { schools: true }).map((t) => t.label).slice(1, 4)).toEqual(['Government', 'Schools', 'Community'])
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
  it('has the date, the name as the heading, a link per tab, alerts and follow', () => {
    const html = draw(<TownMasthead place={town} photo={null} front today={at} />, '/jurisdiction/testville_0100001')
    expect(html).toContain('Wednesday, December 16 • Test County, AL')
    expect(html).toMatch(/<h1[^>]*>Testville<\/h1>/)
    for (const t of townTabs(town.jurisdiction_id)) expect(html).toContain(`href="${t.to}"`)
    expect(html.match(/aria-current="page"/g)).toHaveLength(2) // the crumb and the open tab
    expect(html).toContain('Get alerts')
    expect(html).toContain('aria-label="Follow Testville"')
  })

  it('links to no weekly edition when the town has none', () => {
    const html = draw(<TownMasthead place={town} photo={null} front weekly={false} today={at} />, '/jurisdiction/testville_0100001')
    expect(html).not.toContain('/this-week/')
    expect(html).toContain('Get alerts')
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
    expect(draw(<TopStories edition={edition({})} place={town} />)).toBe('')
  })

  it('gives every story a drawing, and keeps the real video still for the lead where there is one', () => {
    const e = edition({
      decisions: [line({ title: 'Brewery permit', source_kind: 'decision', source_url: video }), line({ title: 'Agreement 12', source_kind: 'decision', subject: 'Public Works', rank_in_section: 2 })],
      meetings: [line({ title: 'Briefing', rank_in_section: 1 })],
    })
    const pictures = (html: string) => [...html.matchAll(/data-story-picture="([^"]+)"/g)].map((m) => m[1])
    expect(pictures(draw(<TopStories edition={e} place={town} video={false} />))).toEqual(['bars-and-restaurants', 'construction', 'public-meeting'])
    expect(pictures(draw(<TopStories edition={e} place={town} />))).toEqual(['construction', 'public-meeting'])
  })

  it("says a county's stories come from the places in it", () => {
    const sections = { meetings: [line({ title: 'A meeting', from_name: 'Testville, Alabama' })] }
    expect(draw(<TopStories edition={edition(sections)} place={town} />)).toContain('From Testville meetings')
    const html = draw(<TopStories edition={edition(sections, { edition_kind: 'county_rollup' })} place={{ name: 'Test County' }} />)
    expect(html).toContain('From meetings across Test County')
    expect(html).toContain('Testville, Alabama')
  })

  it('opens our own page for a decision or a recording, and the record for anything else', () => {
    expect(storyLink(line({ source_kind: 'decision', source_id: 'd1' }))).toEqual({ to: '/decisions/d1', internal: true })
    expect(storyLink(line({ source_url: video }))).toEqual({ to: '/meetings/video/abcdefghijk', internal: true })
    expect(storyLink(line({})).internal).toBe(false)
  })

  it('lists only what is today or later, and nothing when there is none', () => {
    const e = edition({ next_week: [line({ title: 'Past', occurred_on: '2026-01-01' }), line({ title: 'Later', occurred_on: '2026-01-09' }), line({ title: 'Now', occurred_on: '2026-01-06' })] })
    const up = comingUp(e, '2026-01-06')
    expect(up.map((l) => l.title)).toEqual(['Now', 'Later'])
    expect(draw(<ComingUp lines={up} today="2026-01-06" place={town} rollup={false} />)).toContain('Today')
    expect(draw(<ComingUp lines={[]} today="2026-01-06" place={town} rollup={false} />)).toBe('')
  })

  it('leads with the newest week that had meetings', () => {
    expect(frontWeeks([{ week_start: 'b', is_quiet: true }, { week_start: 'a', is_quiet: false }])).toEqual({ lead: 'a', newest: 'b' })
    expect(frontWeeks([])).toEqual({ lead: undefined, newest: undefined })
  })
})

describe('what each tab ends in', () => {
  it('Front Page: the weekly email, with links to the editions', () => {
    const html = draw(<TownFollow place={town} kind="weekly" />)
    expect(html).toContain('What&#x27;s happening in Testville?')
    expect(html).toContain('every Monday')
    expect(html).toContain('href="/this-week/testville_0100001/archive"')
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

  it('shows no local laws section without any', () => {
    expect(draw(<LocalLaws items={[]} total={0} placeName="Testville" />)).toBe('')
  })

  it('offers only money figures of the town itself, and never the spending total (#4217)', () => {
    const on = { placeholder: false }
    const off = { placeholder: true }
    expect(placeTabs({ government: on, spending: on, grants: off, economy: on }).map((t) => t.key)).toEqual(['government', 'economy'])
    expect(placeTabs({ government: off, spending: on, grants: off, economy: off })).toEqual([])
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
