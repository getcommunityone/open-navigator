// @vitest-environment node
// /meetings (#5596). Every name, date and figure here is a test stand-in.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'

const saved = vi.hoisted(() => ({ state: null as string | null }))
vi.mock('../contexts/LocationContext', async (real) => ({ ...(await real<object>()), useSavedState: () => saved.state }))
vi.mock('../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))

import api from '../lib/api'
import { fetchComingMeetings, fetchMeetings, fetchNextMeetings, type MeetingCard, type PlacedMeeting } from '../api/meetings'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import { TONE_CLASS } from '../components/record/recordText'
import MeetingsPage from './MeetingsPage'

const coming = (n: number, over: Partial<PlacedMeeting> = {}): PlacedMeeting => ({
  upcoming_meeting_id: `up-${n}`, date: '2027-01-05', time: null, body_name: null, title: `Test Board ${n}`, location: null,
  source_url: 'https://example.gov/calendar', agenda_url: null, tentative: false, canceled: false,
  jurisdiction_id: 'testville_0100001', jurisdiction_name: 'Testville', state_code: 'AL', state: 'Alabama', ...over,
})
const past = (id: number, lead: object = {}, over: object = {}) => ({
  meeting_id: id, title: 'Test Planning Commission', jurisdiction: 'Testville', city: 'Testville', state_code: 'AL', state: 'Alabama',
  jurisdiction_id: 'testville_0100001', jurisdiction_place_name: 'Testville', date: '2026-12-10', decision_count: 3, question_count: 0,
  has_decisions: true, video_id: 'abcdefghi01', analyzed: true, body_type_label: 'Planning and zoning',
  lead_decision: { event_decision_id: `d-${id}`, decision_headline: `Test headline ${id}`, outcome: 'Approved', yes: 4, no: 3, theme: 'zoning_and_land_use', ...lead },
  ...over,
}) as unknown as MeetingCard

interface Lists { coming?: PlacedMeeting[]; comingTotal?: number; past?: MeetingCard[]; pastTotal?: number }
/** The page at an address, with both lists already read. `filters`: the key the past list is asked for under. */
function draw(search: string, lists: Lists = {}, filters: readonly unknown[] = ['', '', '', false]) {
  const qc = new QueryClient()
  const state = /state=([A-Z]{2})/.exec(search)?.[1] ?? (search.includes('scope=national') ? '' : (saved.state ?? ''))
  const c = lists.coming ?? []
  const p = lists.past ?? []
  qc.setQueryData(['meetings-coming', state], { pages: [{ items: c, total: lists.comingTotal ?? c.length, next: 5 }], pageParams: [0] })
  qc.setQueryData(['meetings-past', state, ...filters], { pages: [{ items: p, pagination: { total: lists.pastTotal ?? p.length, limit: 12, offset: 0 } }], pageParams: [0] })
  return renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[`/meetings${search}`]}><MeetingsPage /></MemoryRouter></QueryClientProvider>)
}
const text = (html: string) => html.split(/<[^>]*>/).join('').replace(/&#x27;/g, "'").replace(/\s+/g, ' ')
const parts = (html: string, id: string) => html.split(`data-testid="${id}"`).slice(1)
const part = (html: string, id: string) => parts(html, id)[0] ?? ''

beforeAll(() => { vi.useFakeTimers({ now: new Date(2027, 0, 5, 9) }) })
afterAll(() => { vi.useRealTimers() })

describe('/meetings', () => {
  const html = draw('?state=AL', { coming: [coming(1), coming(2)], comingTotal: 188, past: [past(1), past(2)], pastTotal: 879 })

  it('has a way back, one h1, the state in every heading, and the neutral line', () => {
    expect(html).toContain('aria-label="Breadcrumb"')
    expect(html.match(/<h1/g)).toHaveLength(1)
    const said = text(html)
    for (const heading of ['Meetings in Alabama', 'Coming up in Alabama · 188 meetings', 'Past meetings in Alabama · 879 meetings']) expect(said).toContain(heading)
    expect(said).toContain(NEUTRAL_LINE)
  })

  it('has the state as its first control, with All states among the choices', () => {
    expect(/<(?:select|button|input)[^>]*>/.exec(html)![0]).toContain('data-testid="meetings-state"')
    expect(html).toContain('<option value="">All states</option>')
    expect(html).toMatch(/<option value="AL" selected="">Alabama<\/option>/)
  })

  it('puts the picture’s own link after the state picker', () => {
    const main = part(html, 'meetings-banner').split('</header>')[0]!
    expect(main.indexOf('Picture: ')).toBeGreaterThan(main.indexOf('data-testid="meetings-state"'))
    expect(main.indexOf('data-testid="meetings-state"')).toBeGreaterThan(0)
  })

  it('starts on the saved town’s state, and on all states when none is saved or they are asked for', () => {
    saved.state = 'GA'
    expect(text(draw(''))).toContain('Meetings in Georgia')
    expect(text(draw('?scope=national'))).toContain('Meetings in all states')
    saved.state = null
    expect(text(draw(''))).toContain('Meetings in all states')
  })

  it('ends with every recorded meeting of the same state, and has one card for what people say', () => {
    expect(html).toMatch(/href="\/search\?types=meetings&amp;state=AL"[^>]*>Search every recorded meeting</)
    expect(draw('')).toMatch(/href="\/search\?types=meetings"[^>]*>Search every recorded meeting</)
    expect(html.match(/href="\/what-people-say/g)).toHaveLength(1)
  })

  it('says a town in the address is only part of what is listed', () => {
    expect(text(draw('?state=AL&city=Testville'))).toContain('they show all of Alabama, not Testville alone')
    expect(html).not.toContain('data-testid="meetings-town-note"')
  })
})

describe('coming up', () => {
  const rows = parts(draw('?state=AL', {
    coming: [
      coming(1, { time: '6:00 PM', location: 'Test Hall', agenda_url: 'https://example.gov/agenda.pdf', agenda_items: ['Rezoning of the old mill'] }),
      coming(2, { canceled: true }),
      coming(3, { date: '2027-01-06', location: 'https://example.gov/join' }),
    ],
    comingTotal: 9,
  }), 'coming-row')

  it('gives the town as a link to our page, and the title as plain words', () => {
    expect(rows[0]).toMatch(/<h3[^>]*>Test Board 1<\/h3>/)
    expect(rows[0]).toMatch(/href="\/jurisdiction\/testville_0100001"[^>]*>Testville, AL</)
    expect(text(rows[0]!)).toContain('Test Hall')
    expect(text(rows[2]!.split('</li>')[0]!)).not.toContain('example.gov')
  })

  it('gives a time only when we hold one', () => {
    expect(text(rows[0]!)).toContain('6:00 PM')
    expect(text(rows[1]!)).not.toMatch(/\d:\d\d|not posted/)
  })

  it('says what is on the agenda, or that none is posted yet (#5889)', () => {
    expect(text(rows[0]!)).toMatch(/On the agenda\s*Rezoning of the old mill/)
    expect(text(rows[1]!)).not.toContain('Agenda not posted yet')
    expect(text(rows[2]!)).toContain('Agenda not posted yet')
  })

  it('names the source link for what it opens', () => {
    expect(rows[0]).toMatch(/href="https:\/\/example.gov\/agenda.pdf"[^>]*>View the agenda</)
    expect(rows[1]).toMatch(/href="https:\/\/example.gov\/calendar"[^>]*>View the meeting notice</)
  })

  it('keeps a canceled meeting, marked, and puts it in no calendar', () => {
    expect(text(rows[1]!)).toContain('Canceled')
    expect(rows[1]!.split('</li>')[0]).not.toContain('calendar.ics')
    expect(rows[0]).toContain('href="/api/meetings/up-1/calendar.ics"')
  })

  it('has Show more only while there are more', () => {
    const more = /<button[^>]*>Show more/
    expect(part(draw('?state=AL', { coming: [coming(1)], comingTotal: 9 }), 'coming-up')).toMatch(more)
    expect(part(draw('?state=AL', { coming: [coming(1)] }), 'coming-up').split('</section>')[0]).not.toMatch(more)
  })
})

describe('past meetings', () => {
  const cards = parts(draw('?state=AL', {
    past: [
      past(1), past(2, { yes: null, no: null, outcome: 'Not reached in transcript' }, { decision_count: 1 }), past(3, { yes: null, no: 5, outcome: 'Denied' }),
      past(4, { outcome: 'Sent back to staff with a request for more drawings and a new traffic count' }),
    ],
  }), 'past-card')

  it('opens our page for the meeting, and names the town, the body and the day', () => {
    expect(cards[0]).toMatch(/href="\/meetings\/1"[^>]*>Test headline 1</)
    expect(text(cards[0]!)).toContain('Testville, AL · Test Planning Commission · Dec 10, 2026')
    expect(text(cards[0]!)).toContain('Zoning and land use')
  })

  it('keeps the town’s touch room off the headline, which opens the meeting', () => {
    const town = /<a[^>]*class="([^"]*)"[^>]*href="\/jurisdiction\//.exec(cards[0]!)![1]!
    expect(town).toContain('min-h-[44px]')
    // Room taken back above the line lies over the headline's last words.
    expect(town).not.toMatch(/(^|\s)-m[yt]-/)
  })

  it('gives the result, the vote as recorded and how many decisions there were', () => {
    expect(text(cards[0]!)).toMatch(/Approved4–3 vote3 decisions at this meeting/)
    expect(text(cards[1]!)).toMatch(/No result on recordNo vote count on record1 decision at this meeting/)
    expect(text(cards[2]!)).toContain('5 No votes on record')
    expect(text(cards[3]!)).toContain('Sent back to staff with a request for more drawings')
  })

  it('gives a result the site’s own colour for it (#5861)', () => {
    const pill = (card: string) => /<span class="([^"]*)" data-testid="past-result"/.exec(card.length ? `<span${card.split('<span').find((s) => s.includes('data-testid="past-result"'))}` : '')?.[1]
    expect(pill(cards[0]!)).toContain(TONE_CLASS.approved)
  })
})

