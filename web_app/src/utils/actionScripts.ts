/**
 * Take action (#2305, #2353): the words and links for adding an upcoming meeting to a calendar and sending it to someone.
 * Pure functions over a real `topic_upcoming` item. A field the record doesn't have is left out, never filled in: no
 * invented end time, room or agenda. Nothing here sends anything; the reader's own phone or calendar does.
 */
import type { UpcomingItem } from '../api/topicUpcoming'
import { upcomingDate, upcomingKindLabel, upcomingPlace } from './topicUpcoming'

export type ActionItem = Pick<
  UpcomingItem,
  'kind' | 'match_basis' | 'date' | 'time' | 'jurisdiction_name' | 'state_code' | 'body_name' | 'title' | 'location' | 'source_url' | 'tentative'
> & { host_org_name?: string | null }

const clean = (s: string | null | undefined) => (s ?? '').replace(/\s+/g, ' ').trim()

/** What the item is called: its title, else its body, else what kind of item it is. */
export function itemName(i: ActionItem): string {
  return clean(i.title) || clean(i.body_name) || upcomingKindLabel(i)
}

/** "10:00 AM" or "6:30 pm" → [hour 0–23, minute]; null when the record has no clock time. */
export function parseClock(time: string | null | undefined): [number, number] | null {
  const m = clean(time).match(/^(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s*m\.?$/i)
  if (!m) return null
  let h = Number(m[1]) % 12
  const min = Number(m[2] ?? '0')
  if (m[3]!.toLowerCase() === 'p') h += 12
  if (h > 23 || min > 59) return null
  return [h, min]
}

/** "Thu, Dec 10, 2026 at 10:00 AM", or the date alone when no time is recorded. */
export function whenText(i: Pick<ActionItem, 'date' | 'time'>): string {
  const d = new Date(`${i.date.slice(0, 10)}T12:00:00`)
  const day = Number.isNaN(d.getTime()) ? i.date : d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' })
  return parseClock(i.time) ? `${day} at ${clean(i.time)}` : day
}

function whereText(i: ActionItem): string {
  return [clean(i.location), upcomingPlace(i)].filter(Boolean).join(', ')
}

/** Why the item is about the topic, as the record supports it: an agenda or notice names it, or the place discussed it before. */
function aboutLine(i: ActionItem, subject: string): string {
  if (!subject) return ''
  if (i.match_basis === 'place_discussed_before') return `${subject[0]!.toUpperCase()}${subject.slice(1)} came up here before; the agenda isn't posted yet.`
  return `It's about ${subject}.`
}

/** The text message: what, when, where, why it matters, and the official link. Under about 300 characters when it can be. */
export function meetingText(i: ActionItem, subject: string): string {
  const lines = [
    `${itemName(i)}${i.tentative ? ' (tentative)' : ''}`,
    whenText(i),
    whereText(i),
    aboutLine(i, subject),
    i.kind === 'deadline' ? 'Comments are due by then.' : i.kind === 'event' ? '' : 'The public can attend.',
    i.source_url,
  ]
  return lines.filter(Boolean).join('\n')
}

/** A script to read aloud or leave as a voicemail, in plain spoken words (no link to read out). */
export function voiceScript(i: ActionItem, subject: string): string {
  const where = whereText(i)
  const host = clean(i.host_org_name)
  const maybe = i.match_basis === 'place_discussed_before'
  const about = subject ? (maybe && i.kind !== 'deadline' ? ` where ${subject} could come up` : ` about ${subject}`) : ''
  const what =
    i.kind === 'deadline'
      ? `the deadline to send a public comment${about} is ${whenText(i)}`
      : `there's ${i.kind === 'hearing' ? 'a public hearing' : i.kind === 'event' ? `an event${host ? ` held by ${host}` : ''}` : 'a meeting'}${about} on ${whenText(i)}${where ? `, at ${where}` : ''}`
  const name = itemName(i)
  return [
    `Hi, it's me. I wanted to let you know ${what}.`,
    `It's listed as "${name}"${i.tentative ? ', and the date is still tentative' : ''}.`,
    i.kind === 'deadline' ? 'I can send you the link to comment.' : 'I can send you the link with the details if you want to go or speak.',
  ].join(' ')
}

/** `sms:` link with the message prefilled. No number: the reader picks who on their own phone. */
export function smsHref(body: string): string {
  return `sms:?&body=${encodeURIComponent(body)}`
}

const pad = (n: number) => String(n).padStart(2, '0')
const ymd = (iso: string) => iso.slice(0, 10).replace(/-/g, '')
function nextDay(iso: string): string {
  const d = new Date(`${iso.slice(0, 10)}T12:00:00Z`)
  d.setUTCDate(d.getUTCDate() + 1)
  return d.toISOString().slice(0, 10).replace(/-/g, '')
}

/** Start (and end) in calendar form: a clock time at the meeting's own local time, else an all-day date. */
function calendarDates(i: ActionItem): { start: string; end: string; allDay: boolean } {
  const c = parseClock(i.time)
  if (!c) return { start: ymd(i.date), end: nextDay(i.date), allDay: true }
  const t = `${ymd(i.date)}T${pad(c[0])}${pad(c[1])}00`
  // No end time is recorded, so the event ends when it starts: we don't guess a length.
  return { start: t, end: t, allDay: false }
}

/** Google Calendar's "add event" link. */
export function googleCalendarUrl(i: ActionItem, subject: string): string {
  const d = calendarDates(i)
  const p = new URLSearchParams({
    action: 'TEMPLATE',
    text: itemName(i),
    dates: `${d.start}/${d.end}`,
    details: meetingText(i, subject),
  })
  const where = whereText(i)
  if (where) p.set('location', where)
  return `https://calendar.google.com/calendar/render?${p.toString()}`
}

const icsEscape = (s: string) => s.replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n')

/** Fold a content line at 75 octets (RFC 5545 §3.1), close enough with characters for our ASCII-heavy text. */
function fold(line: string): string {
  const out: string[] = []
  let rest = line
  while (rest.length > 75) {
    out.push(rest.slice(0, 75))
    rest = ` ${rest.slice(75)}`
  }
  out.push(rest)
  return out.join('\r\n')
}

/** A one-event calendar file (Apple Calendar, Outlook). `uid` is the upcoming item's id; `now` stamps it. */
export function meetingIcs(i: ActionItem & { upcoming_id?: string }, subject: string, now: Date): string {
  const d = calendarDates(i)
  const stamp = now.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '')
  const where = whereText(i)
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//CommunityOne//Open Navigator//EN',
    'CALSCALE:GREGORIAN',
    'BEGIN:VEVENT',
    `UID:${(i.upcoming_id ?? `${ymd(i.date)}-${itemName(i)}`).replace(/[^\w.-]/g, '-')}@communityone.com`,
    `DTSTAMP:${stamp}`,
    d.allDay ? `DTSTART;VALUE=DATE:${d.start}` : `DTSTART:${d.start}`,
    ...(d.allDay ? [`DTEND;VALUE=DATE:${d.end}`] : []),
    `SUMMARY:${icsEscape(itemName(i))}`,
    `DESCRIPTION:${icsEscape(meetingText(i, subject))}`,
    ...(where ? [`LOCATION:${icsEscape(where)}`] : []),
    `URL:${i.source_url}`,
    ...(i.tentative ? ['STATUS:TENTATIVE'] : []),
    'END:VEVENT',
    'END:VCALENDAR',
  ]
  return `${lines.map(fold).join('\r\n')}\r\n`
}

/** A short file name for the calendar file. */
export function icsFileName(i: ActionItem): string {
  const slug = itemName(i).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40) || 'meeting'
  return `${slug}-${i.date.slice(0, 10)}.ics`
}

/** The date the item happens, as shown elsewhere on the site. */
export const itemDate = (i: Pick<ActionItem, 'date'>) => upcomingDate(i.date)
