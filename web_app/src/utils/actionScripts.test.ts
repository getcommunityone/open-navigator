import { describe, expect, it } from 'vitest'
import { googleCalendarUrl, icsFileName, meetingIcs, meetingText, parseClock, smsHref, voiceScript, whenText, type ActionItem } from './actionScripts'

const meeting: ActionItem & { upcoming_id: string } = {
  upcoming_id: 'up_1',
  kind: 'meeting',
  match_basis: 'agenda_text',
  date: '2026-12-10',
  time: '10:00 AM',
  jurisdiction_name: 'Tuscaloosa',
  state_code: 'AL',
  body_name: 'City Council',
  title: 'City Council Regular Meeting',
  location: 'Council Chambers',
  source_url: 'https://example.gov/agenda/1',
  tentative: false,
}
const noTime: ActionItem = { ...meeting, time: null, location: null, title: null }

describe('parseClock', () => {
  it('reads 12-hour times and rejects anything else', () => {
    expect(parseClock('10:00 AM')).toEqual([10, 0])
    expect(parseClock('6:30 pm')).toEqual([18, 30])
    expect(parseClock('12:00 PM')).toEqual([12, 0])
    expect(parseClock('12 a.m.')).toEqual([0, 0])
    expect(parseClock(null)).toBeNull()
    expect(parseClock('evening')).toBeNull()
  })
})

describe('meetingText', () => {
  it('says what, when, where, the topic and the link, from the record only', () => {
    const t = meetingText(meeting, 'data centers')
    expect(t).toContain('City Council Regular Meeting')
    expect(t).toContain('at 10:00 AM')
    expect(t).toContain('Council Chambers, Tuscaloosa, AL')
    expect(t).toContain("It's about data centers.")
    expect(t.endsWith('https://example.gov/agenda/1')).toBe(true)
  })
  it('leaves out what is missing and never invents a time or room', () => {
    const t = meetingText(noTime, 'data centers')
    expect(t).toContain('City Council')
    expect(t).not.toMatch(/ at \d/)
    expect(t).not.toContain('Chambers')
  })
  it('says comments are due for a deadline and marks a tentative date', () => {
    expect(meetingText({ ...meeting, kind: 'deadline' }, 'x')).toContain('Comments are due by then.')
    expect(meetingText({ ...meeting, tentative: true }, 'x')).toContain('(tentative)')
  })
})

describe('voiceScript', () => {
  it('reads as speech with no link in it', () => {
    const s = voiceScript(meeting, 'data centers')
    expect(s).toMatch(/^Hi, it's me\./)
    expect(s).toContain('a meeting about data centers on')
    expect(s).not.toContain('http')
  })
  it('names a hearing and a deadline for what they are', () => {
    expect(voiceScript({ ...meeting, kind: 'hearing' }, 'x')).toContain('a public hearing about x')
    expect(voiceScript({ ...meeting, kind: 'deadline' }, 'x')).toContain('the deadline to send a public comment about x')
  })
})

describe('place discussed before (agenda not posted)', () => {
  it('never says the meeting is about the topic', () => {
    const i = { ...meeting, match_basis: 'place_discussed_before' as const }
    expect(meetingText(i, 'data centers')).toContain("Data centers came up here before; the agenda isn't posted yet.")
    expect(meetingText(i, 'data centers')).not.toContain("It's about")
    expect(voiceScript(i, 'data centers')).toContain('a meeting where data centers could come up')
  })
})

describe('smsHref', () => {
  it('prefills the body and carries no number', () => {
    expect(smsHref('a b&c')).toBe('sms:?&body=a%20b%26c')
  })
})

describe('calendar', () => {
  it('Google link uses the recorded start, with no invented length', () => {
    const u = new URL(googleCalendarUrl(meeting, 'data centers'))
    expect(u.searchParams.get('dates')).toBe('20261210T100000/20261210T100000')
    expect(u.searchParams.get('location')).toBe('Council Chambers, Tuscaloosa, AL')
  })
  it('is all-day when no time is recorded', () => {
    expect(new URL(googleCalendarUrl(noTime, 'x')).searchParams.get('dates')).toBe('20261210/20261211')
    const ics = meetingIcs(noTime, 'x', new Date('2026-12-07T12:00:00Z'))
    expect(ics).toContain('DTSTART;VALUE=DATE:20261210')
    expect(ics).toContain('DTEND;VALUE=DATE:20261211')
    expect(ics).toContain('LOCATION:Tuscaloosa\\, AL')
  })
  it('writes a valid one-event file with CRLF lines', () => {
    const ics = meetingIcs(meeting, 'data centers', new Date('2026-12-07T12:00:00Z'))
    expect(ics.startsWith('BEGIN:VCALENDAR\r\n')).toBe(true)
    expect(ics).toContain('DTSTART:20261210T100000')
    expect(ics).not.toContain('DTEND')
    expect(ics).toContain('DTSTAMP:20261207T120000Z')
    expect(ics).toContain('UID:up_1@communityone.com')
    expect(ics).toContain('LOCATION:Council Chambers\\, Tuscaloosa\\, AL')
    expect(ics.split('\r\n').every((l) => l.length <= 75)).toBe(true)
  })
  it('names the file from the title and date', () => {
    expect(icsFileName(meeting)).toBe('city-council-regular-meeting-2026-12-10.ics')
  })
  it('whenText includes the weekday', () => {
    expect(whenText(meeting)).toBe('Thu, Dec 10, 2026 at 10:00 AM')
  })
})
