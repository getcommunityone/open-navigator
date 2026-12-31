// A town's front page and the example on /your-town (#5542). Every record here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import type { LeadDecision, MeetingCard } from '../../api/meetings'
import type { LocalEvent } from '../../api/localEvents'

vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null, setLocation: vi.fn() }) }))
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, isLoading: false, user: null, login: vi.fn() }) }))
vi.mock('../SaveDecisionButton', () => ({ default: ({ entry }: { entry: { place: string } }) => <i data-saves-place={entry.place} /> }))
vi.mock('../../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))

import { leadMeetings } from '../../pages/town/TownFrontPage'
import YourTown from '../../pages/town/YourTown'
import { justDecided, justDecidedTitle, nextUp, nextUpFirst, type ComingUpItem } from '../../utils/townFront'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import type { PlaceIdentity } from '../../api/places'
import { meetingPost, townPost } from '../feed/posts'
import JustDecided from './JustDecided'
import LatestMeetingsList from './LatestMeetingsList'
import NextUp from './NextUp'
import SampleTown from './SampleTown'
import TownFollow from './TownFollow'
import TownMenu from './TownMenu'
import WeeklyStrip from './WeeklyStrip'

const TODAY = '2026-06-15'
const place = { jurisdiction_id: 'testville_0100001', name: 'Testville' }

const meeting = (id: number, lead: Partial<LeadDecision> | null, over: Partial<MeetingCard> = {}): MeetingCard => ({
  meeting_id: id,
  title: 'Testville Parks Board',
  jurisdiction: 'Testville city',
  city: 'Testville city',
  state_code: 'AL',
  state: 'Alabama',
  date: '2026-06-10',
  decision_count: lead ? 1 : 0,
  question_count: 0,
  has_decisions: Boolean(lead),
  video_id: `video${String(id).padStart(6, '0')}`,
  analyzed: true,
  jurisdiction_id: place.jurisdiction_id,
  jurisdiction_place_name: 'Testville city',
  lead_decision: lead && ({ event_decision_id: `d${id}`, decision_headline: `Test park plan ${id}`, outcome: 'Approved', ...lead } as LeadDecision),
  ...over,
})

const coming = (key: string, date: string, over: Partial<ComingUpItem> = {}): ComingUpItem => ({
  key, title: `Meeting ${key}`, href: 'https://example.gov/notice', hrefLabel: 'View the meeting notice', date, details: ['Time not posted'], canceled: false, ...over,
})

const event = (id: string, date: string, over: Partial<LocalEvent> = {}): LocalEvent => ({
  local_event_id: id, title: `Event ${id}`, event_date: date, start_time: null, location: 'Test Hall', host_name: 'Test host', host_kind: 'city', source_url: 'https://example.gov/event', ...over,
} as LocalEvent)

const draw = (el: JSX.Element, seeds: [unknown[], unknown][] = [], at = '/') => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, retryOnMount: false } } })
  for (const [k, v] of seeds) qc.setQueryData(k, v)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[at]}>{el}</MemoryRouter>
    </QueryClientProvider>,
  )
}
const ids = (m: { meeting_id?: number | null }[]) => m.map((x) => x.meeting_id)

