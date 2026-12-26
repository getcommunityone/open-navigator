// One row per meeting for a town's Latest meetings list (#5402).
import type { MeetingCard } from '../api/meetings'
import { isPlatformMeeting, meetingHref } from './whatsNewCard'

const GENERIC_RECORD_TITLE = /^(agenda|minutes|agenda and minutes|meeting records?|untitled meeting)$/i

const MONTH_WORDS = /\b(jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|june?|july?|aug(ust)?|sept?(ember)?|oct(ober)?|nov(ember)?|dec(ember)?|mon(day)?|tue(s(day)?)?|wed(nesday)?|thu(rs(day)?)?|fri(day)?|sat(urday)?|sun(day)?)\b/g
const FILLER_WORDS = /\b(the|of|a|an|and|meeting|meetings|regular|session|city|town|county|video|recording|livestream|live)\b/g

/**
 * A meeting's name with what differs between two listings of the same meeting taken out: case, punctuation, the date
 * written into the title, and words like "Regular" or "Meeting" ("Zoning Board of Adjustment – Dec 16, 2026" and
 * "Zoning Board of Adjustment Meeting" are one meeting).
 */
export function meetingNameKey(title: string, placeName = ''): string {
  let s = title.toLowerCase()
  if (placeName) s = s.split(placeName.toLowerCase()).join(' ')
  return s
    .replace(/\d{1,4}([/.-]\d{1,4}){1,2}/g, ' ')
    .replace(/\d+(st|nd|rd|th)?\b/g, ' ')
    .replace(MONTH_WORDS, ' ')
    .replace(/[^a-z\s]/g, ' ')
    .replace(FILLER_WORDS, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

/** One row of Latest meetings: the meeting, and the government's records for it when they were listed separately. */
export interface LatestMeetingRow {
  meeting: MeetingCard
  records: MeetingCard | null
}

/** Whether a row opens one of our own pages (a meeting page), rather than only a source site. */
function hasOwnPage(m: MeetingCard): boolean {
  const href = meetingHref(m)
  return Boolean(href && !/^https?:\/\//.test(href))
}

/**
 * The latest meetings, each listed once. The same meeting can come to us twice, as a recording and as the government's
 * agenda and minutes: those on the same day with the same name (or one name inside the other) are one row, which opens
 * our page for it and keeps the records link.
 */
export function latestMeetingRows(meetings: MeetingCard[], max = 5, placeName = ''): LatestMeetingRow[] {
  const out: (LatestMeetingRow & { key: string; day: string })[] = []
  for (const m of meetings) {
    const title = (m.title || m.record_label || '').trim()
    const generic = !title || GENERIC_RECORD_TITLE.test(title)
    const day = m.date ?? ''
    // A bare "Agenda" on a day with a named meeting is that meeting's paperwork.
    if (generic && isPlatformMeeting(m) && meetings.some((o) => o !== m && o.date === m.date && !GENERIC_RECORD_TITLE.test((o.title || '').trim()))) continue
    const key = generic ? title.toLowerCase() : meetingNameKey(title, placeName)
    // One name inside the other counts only between a recording and the government's records for it, so "City Council"
    // and "City Council Finance Committee" on one day stay two meetings.
    const same = out.find(
      (r) =>
        r.day === day &&
        (r.key === key ||
          (isPlatformMeeting(r.meeting) !== isPlatformMeeting(m) &&
            key.length >= 6 &&
            r.key.length >= 6 &&
            (r.key.includes(key) || key.includes(r.key)))),
    )
    if (same) {
      // Keep the listing that opens our own page; the other one's records link stays on the row.
      if (!hasOwnPage(same.meeting) && hasOwnPage(m)) {
        same.records = isPlatformMeeting(same.meeting) ? same.meeting : same.records
        same.meeting = m
      } else if (!same.records && isPlatformMeeting(m)) {
        same.records = m
      }
      continue
    }
    if (out.length >= max) continue
    out.push({ meeting: m, records: null, key, day })
  }
  return out.map(({ meeting, records }) => ({ meeting, records }))
}
