import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { LocalEvent } from '../../api/localEvents'
import LocalEventList from './LocalEventList'

const ev = (id: string, over: Partial<LocalEvent> = {}): LocalEvent => ({
  local_event_id: id,
  host_kind: 'venue',
  host_name: 'Mercedes-Benz Amphitheater',
  title: 'Chicago',
  event_date: '2027-04-01',
  date_inferred: false,
  start_time: '19:00',
  location: 'Mercedes-Benz Amphitheater',
  ticket_url: null,
  source_url: 'https://venue.example.org/events',
  fetched_at: '2026-12-12T10:00:00Z',
  jurisdiction_id: 'tuscaloosa_0177256',
  place_name: 'Tuscaloosa',
  state_code: 'AL',
  more_dates: 0,
  ...over,
})

describe('LocalEventList as calendar rows (#4387)', () => {
  it('shows the date block, the kind, the time, and Tickets only with a ticket link', () => {
    const h = renderToStaticMarkup(
      <LocalEventList events={[ev('a', { ticket_url: 'https://t.example.org/1' }), ev('b', { title: 'Second show' })]} />,
    )
    expect(h).toContain('Thursday, April 1, 2027')
    expect(h).toContain('>Apr<')
    expect(h).toContain('>01<')
    expect(h).toContain('>Thu<')
    expect(h).toContain('Concert')
    expect(h).toContain('7:00 PM')
    expect(h.match(/Tickets ↗/g)).toHaveLength(1)
    expect(h).toContain('href="https://t.example.org/1" target="_blank" rel="noopener noreferrer"')
    expect(h.match(/\+ Calendar/g)).toHaveLength(2)
  })

  it('says through which day a run lasts (#4397)', () => {
    const h = renderToStaticMarkup(
      <LocalEventList events={[ev('a', { host_kind: 'city', host_name: 'City of Tuscaloosa', title: 'Holidays on the Plaza', event_date: '2026-11-23', event_end_date: '2027-01-03', start_time: null, location: null })]} />,
    )
    expect(h).toContain('Through Sun, Jan 3')
    expect(h).toContain('City of Tuscaloosa')
  })

  it('shows a repeating event once, with how many more dates it has (#4426)', () => {
    const h = renderToStaticMarkup(
      <LocalEventList events={[ev('a', { host_kind: 'city', host_name: 'City of Tuscaloosa', title: 'Tuscaloosa Farmers Market', more_dates: 52 }), ev('b', { title: 'One night', more_dates: 0 })]} />,
    )
    expect(h).toContain('and 52 more dates')
    expect(h.match(/more date/g)).toHaveLength(1)
  })

  it('draws pills only for the kinds present, and none when there is only one kind', () => {
    const mixed = renderToStaticMarkup(
      <LocalEventList filters events={[ev('a'), ev('b', { host_kind: 'nonprofit', host_name: 'Humane Society', title: 'Pet Story Time' })]} />,
    )
    expect(mixed).toContain('All events')
    expect(mixed).toContain('Concerts')
    expect(mixed).toContain('Community')
    expect(mixed).not.toContain('Festivals')
    expect(mixed).not.toContain('Civic')
    expect(mixed).toContain('Showing 2 events')
    expect(renderToStaticMarkup(<LocalEventList filters events={[ev('a'), ev('b')]} />)).not.toContain('All events')
  })
})

describe('Ticketmaster listings (#4556)', () => {
  it('are filed as shows and credited under the list', async () => {
    const { LocalEventSource } = await import('./LocalEventList')
    const tm = ev('t', { host_kind: 'ticketmaster', title: 'A Test Band', ticket_url: 'https://www.ticketmaster.com/event/TEST1' })
    expect(renderToStaticMarkup(<LocalEventList events={[tm]} />)).toContain('Concert')
    expect(renderToStaticMarkup(<LocalEventSource events={[tm]} />)).toContain('From Ticketmaster')
    expect(renderToStaticMarkup(<LocalEventSource events={[tm, ev('v')]} />)).toContain('listed from Ticketmaster')
    // Credited once, never twice.
    expect(renderToStaticMarkup(<LocalEventSource events={[tm]} />)).not.toContain('Some shows')
    expect(renderToStaticMarkup(<LocalEventSource events={[ev('v')]} />)).not.toContain('Ticketmaster')
    // A list of only Ticketmaster shows never says it came from the hosts' own calendars.
    expect(renderToStaticMarkup(<LocalEventSource events={[tm]} />)).not.toContain('hosts’ own calendars')
    expect(renderToStaticMarkup(<LocalEventSource events={[tm, ev('v')]} />)).toContain('hosts’ own calendars')
  })
})

