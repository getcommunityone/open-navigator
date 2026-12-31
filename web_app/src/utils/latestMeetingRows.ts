// One row per meeting for a town's Latest meetings list (#5402).
import type { MeetingCard } from '../api/meetings'
import { isPlatformMeeting, meetingHref } from './whatsNewCard'

const GENERIC_RECORD_TITLE = /^(agenda|minutes|agenda and minutes|meeting records?|untitled meeting)$/i

/** A title that only says which file it is ("Agenda"), so it names no meeting (#5777). */
export function isGenericRecordTitle(title?: string | null): boolean {
  const t = (title ?? '').trim()
  return !t || GENERIC_RECORD_TITLE.test(t)
}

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
    // A district, ward, precinct or part number tells two meetings apart, so it stays; other numbers are dates.
    .replace(/\b(district|ward|precinct|part|zone|area)\s+(\d+)/g, '$1 n$2n')
    .replace(/\b\d+(st|nd|rd|th)?\b/g, ' ')
    .replace(MONTH_WORDS, ' ')
    .replace(/[^a-z0-9\s]/g, ' ')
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
    const key = generic ? title.toLowerCase() : meetingNameKey(title, placeName)
    // One name inside the other counts only between a recording and the government's records for it, so "City Council"
    // and "City Council Finance Committee" on one day stay two meetings.
    const same = out.find(
      (r) =>
        r.day === day &&
        // Two different recordings are two meetings, whatever they are called.
        !(r.meeting.video_id && m.video_id && r.meeting.video_id !== m.video_id) &&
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
    out.push({ meeting: m, records: null, key, day })
  }
  // A bare "Agenda" is a named meeting's paperwork only when that day has exactly one; it then carries the link.
  const bare = (r: LatestMeetingRow) =>
    isPlatformMeeting(r.meeting) && GENERIC_RECORD_TITLE.test((r.meeting.title || r.meeting.record_label || '').trim())
  const dropped = new Set<(typeof out)[number]>()
  for (const r of out.filter(bare)) {
    const named = out.filter((o) => o !== r && o.day === r.day && !bare(o))
    if (named.length === 1 && !named[0]!.records) {
      named[0]!.records = r.meeting
      dropped.add(r)
    }
  }
  return out
    .filter((r) => !dropped.has(r))
    .slice(0, max)
    .map(({ meeting, records }) => ({ meeting, records }))
}