describe('the decisions that lead the page', () => {
  it('takes the two newest meetings with a real result, in the order they came', () => {
    const list = [meeting(1, null), meeting(2, { outcome: null }), meeting(3, {}), meeting(4, { outcome: 'Tabled' }), meeting(5, {})]
    expect(ids(justDecided(list))).toEqual([3, 4])
    expect(justDecided(undefined)).toEqual([])
  })

  it('leaves out a vote that only runs the meeting, and a meeting we have not read', () => {
    expect(justDecided([meeting(1, { decision_headline: 'Approve the agenda' }), meeting(2, {}, { analyzed: false })])).toEqual([])
  })

  it('never leads with a private person or their home', () => {
    const shortened = meeting(1, { decision_statement: 'The board approved the request of Pat E. for a rental permit.' })
    const removed = meeting(2, { decision_statement: 'The board approved a fence at (address removed).' })
    expect(justDecided([shortened, removed])).toEqual([])
    // Nor when there is no other decision and the page shows the newest meetings instead.
    expect(leadMeetings([shortened, removed, meeting(3, null)])).toMatchObject({ decided: false, shown: [{ meeting_id: 3 }] })
    // The headline alone, a title with a letter, and a name that ends its sentence.
    expect(justDecided([meeting(5, { decision_headline: 'Fence at (address removed) denied' })])).toEqual([])
    expect(justDecided([meeting(6, { decision_statement: 'The board heard Mr. E. and denied the fence.' })])).toEqual([])
    expect(justDecided([meeting(7, { decision_statement: 'The permit was requested by Pat E. The board denied it.' })])).toEqual([])
    // A hidden address said in words (#5560) is still someone's home.
    for (const where of ['a home in Census tract 125.02', 'the property in Census tract 7', 'a home in the Census block bounded by 6th St, 7th St, 19th Ave and 20th Ave (ZIP 35401)', 'an address in northeast Springfield near Main St and I-20', 'a home in the Lake of the Woods area near Main St', 'a home (address not shown)', 'an address (not shown)', 'homes (addresses not shown)']) {
      expect(justDecided([meeting(8, { decision_statement: `The board approved a fence at ${where}.` })])).toEqual([])
    }
    // A street or school named after someone, with a whole name, is not a private person.
    expect(justDecided([meeting(4, { decision_statement: 'The board approved repairs on Martin L. King Boulevard.' })])).toHaveLength(1)
  })

  it('says "Just decided" only within a month', () => {
    expect(justDecidedTitle('2026-05-15', TODAY)).toBe('Just decided')
    expect(justDecidedTitle('2026-05-14', TODAY)).toBe('Latest decisions')
    expect(justDecidedTitle(null, TODAY)).toBe('Latest decisions')
  })

  it('never leads with a meeting we hold only an agenda for (#5777)', () => {
    const agenda = (id: number) => meeting(id, null, { analyzed: false, source: 'platform', title: 'Agenda', video_id: null })
    expect(leadMeetings([agenda(1), agenda(2)])).toEqual({ shown: [], decided: false })
    expect(ids(leadMeetings([agenda(1), meeting(2, null)]).shown)).toEqual([2])
  })

  it('shows the newest meetings, called that, when none holds a decision', () => {
    const { shown, decided } = leadMeetings([meeting(1, null), meeting(2, null), meeting(3, null)])
    expect(ids(shown)).toEqual([1, 2])
    const html = draw(<JustDecided meetings={shown} decided={decided} today={TODAY} />)
    expect(html).toContain('Latest meetings</h2>')
    expect(html).not.toContain('AI wrote these sentences')
    expect(html).toContain(NEUTRAL_LINE)
    expect(leadMeetings(undefined)).toEqual({ shown: [], decided: false })
    expect(ids(leadMeetings([meeting(1, null, { title: 'Parks Board - CANCELED' }), meeting(2, null)]).shown)).toEqual([2])
    // A meeting we have read keeps its sentence there, and the line says who wrote it.
    const read = draw(<JustDecided meetings={[meeting(1, { outcome: null, decision_statement: 'Staff described the new path.' })]} decided={false} today={TODAY} />)
    expect(read).toContain('AI wrote these sentences')
  })

  it('puts what was decided in sight under the picture, with whose words they are', () => {
    const html = draw(<JustDecided meetings={[meeting(1, { decision_statement: 'The board approved a new path.' })]} decided today={TODAY} />)
    expect(html).toContain('Just decided</h2>')
    expect(html).toMatch(/data-testid="card-sentence"[^>]*>.*>Summary<.*The board approved a new path\.<\/p>/)
    expect(html).toContain('AI wrote these sentences')
    expect(html).toContain('Details has the source.')
    expect(html).toContain(NEUTRAL_LINE)
    expect(draw(<JustDecided meetings={[]} decided today={TODAY} />)).toBe('')
  })
})

describe('a meeting on its own town\'s page', () => {
  it('names the public body, not the town again, and offers no second Follow', () => {
    const p = townPost(meeting(1, { decision_statement: 'The board approved a new path.' }))
    expect(p).toMatchObject({ place: '', body: 'Testville Parks Board', sentence: 'The board approved a new path.', placeId: null, townName: null })
  })

  it('saves a decision with its town, though the card leaves the town out', () => {
    const p = townPost(meeting(1, {}))
    expect(p.place).toBe('')
    expect(p.savedPlace).toBe(meetingPost(meeting(1, {})).place)
    expect(p.savedPlace).toMatch(/Testville/)
    // What Save is given on the drawn card.
    expect(draw(<JustDecided meetings={[meeting(1, {})]} decided today={TODAY} />)).toContain(`data-saves-place="${p.savedPlace}"`)
  })

  it('never titles a held item "Approve"', () => {
    const p = townPost(meeting(1, { decision_headline: 'Approve the test park plan', outcome: 'Tabled' }))
    expect(p.headline).not.toMatch(/^approve/i)
    expect(p.headline.toLowerCase()).toContain('test park plan')
  })
})

