// #4143, #4223: /events lists only events we hold, says so when there are none, and links to pages that hold real meetings.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const topics = vi.hoisted(() => ({
  value: { live: [] as { id: string; title: string }[], pending: false, failed: false },
}))
vi.mock('../hooks/useTopicStories', () => ({ useTopicStories: () => topics.value }))

const saved = vi.hoisted(() => ({ value: null as { state: string; city: string; county: string } | null }))
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: saved.value }) }))

const calls = vi.hoisted(() => ({ value: [] as unknown[] }))
vi.mock('../api/localEvents', () => ({ fetchEvents: (scope: unknown) => (calls.value.push(scope), Promise.resolve(null)) }))

const list = vi.hoisted(() => ({ value: { data: undefined as unknown, isPending: false, isError: false, refetch: () => undefined } }))
vi.mock('@tanstack/react-query', () => ({
  useQuery: (opts: { queryFn: () => unknown }) => (opts.queryFn(), list.value),
}))

import Events from './Events'

const event = {
  local_event_id: 'e1', host_kind: 'venue', host_name: 'Test Hall', title: 'A test show', event_date: '2031-04-01', date_inferred: true,
  start_time: '19:00', location: 'Test Hall', ticket_url: 'https://tickets.example.com/1', source_url: 'https://example.gov/shows',
  fetched_at: '2031-01-01T12:00:00Z', jurisdiction_id: 'testville_0100001', place_name: 'Testville', state_code: 'AL',
}

const html = (url: string) =>
  renderToStaticMarkup(
    <MemoryRouter initialEntries={[url]}>
      <Events />
    </MemoryRouter>,
  ).replace(/&amp;/g, '&')

describe('Events', () => {
  beforeEach(() => {
    list.value.data = { events: [], total: 0, jurisdiction_id: null }
    saved.value = null
    calls.value = []
    topics.value = { live: [{ id: 'data-centers', title: 'Data centers' }, { id: 'traffic-safety', title: 'Traffic safety' }], pending: false, failed: false }
  })

  it('shows no made-up event and no dead calendar link', () => {
    const out = html('/events')
    for (const gone of ['City Council Meeting', 'Community Health Fair', '123 Main St', 'May 5', 'Registration Open', 'filter=upcoming', 'Coming Soon'])
      expect(out).not.toContain(gone)
    expect(out).toContain('We have no upcoming events yet')
  })

  it('lists an event with its day, time, place, source and tickets', () => {
    list.value.data = { events: [event], total: 1, jurisdiction_id: null }
    const out = html('/events')
    expect(out).toContain('Events · Every place we read calendars for')
    expect(out).toContain('1 upcoming event from the calendars we read in Alabama.')
    expect(out).toContain('Choose your place')
    expect(out).toContain('Tuesday, April 1, 2031')
    expect(out).toContain('7:00 PM')
    expect(out).toContain('Test Hall · Testville, AL')
    expect(out).toContain('href="https://example.gov/shows"')
    expect(out).toContain('href="https://tickets.example.com/1"')
    expect(out).toContain('read on January 1, 2031')
    expect(out).toContain('worked it out')
    expect(out).not.toContain('have no upcoming events')
  })

  it('names the place when it has no events, and offers the rest', () => {
    const out = html('/events?state=AL&city=Testville')
    expect(out).toContain('no upcoming events for Testville, AL yet')
    expect(out).toContain('See events everywhere')
  })

  it('never draws a link that is not a web address', () => {
    list.value.data = { events: [{ ...event, source_url: 'javascript:alert(1)', ticket_url: 'javascript:alert(2)' }], total: 1, jurisdiction_id: null }
    expect(html('/events')).not.toContain('javascript:')
  })

  it("links each live topic to its Coming up screen, and Places for meetings", () => {
    const out = html('/events')
    expect(out).toContain('href="/stories/data-centers?screen=upcoming"')
    expect(out).toContain('href="/stories/traffic-safety?screen=upcoming"')
    expect(out).toContain('href="/jurisdictions"')
  })

  it('names the place and carries it into every link', () => {
    const out = html('/events?state=al&city=Tuscaloosa')
    expect(out).toContain('Events · Tuscaloosa, AL')
    expect(out).toContain('href="/stories/data-centers?state=AL&city=Tuscaloosa&screen=upcoming"')
    expect(out).toContain('href="/jurisdictions?state=AL&city=Tuscaloosa"')
  })

  it('drops a state that is not one, and a city without a state', () => {
    const out = html('/events?state=ZZ&city=Nowhere')
    expect(out).not.toContain('Nowhere')
    expect(out).toContain('href="/jurisdictions"')
  })

  it('says when the topics could not be loaded', () => {
    topics.value = { live: [], pending: false, failed: true }
    expect(html('/events')).toContain('load the topics')
  })

  it("opens on the reader's saved place and always offers every place (#4565)", () => {
    saved.value = { state: 'AL', city: 'Testville', county: '' }
    const out = html('/events')
    expect(out).toContain('Events · Testville, AL')
    expect(calls.value).toContainEqual({ state: 'AL', city: 'Testville' })
    expect(out).toContain('href="/events?scope=all"')
    expect(out).not.toContain('Choose your place')
  })

  it('shows every place with scope=all, even with a saved place (#4565)', () => {
    saved.value = { state: 'AL', city: 'Testville', county: '' }
    list.value.data = { events: [event], total: 1, jurisdiction_id: null }
    const out = html('/events?scope=all')
    expect(out).toContain('Events · Every place we read calendars for')
    expect(out).toContain('in Alabama')
    expect(calls.value).toContainEqual({ state: null, city: null })
  })

  it('does not name states when only part of the list is on the page (#4565)', () => {
    list.value.data = { events: [event], total: 5, jurisdiction_id: null }
    const out = html('/events')
    expect(out).toContain('5 upcoming events from the calendars we read. The next 1 are below.')
  })
})
