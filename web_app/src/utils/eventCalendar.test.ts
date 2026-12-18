import { describe, expect, it } from 'vitest'
import type { LocalEvent } from '../api/localEvents'
import { eventCategory, googleCalendarUrl, icsFileName, icsText } from './eventCalendar'

const ev = (over: Partial<LocalEvent> = {}): LocalEvent => ({
  local_event_id: 'abc123',
  host_kind: 'venue',
  host_name: 'Mercedes-Benz Amphitheater',
  title: 'Chicago',
  event_date: '2027-04-01',
  date_inferred: false,
  start_time: '19:00',
  location: 'Mercedes-Benz Amphitheater',
  ticket_url: 'https://tickets.example.org/chicago',
  source_url: 'https://venue.example.org/events',
  fetched_at: '2026-12-12T10:00:00Z',
  jurisdiction_id: 'tuscaloosa_0177256',
  place_name: 'Tuscaloosa',
  state_code: 'AL',
  more_dates: 0,
  ...over,
})

describe('eventCategory (#4387)', () => {
  it.each([
    [{}, 'concert'],
    [{ title: 'Jason Isbell and the 400 Unit' }, 'concert'],
    [{ host_name: 'The Grand', title: 'Comedy night' }, 'event'],
    [{ host_kind: 'nonprofit' as const, host_name: 'Humane Society', title: 'Pet Story Time' }, 'community'],
    [{ host_kind: 'nonprofit' as const, title: 'Tee Off For Tails Golf Tournament' }, 'sports'],
    [{ host_kind: 'nonprofit' as const, title: 'Run the Greenway' }, 'sports'],
    [{ title: 'Kentuck Festival of the Arts' }, 'festival'],
    [{ host_kind: 'nonprofit' as const, title: 'Islands Farmer Market' }, 'community'],
    [{ title: 'City Council meeting' }, 'civic'],
    [{ host_kind: 'nonprofit' as const, title: 'Fair housing workshop' }, 'community'],
    [{ host_kind: 'nonprofit' as const, title: 'Hearing loss support group' }, 'community'],
  ])('%o → %s', (over, kind) => {
    expect(eventCategory(ev(over))).toBe(kind)
  })
})

describe('googleCalendarUrl', () => {
  it('fills in the title, the host’s own local times, the place and the details', () => {
    const u = new URL(googleCalendarUrl(ev()))
    expect(u.origin + u.pathname).toBe('https://calendar.google.com/calendar/render')
    expect(u.searchParams.get('action')).toBe('TEMPLATE')
    expect(u.searchParams.get('text')).toBe('Chicago')
    expect(u.searchParams.get('dates')).toBe('20270401T190000/20270401T200000')
    expect(u.searchParams.get('location')).toBe('Mercedes-Benz Amphitheater')
    expect(u.searchParams.get('details')).toContain('no end time')
    expect(u.searchParams.get('details')).toContain('Tickets: https://tickets.example.org/chicago')
  })

  it('keeps a run the host prints as a range as one all-day entry to its last day (#4397)', () => {
    const url = new URL(googleCalendarUrl(ev({ title: 'Holidays on the Plaza', event_date: '2026-11-23', event_end_date: '2027-01-03', start_time: null })))
    expect(url.searchParams.get('dates')).toBe('20261123/20270104')
  })

  it('makes an all-day entry when the host gives no time', () => {
    const u = new URL(googleCalendarUrl(ev({ start_time: null, event_date: '2027-12-31' })))
    expect(u.searchParams.get('dates')).toBe('20271231/20280101')
    expect(u.searchParams.get('details')).not.toContain('no end time')
  })
})

describe('icsText', () => {
  const now = new Date('2026-12-17T21:00:00Z')

  it('is one valid event with start, end, summary, location and description', () => {
    const t = icsText(ev({ title: 'Pints, Paws; and more' }), now)
    expect(t.startsWith('BEGIN:VCALENDAR\r\nVERSION:2.0\r\n')).toBe(true)
    expect(t.endsWith('END:VEVENT\r\nEND:VCALENDAR\r\n')).toBe(true)
    for (const line of ['BEGIN:VEVENT', 'UID:abc123@communityone.com', 'DTSTAMP:20261217T210000Z', 'DTSTART:20270401T190000', 'DTEND:20270401T200000', 'SUMMARY:Pints\\, Paws\\; and more', 'LOCATION:Mercedes-Benz Amphitheater'])
      expect(t).toContain(`\r\n${line}\r\n`)
    expect(t).toMatch(/\r\nDESCRIPTION:Hosted by Mercedes-Benz Amphitheater.\\nDetails:/)
  })

  it('folds long lines at 75 octets', () => {
    const t = icsText(ev({ title: 'A very long title '.repeat(10) }), now)
    for (const line of t.split('\r\n')) expect(new TextEncoder().encode(line).length).toBeLessThanOrEqual(75)
    expect(t).toContain('\r\n ')
  })

  it('uses dates for an all-day entry and ends a late show before midnight', () => {
    expect(icsText(ev({ start_time: null }), now)).toContain('DTSTART;VALUE=DATE:20270401\r\nDTEND;VALUE=DATE:20270402')
    expect(icsText(ev({ start_time: '23:30' }), now)).toContain('DTEND:20270401T235900')
  })

  it('names the file after the event', () => {
    expect(icsFileName(ev({ title: 'Jason Isbell & the 400 Unit!' }))).toBe('jason-isbell-the-400-unit-2027-04-01.ics')
  })
})