describe('what is coming up', () => {
  it('puts meetings and events in one list by date, meetings first on a shared day', () => {
    const list = nextUp([coming('a', '2026-06-20'), coming('b', '2026-06-16')], [event('x', '2026-06-20'), event('y', '2026-06-15')], TODAY)
    expect(list.map((m) => m.key)).toEqual(['y', 'b', 'a', 'x'])
  })

  it('leaves out an event that began before today, and links only a web address', () => {
    const list = nextUp([], [event('old', '2026-06-01'), event('odd', '2026-06-16', { source_url: 'javascript:alert(1)' })], TODAY)
    expect(list).toHaveLength(1)
    expect(list[0]).toMatchObject({ key: 'odd', href: null, kind: 'event' })
    expect(nextUp([], undefined, TODAY)).toEqual([])
  })

  it('opens with at least two of each kind, still five rows, still by date', () => {
    const busy = nextUp(['a', 'b', 'c', 'd', 'e', 'f'].map((k) => coming(k, '2026-06-16')), [event('x', '2026-06-20'), event('y', '2026-06-21'), event('z', '2026-06-22')], TODAY)
    expect(nextUpFirst(busy).map((m) => m.key)).toEqual(['a', 'b', 'c', 'x', 'y'])
    const events = nextUp([coming('late', '2026-07-01')], ['1', '2', '3', '4', '5', '6'].map((k) => event(k, '2026-06-16')), TODAY)
    expect(nextUpFirst(events).map((m) => m.key)).toEqual(['1', '2', '3', '4', 'late'])
    expect(nextUpFirst(nextUp([coming('only', '2026-06-16')], [], TODAY))).toHaveLength(1)
    expect(nextUpFirst([])).toEqual([])
  })

  it('marks each row as a public meeting or an event, and counts what the tabs hold', () => {
    const items = nextUp([coming('a', TODAY, { canceled: true })], [event('x', '2026-06-20', { host_kind: 'ticketmaster' as LocalEvent['host_kind'] })], TODAY)
    const html = draw(<NextUp items={items} place={place} today={TODAY} meetings={1} events={12} />)
    expect(html).toContain('data-kind="meeting"')
    expect(html).toContain('data-kind="event"')
    expect(html).toContain('>Today<')
    expect(html).toContain('>Canceled<')
    expect(html).toContain('All 12 upcoming events')
    expect(html).toContain('href="/jurisdiction/testville_0100001/events"')
    expect(html).toContain('listed from Ticketmaster')
    // A title is plain words; only the notice is a link, and it says what it is (#4912).
    expect(html).toMatch(/<h3[^>]*>Meeting a<\/h3>/)
    expect(html).toContain('View the meeting notice')
  })

  it('never drops a row when the reader asks for more', () => {
    const items = nextUp(['a', 'b', 'c'].map((k) => coming(k, '2026-07-20')), Array.from({ length: 20 }, (_, i) => event(`e${i}`, '2026-06-16')), TODAY)
    const [first, most] = [nextUpFirst(items, 5), nextUpFirst(items, 15)]
    expect(most).toHaveLength(15)
    expect(first.every((m) => most.includes(m))).toBe(true)
  })

  it('says the town\'s own total, not the length of the list, and no number when it is not known', () => {
    const items = nextUp([coming('a', '2026-06-16'), coming('b', '2026-06-16')], [], TODAY)
    const html = draw(<NextUp items={items} place={place} today={TODAY} meetings={97} events={0} />)
    expect(html).toContain('All 97 upcoming meetings')
    // The second row of a day still says its date to a screen reader.
    expect(html.match(/June 16, 2026/g)).toHaveLength(2)
    expect(draw(<NextUp items={items} place={place} today={TODAY} meetings={null} events={0} />)).toContain('>Public meetings →<')
  })

  it('offers the rest behind a button, and says so when events could not load', () => {
    const items = nextUp(['a', 'b', 'c', 'd', 'e', 'f', 'g'].map((k) => coming(k, '2026-06-16')), [], TODAY)
    expect(draw(<NextUp items={items} place={place} today={TODAY} meetings={7} events={0} />)).toContain('Show 2 more')
    expect(draw(<NextUp items={[]} place={place} today={TODAY} meetings={0} events={0} eventsFailed />)).toContain('could not be loaded')
    expect(draw(<NextUp items={[]} place={place} today={TODAY} meetings={0} events={0} />)).toBe('')
  })
})

