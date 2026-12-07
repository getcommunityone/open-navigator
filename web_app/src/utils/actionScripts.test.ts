import { describe, expect, it } from 'vitest'
import {
  actionMeeting,
  googleCalendarUrl,
  helpCallScript,
  helpText,
  helpVoiceScript,
  icsFile,
  meetingText,
  meetingVoiceScript,
  parseTime,
  smsHref,
  telHref,
  type ActionMeeting,
} from './actionScripts'

const hearing: ActionMeeting = {
  id: 'u1',
  title: 'Data center ordinance hearing',
  body: 'Metropolitan Planning Commission',
  place: 'Savannah, GA',
  date: '2026-12-15',
  time: null,
  location: null,
  url: 'https://savannahga.gov/datacenters',
  kindLabel: 'Public hearing',
}

describe('action scripts (#2305)', () => {
  it('reads a meeting time in 24-hour or AM/PM form, and nothing else', () => {
    expect(parseTime('18:30')).toEqual([18, 30])
    expect(parseTime('6:00 PM')).toEqual([18, 0])
    expect(parseTime('12:15 am')).toEqual([0, 15])
    expect(parseTime('7 p.m.')).toEqual([19, 0])
    expect(parseTime('TBD')).toBeNull()
    expect(parseTime(null)).toBeNull()
  })

  it('a meeting with no time is an all-day calendar event on its date, with the agenda link', () => {
    const ics = icsFile(hearing)
    expect(ics).toContain('BEGIN:VCALENDAR')
    expect(ics).toContain('DTSTART;VALUE=DATE:20261215')
    expect(ics).toContain('DTEND;VALUE=DATE:20261216')
    expect(ics).toContain('SUMMARY:Data center ordinance hearing')
    expect(ics).toContain('URL:https://savannahga.gov/datacenters')
    expect(ics.split('\r\n').length).toBeGreaterThan(5)
  })

  it('a meeting with a time starts then and runs an hour; commas and semicolons are escaped', () => {
    const ics = icsFile({ ...hearing, time: '6:00 PM', location: 'City Hall; Room 2, 2nd floor' })
    expect(ics).toContain('DTSTART:20261215T180000')
    expect(ics).toContain('DTEND:20261215T190000')
    expect(ics).toContain('LOCATION:City Hall\\; Room 2\\, 2nd floor')
  })

  it('the Google Calendar link carries the same dates and details', () => {
    const u = new URL(googleCalendarUrl(hearing))
    expect(u.hostname).toBe('calendar.google.com')
    expect(u.searchParams.get('dates')).toBe('20261215/20261216')
    expect(u.searchParams.get('text')).toBe('Data center ordinance hearing')
    expect(u.searchParams.get('details')).toContain('https://savannahga.gov/datacenters')
  })

  it('the text for someone else says what, who, when, where and the link, in plain words', () => {
    const t = meetingText(hearing, 'data centers')
    expect(t).toBe(
      'Public hearing on data centers: Data center ordinance hearing, Metropolitan Planning Commission, Savannah, GA, Tue, Dec 15, 2026. Details: https://savannahga.gov/datacenters',
    )
  })

  it('the voice script is something to read aloud, with no link to spell out', () => {
    const v = meetingVoiceScript(hearing, 'data centers')
    expect(v).toContain('Tuesday, December 15')
    expect(v).toContain('Metropolitan Planning Commission')
    expect(v).not.toContain('https://')
  })

  it('an sms link has no number, so the reader picks who it goes to, and carries the text', () => {
    expect(smsHref('Hi & bye')).toBe('sms:?&body=Hi%20%26%20bye')
  })

  it('a tel link keeps digits and a leading plus only', () => {
    expect(telHref('(205) 555-0100')).toBe('tel:2055550100')
    expect(telHref('+1 205 555 0100')).toBe('tel:+12055550100')
    expect(telHref('call us')).toBeNull()
  })

  it('a help listing text gives the name, phone and city, and never an address the record withholds', () => {
    const r = { name: 'Safe Place', phone: '205-555-0100', city: 'Tuscaloosa', state_code: 'AL', address: '1 Hidden Rd', location_withheld: true, website_url: null }
    const t = helpText(r)
    expect(t).toContain('Safe Place')
    expect(t).toContain('205-555-0100')
    expect(t).toContain('Tuscaloosa, AL')
    expect(t).not.toContain('Hidden')
    expect(helpVoiceScript(r)).not.toContain('Hidden')
  })

  it('a call script asks what to confirm before going, for the reader or for someone else', () => {
    const s = helpCallScript({ name: 'Mercy Clinic', phone: null, city: null, state_code: null, address: null, location_withheld: false, website_url: null }, 'health_care')
    expect(s).toContain('Mercy Clinic')
    expect(s.toLowerCase()).toContain('confirm')
  })
  it('an upcoming item becomes a meeting only with a date and a name; a non-http source is not linked', () => {
    const base = { upcoming_id: 'u9', kind: 'meeting', match_basis: 'agenda_text', date: '2027-01-05', time: null, jurisdiction_name: 'Savannah', state_code: 'GA', body_name: 'City Council', title: null, location: null, source_url: 'javascript:x' } as never
    const m = actionMeeting(base)!
    expect(m.title).toBe('City Council')
    expect(m.body).toBeNull()
    expect(m.url).toBeNull()
    expect(m.place).toBe('Savannah, GA')
    expect(actionMeeting({ ...(base as object), date: null } as never)).toBeNull()
  })
})
