/**
 * The words and links behind "Take action" (#2305): a calendar entry for a meeting, and the text, voice-message script and
 * call script a reader sends to, or reads for, someone they're helping. Pure: built only from the record's own fields, and
 * nothing here stores or sends anything. A missing field is left out, never filled in.
 */
import type { UpcomingItem } from '../api/topicUpcoming'
import { upcomingKindLabel, upcomingPlace } from './topicUpcoming'

/** A meeting as the actions need it, from an upcoming item (`topic_upcoming`). */
export interface ActionMeeting {
  id: string
  title: string
  body: string | null
  place: string
  /** ISO date, `YYYY-MM-DD`. */
  date: string
  time: string | null
  location: string | null
  url: string | null
  /** "Public hearing", "Scheduled meeting"… */
  kindLabel: string
}

/** A local help listing (`homeless_resource`) as the scripts need it. */
export interface ActionHelp {
  name: string
  phone: string | null
  city: string | null
  state_code: string | null
  address: string | null
  /** A domestic violence shelter: its address is never repeated. */
  location_withheld: boolean
  website_url: string | null
}

/** `[hour, minute]` from "18:30", "6:00 PM" or "7 p.m."; anything else is null (the event is then all day). */
export function parseTime(s: string | null | undefined): [number, number] | null {
  if (!s) return null
  const m = s.trim().toLowerCase().match(/^(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?$/)
  if (!m) return null
  let h = Number(m[1])
  const min = m[2] ? Number(m[2]) : 0
  const ap = m[3]?.[0]
  if (!ap && !m[2]) return null
  if (ap) {
    if (h < 1 || h > 12) return null
    h = (h % 12) + (ap === 'p' ? 12 : 0)
  }
  if (h > 23 || min > 59) return null
  return [h, min]
}

const pad = (n: number) => String(n).padStart(2, '0')
const ymd = (d: Date) => `${d.getUTCFullYear()}${pad(d.getUTCMonth() + 1)}${pad(d.getUTCDate())}`

/** Start and end in calendar form: all-day dates, or a one-hour local (floating) time when the record gives one. */
function span(m: ActionMeeting): { allDay: boolean; start: string; end: string } {
  const day = new Date(`${m.date.slice(0, 10)}T00:00:00Z`)
  const t = parseTime(m.time)
  if (!t) {
    const next = new Date(day.getTime() + 86_400_000)
    return { allDay: true, start: ymd(day), end: ymd(next) }
  }
  const s = new Date(day.getTime() + (t[0] * 60 + t[1]) * 60_000)
  const e = new Date(s.getTime() + 3_600_000)
  const hm = (d: Date) => `${ymd(d)}T${pad(d.getUTCHours())}${pad(d.getUTCMinutes())}00`
  return { allDay: false, start: hm(s), end: hm(e) }
}

const icsText = (s: string) => s.replace(/\\/g, '\\\\').replace(/\r?\n/g, '\\n').replace(/([,;])/g, '\\$1')

function details(m: ActionMeeting): string {
  return [m.kindLabel, m.body, m.place, m.url ? `Agenda and details: ${m.url}` : null].filter(Boolean).join('\n')
}

/** An `.ics` file for the meeting (RFC 5545), opened by any phone or desktop calendar. */
export function icsFile(m: ActionMeeting): string {
  const { allDay, start, end } = span(m)
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//CommunityOne//Navigator//EN',
    'BEGIN:VEVENT',
    `UID:${m.id}@communityone.com`,
    allDay ? `DTSTART;VALUE=DATE:${start}` : `DTSTART:${start}`,
    allDay ? `DTEND;VALUE=DATE:${end}` : `DTEND:${end}`,
    `SUMMARY:${icsText(m.title)}`,
    `DESCRIPTION:${icsText(details(m))}`,
    m.location ? `LOCATION:${icsText(m.location)}` : null,
    m.url ? `URL:${m.url}` : null,
    'END:VEVENT',
    'END:VCALENDAR',
  ]
  return lines.filter(Boolean).join('\r\n') + '\r\n'
}