describe('the line under the photo', () => {
  it('says what the email is, and its button opens the box on the front page', () => {
    const html = draw(<WeeklyStrip place={place} own={<i>own</i>} menu={<TownMenu name="Testville"><button type="button">Save</button></TownMenu>} />)
    expect(html).toContain('One email a week</strong> about Testville.')
    expect(html).toMatch(/<p class="(?![^"]*max-sm:hidden)[^"]*"><strong>One email a week/) // a phone reads how often it comes, too
    expect(html).toContain('href="/jurisdiction/testville_0100001#get-weekly"')
    expect(html.match(/Get weekly updates/g)).toHaveLength(1)
    expect(html.indexOf('<i>own</i>')).toBeGreaterThan(-1)
    // The rest is in one menu, closed until pressed, with a name of its own beside the tabs' More (#5790).
    expect(html).toMatch(/hidden=""[^>]*data-testid="town-actions"[^>]*><button/)
    expect(html).toContain('aria-expanded="false"')
    expect(html).toContain('aria-label="More for Testville: save, map, another town"')
  })

  it('asks for an address only once that button is pressed', () => {
    const box = <TownFollow place={{ ...place, state_code: 'AL' } as PlaceIdentity} kind="follow" />
    const on: [unknown[], unknown][] = [[['newsletter', 'status'], { available: true }]]
    expect(draw(box, on, '/jurisdiction/testville_0100001')).not.toContain('type="email"')
    expect(draw(box, on, '/jurisdiction/testville_0100001#get-weekly')).toContain('type="email"')
  })
})

describe('the list of meetings under the cards', () => {
  it('leaves out the ones already on a card, and says it is the rest', () => {
    const list = [meeting(1, {}, { date: '2026-06-10' }), meeting(2, {}, { date: '2026-06-03', title: 'Testville Water Board' })]
    const rest = draw(<LatestMeetingsList meetings={list} place={place} skip={[list[0]!]} />)
    expect(rest).toContain('Other meetings in Testville')
    expect(rest).toContain('Test park plan 2')
    expect(rest).not.toContain('Test park plan 1')
    expect(draw(<LatestMeetingsList meetings={list} place={place} />)).toContain('Latest meetings in Testville')
    expect(draw(<LatestMeetingsList meetings={[list[0]!]} place={place} skip={[list[0]!]} />)).toBe('')
  })
})

describe('the example on /your-town (#5601)', () => {
  const sample: [unknown[], unknown] = [['editions', 'sample'], { jurisdiction_id: place.jurisdiction_id, week_start: '2026-06-08', display_name: 'Testville, Alabama' }]

  it('is one small card that names a real town and opens its page', () => {
    const html = draw(<SampleTown />, [sample])
    expect(html).toContain('data-testid="find-town-example"')
    // The server may name a town run by a board, so the card doesn't call its decisions a council's.
    expect(html).toContain('Testville, Alabama · Recorded decisions and meetings.')
    expect(html.match(/<a /g)).toHaveLength(1)
    expect(html).toContain('href="/jurisdiction/testville_0100001"')
    expect(html).toContain('aria-label="Browse example: Testville, Alabama"')
    expect(html).toContain('min-h-[44px]')
  })

  it('shows nothing until the server has named one', () => {
    expect(draw(<SampleTown />)).toBe('')
    expect(draw(<SampleTown />, [[['editions', 'sample'], { jurisdiction_id: null, week_start: null, display_name: null }]])).toBe('')
  })

  it('is under the box, with none of the town’s decisions or meetings, and not on a page that asks for another reason', () => {
    const seeds: [unknown[], unknown][] = [sample, [['town', 'latest-meetings', place.jurisdiction_id], [meeting(1, {})]]]
    const html = draw(<YourTown />, seeds, '/your-town')
    expect(html.indexOf('data-testid="find-town"')).toBeLessThan(html.indexOf('data-testid="find-town-example"'))
    expect(html.match(/<h1/g)).toHaveLength(1)
    expect(html).not.toContain('Test park plan')
    expect(html).not.toMatch(/Just decided|Coming up/)
    expect(draw(<YourTown ask={{ title: 'Money and talk', line: 'Pick your town.' }} />, seeds, '/money-and-talk')).not.toContain('find-town-example')
  })
})
