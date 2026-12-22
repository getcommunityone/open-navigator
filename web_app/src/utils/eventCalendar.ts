// What kind of event it is, and the add-to-calendar link and file for it (#4387). Everything here works in the browser:
// nothing is sent to us.
import type { LocalEvent } from '../api/localEvents'

export type EventCategory = 'concert' | 'civic' | 'community' | 'festival' | 'sports' | 'event'

/** The order the filter pills come in. `event` is the plain badge for anything the rules don't place. */
export const EVENT_CATEGORIES: readonly EventCategory[] = ['concert', 'civic', 'community', 'festival', 'sports', 'event']

export const CATEGORY_LABEL: Record<EventCategory, string> = {
  concert: 'Concert',
  civic: 'Civic',
  community: 'Community',
  festival: 'Festival',
  sports: 'Sports',
  event: 'Event',
}

/** The pill names the group: "Concerts", not "Concert". */
export const CATEGORY_PILL: Record<EventCategory, string> = {
  concert: 'Concerts',
  civic: 'Civic',
  community: 'Community',
  festival: 'Festivals',
  sports: 'Sports',
  event: 'Other events',
}

// Word rules on the title, then the host. The first that matches wins, so the narrow kinds come first. Hosts don't tell
// us the kind, so this is a best guess from their own words; a wrong guess only moves an event between pills.
const RULES: [EventCategory, RegExp][] = [
  ['civic', /\b(city council|council meeting|commission meeting|planning commission|town hall meeting|public hearing|school board|county board)\b/i],
  ['festival', /\b(festival|fest|parade|carnival|jubilee|(county|state|street|craft|arts?) fair)\b/i],
  ['sports', /\b(golf|tournament|5k|10k|half marathon|marathon|race|run the|fun run|game day|vs\.?|tee off|softball|baseball|football|basketball|soccer)\b/i],
  ['concert', /\b(concert|live music|symphony|orchestra|jazz|band|amphitheat(er|re)|music hall|opera)\b/i],
]

export function eventCategory(e: Pick<LocalEvent, 'title' | 'host_name' | 'host_kind'>): EventCategory {
  for (const [kind, rule] of RULES) if (rule.test(e.title)) return kind
  // A music venue's own calendar is its shows.
  if ((e.host_kind === 'venue' || e.host_kind === 'ticketmaster') && RULES.find(([k]) => k === 'concert')![1].test(e.host_name)) return 'concert'
  if (e.host_kind === 'nonprofit') return 'community'
  return 'event'
}

/** "2027-04-01" + "19:00" → parts; a time the source printed some other way is treated as no time. */
function when(e: Pick<LocalEvent, 'event_date' | 'start_time'> & { event_end_date?: string | null }) {
  const day = e.event_date.slice(0, 10).replace(/-/g, '')
  const m = (e.start_time ?? '').match(/^([01]\d|2[0-3]):([0-5]\d)$/)
  if (!m) {
    // An all-day entry ends the day after its last day; a run the host prints as a range keeps its whole length (#4397).
    const last = e.event_end_date && e.event_end_date > e.event_date ? e.event_end_date : e.event_date
    const next = new Date(`${last.slice(0, 10)}T12:00:00Z`)
    next.setUTCDate(next.getUTCDate() + 1)
    return { allDay: true as const, start: day, end: next.toISOString().slice(0, 10).replace(/-/g, '') }
  }
  // The host gives a start time and no end, so the entry is one hour long and says so (DEFAULT_LENGTH_NOTE).
  const h = Number(m[1])
  const end = h === 23 ? `${day}T235900` : `${day}T${String(h + 1).padStart(2, '0')}${m[2]}00`
  return { allDay: false as const, start: `${day}T${m[1]}${m[2]}00`, end }
}

export const DEFAULT_LENGTH_NOTE = 'The host lists no end time, so this entry is one hour long.'

function details(e: Pick<LocalEvent, 'host_name' | 'source_url' | 'ticket_url' | 'start_time'>): string {
  return [
    `Hosted by ${e.host_name}.`,
    `Details: ${e.source_url}`,
    e.ticket_url ? `Tickets: ${e.ticket_url}` : null,
    when({ event_date: '2000-01-01', start_time: e.start_time }).allDay ? null : DEFAULT_LENGTH_NOTE,
    'Listed on CommunityOne Navigator. Check with the host before you go.',
  ]
    .filter(Boolean)
    .join('\n')
}

const place = (e: Pick<LocalEvent, 'location' | 'host_name'>) => e.location ?? e.host_name

/**
 * A Google Calendar link with the event filled in. Times are the host's own local time with no zone, so Google files them
 * in the reader's own time zone: right for anyone in the same town, and we never invent a zone the host didn't give.
 */
export function googleCalendarUrl(e: LocalEvent): string {
  const t = when(e)
  const q = new URLSearchParams({
    action: 'TEMPLATE',
    text: e.title,
    dates: `${t.start}/${t.end}`,
    location: place(e),
    details: details(e),
  })
  return `https://calendar.google.com/calendar/render?${q.toString()}`
}

/** RFC 5545 text: escape \ ; , and line breaks. */
const escape = (s: string) => s.replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n')

/** RFC 5545 lines are at most 75 octets; longer ones continue on the next line after a space. */
function fold(line: string): string {
  const bytes = new TextEncoder()
  const out: string[] = []
  let cur = ''
  for (const ch of line) {
    if (bytes.encode(cur + ch).length > (out.length ? 74 : 75)) {
      out.push(cur)
      cur = ''
    }
    cur += ch
  }
  out.push(cur)
  return out.join('\r\n ')
}

/** A one-event calendar file (Apple Calendar, Outlook and most others open it). `now` stamps it. */
export function icsText(e: LocalEvent, now: Date = new Date()): string {
  const t = when(e)
  const stamp = now.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '')
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//CommunityOne//CommunityOne Navigator//EN',
    'CALSCALE:GREGORIAN',
    'METHOD:PUBLISH',
    'BEGIN:VEVENT',
    `UID:${e.local_event_id}@communityone.com`,
    `DTSTAMP:${stamp}`,
    t.allDay ? `DTSTART;VALUE=DATE:${t.start}` : `DTSTART:${t.start}`,
    t.allDay ? `DTEND;VALUE=DATE:${t.end}` : `DTEND:${t.end}`,
    `SUMMARY:${escape(e.title)}`,
    `LOCATION:${escape(place(e))}`,
    `DESCRIPTION:${escape(details(e))}`,
    `URL:${e.source_url}`,
    'END:VEVENT',
    'END:VCALENDAR',
  ]
  return lines.map(fold).join('\r\n') + '\r\n'
}

/** "chicago-2027-04-01.ics" */
export function icsFileName(e: Pick<LocalEvent, 'title' | 'event_date'>): string {
  const slug = e.title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40) || 'event'
  return `${slug}-${e.event_date.slice(0, 10)}.ics`
}