describe('the filter', () => {
  const on = '?state=AL&topic=zoning_and_land_use&body=council&when=year&split=1'
  const key = ['zoning_and_land_use', 'council', '2027-01-01', true]

  it('is folded, says so, and holds the count in the heading to what is picked', () => {
    const html = draw(on, { past: [past(1)], pastTotal: 21 }, key)
    expect(html).toMatch(/<button[^>]*aria-expanded="false"[^>]*>[\s\S]*?Filter<\/button>/)
    expect(part(html, 'past-filter')).toMatch(/^><\/div>/)
    expect(text(part(html, 'past-total'))).toMatch(/^> · 21 meetings/)
  })

  it('shows each choice as a chip that takes it off, and one that clears them all', () => {
    const chips = part(draw(on, { past: [past(1)] }, key), 'past-chips').split('</ul>')[0]!
    expect(text(chips).match(/Take off/g)).toHaveLength(4)
    for (const label of ['Zoning and land use', 'City or town council', 'This year', 'Split vote', 'Clear all']) expect(text(chips)).toContain(label)
    expect(draw('?state=AL')).not.toContain('data-testid="past-chips"')
  })

  it('says Split vote, never a word that takes a side', () => {
    for (const file of ['./MeetingsPage.tsx', '../components/meetings/PastMeetings.tsx', '../components/meetings/PastMeetingCard.tsx', '../components/meetings/ComingUp.tsx', '../utils/meetingsPage.ts']) {
      expect(readFileSync(new URL(file, import.meta.url), 'utf8')).not.toMatch(/contested|clash|divided|fight/i)
    }
  })
})