/** The same event as a Google Calendar "add" link. */
export function googleCalendarUrl(m: ActionMeeting): string {
  const { start, end } = span(m)
  const p = new URLSearchParams({ action: 'TEMPLATE', text: m.title, dates: `${start}/${end}`, details: details(m) })
  if (m.location) p.set('location', m.location)
  return `https://calendar.google.com/calendar/render?${p.toString()}`
}

const when = (iso: string, long: boolean) =>
  new Date(`${iso.slice(0, 10)}T12:00:00`).toLocaleDateString(
    'en-US',
    long ? { weekday: 'long', month: 'long', day: 'numeric' } : { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' },
  )

/** A text to send: what, who, where, when and the link. */
export function meetingText(m: ActionMeeting, subject: string): string {
  const at = [m.title, m.body, m.place, when(m.date, false) + (m.time ? ` at ${m.time}` : '')].filter(Boolean).join(', ')
  return `${m.kindLabel} on ${subject}: ${at}.${m.location ? ` Where: ${m.location}.` : ''}${m.url ? ` Details: ${m.url}` : ''}`
}

/** A voice message to read or leave: the same facts, said aloud, with no link to spell out. */
export function meetingVoiceScript(m: ActionMeeting, subject: string): string {
  const who = m.body ? `the ${m.body}` : `the government in ${m.place}`
  const at = m.time ? ` at ${m.time}` : ''
  const where = m.location ? ` It's at ${m.location}.` : ''
  return `Hi, it's me. I wanted you to know ${who} in ${m.place} has a ${m.kindLabel.toLowerCase()} on ${subject} on ${when(m.date, true)}${at}: ${m.title}.${where} Anyone can go, and you can speak during public comment. I'll text you the details. Talk soon.`
}

/** An `sms:` link with the body filled in and no number: the reader chooses who it goes to, and we never see it. */
export function smsHref(body: string): string {
  return `sms:?&body=${encodeURIComponent(body)}`
}

/** A `tel:` link from a listed number, or null when there are no digits to dial. */
export function telHref(phone: string | null | undefined): string | null {
  if (!phone) return null
  const n = phone.replace(/[^+\d]/g, '').replace(/(?!^)\+/g, '')
  return /\d{3,}/.test(n) ? `tel:${n}` : null
}

const helpPlace = (r: ActionHelp) => [r.city, r.state_code].filter(Boolean).join(', ')
const helpAddress = (r: ActionHelp) => (r.location_withheld ? null : r.address)

/** A text with a help listing: name, phone, where. A withheld address is never included. */
export function helpText(r: ActionHelp): string {
  const where = [helpAddress(r), helpPlace(r)].filter(Boolean).join(', ')
  return [r.name, r.phone ? `Phone: ${r.phone}` : null, where || null, r.website_url].filter(Boolean).join('. ') + '. Call first to confirm they can help.'
}

/** A voice message with the same listing. */
export function helpVoiceScript(r: ActionHelp): string {
  const where = helpPlace(r) ? ` in ${helpPlace(r)}` : ''
  const phone = r.phone ? ` Their number is ${r.phone}.` : ''
  return `Hi, it's me. I found a place that might help: ${r.name}${where}.${phone} It's worth calling first to check they have room and what to bring. I'll text you the number too.`
}

/** What to say on the call, for yourself or for someone you're helping. */
export function helpCallScript(r: ActionHelp, tag: 'shelter' | 'health_care' | string): string {
  const ask =
    tag === 'health_care'
      ? 'Are you taking new patients? Do you see people without insurance, or on a sliding fee? What should they bring to the first visit?'
      : 'Do you have room tonight? Is there anything they need to bring, or a time to arrive by?'
  return `Hi, I'm calling ${r.name}, for myself or for someone I'm helping. I'd like to confirm a few things before we come. ${ask} Thank you.`
}

/** An upcoming item as the actions need it; null when it lacks a date or a name to put on a calendar. */
export function actionMeeting(i: UpcomingItem): ActionMeeting | null {
  const title = i.title ?? i.body_name
  if (!i.date || !title) return null
  return {
    id: i.upcoming_id,
    title,
    body: i.title ? i.body_name : null,
    place: upcomingPlace(i),
    date: i.date,
    time: i.time,
    location: i.location,
    url: /^https?:\/\//i.test(i.source_url ?? '') ? i.source_url : null,
    kindLabel: upcomingKindLabel(i),
  }
}