describe('with nothing to list', () => {
  const html = text(draw('?state=WY'))
  it('says so for the state, and offers all states', () => {
    expect(html).toContain('We have no upcoming meetings on record for Wyoming. See all states')
    expect(html).toContain('We have no past meetings with a decision on record for Wyoming yet. See all states')
    expect(draw('?state=WY&topic=zoning_and_land_use', {}, ['zoning_and_land_use', '', '', false])).toContain('href="/meetings?topic=zoning_and_land_use&amp;scope=national"')
  })
  it('gives no number beside "none on record" when the calendar holds only entries that are no meeting', () => {
    const only = text(part(draw('?state=WY', { coming: [], comingTotal: 1 }), 'coming-up').split('</section>')[0]!)
    expect(only).toContain('We have no upcoming meetings on record for Wyoming.')
    expect(only).not.toMatch(/1 meeting|Show more/)
  })
  it('says when it is the filter that leaves nothing', () => {
    expect(text(draw('?state=WY&split=1', {}, ['', '', '', true]))).toContain('No past meeting on record in Wyoming fits this filter. See all states')
  })
  it('has no All states to offer when they are what is shown', () => {
    expect(text(draw('')).match(/See all states/g)).toBeNull()
  })
})

describe('what is asked of the API', () => {
  it('sends the filters by the names the API gives them, and none that is off', async () => {
    await fetchMeetings({ hasDecisions: true, splitVote: false, theme: 'x', bodyType: 'council', since: '2026-12-01', state: 'AL', limit: 12, offset: 0 })
    expect(vi.mocked(api.get)).toHaveBeenLastCalledWith('/meetings', { params: expect.objectContaining({ has_decisions: true, split_vote: undefined, theme: 'x', body_type: 'council', since: '2026-12-01', state: 'AL' }) })
    await fetchComingMeetings({ state: 'AL', limit: 5, offset: 0 })
    expect(vi.mocked(api.get)).toHaveBeenLastCalledWith('/meetings/upcoming', { params: { state: 'AL', limit: 5, offset: 0 } })
    // Home's short sample has an address of its own.
    await fetchNextMeetings({ limit: 3 })
    expect(vi.mocked(api.get).mock.lastCall![0]).toBe('/meetings/next')
  })
})
