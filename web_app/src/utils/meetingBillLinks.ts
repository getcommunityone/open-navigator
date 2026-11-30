import { formatTimestamp, meetingMomentPath } from '../lib/timestamp'

/** A meeting that named a state bill (`GET /api/bills/{bill_uid}/meetings`, #1072). */
export interface BillMeeting {
  meeting_bill_link_id: string
  video_id?: string | null
  event_meeting_id?: number | null
  meeting_date: string
  jurisdiction_name?: string | null
  state_code: string
  state?: string | null
  match_method: string
  match_methods: string[]
  /** Verbatim excerpt with the bill reference in <mark>; render with highlightSnippet. */
  match_text: string
  start_seconds?: number | null
  url: string
}

export interface BillMeetingsResponse {
  bill_uid: string
  available: boolean
  total: number
  meetings: BillMeeting[]
}

/** A state bill a meeting named (`GET /api/meetings/{video_id}/bills`, `/api/meeting/{id}/bills`, #1072). */
export interface MeetingBill {
  meeting_bill_link_id: string
  bill_uid: string
  identifier: string
  bill_title?: string | null
  state_code: string
  jurisdiction_name?: string | null
  meeting_date: string
  match_method: string
  match_methods: string[]
  match_text: string
  start_seconds?: number | null
  url: string
}

export interface MeetingBillsResponse {
  available: boolean
  total: number
  bills: MeetingBill[]
}

/** The bill page for one bill in one session. */
export function billPath(billUid: string): string {
  return `/bill/${encodeURIComponent(billUid)}`
}

/** Where a link's source opens: our meeting page at the moment when the meeting is analyzed, else the source itself. */
export function meetingLinkTarget(m: Pick<BillMeeting, 'event_meeting_id' | 'start_seconds' | 'url'>): {
  internal: boolean
  href: string
} {
  if (m.event_meeting_id != null) {
    return { internal: true, href: meetingMomentPath(String(m.event_meeting_id), m.start_seconds ?? null) }
  }
  // A decision link is one of our own pages (/decisions/<id>); open it in the app.
  if (m.url.startsWith('/')) return { internal: true, href: m.url }
  return { internal: false, href: m.url }
}

const SOURCE_LABEL: Record<string, string> = {
  transcript: 'Said in the meeting',
  decision: 'In a decision',
  minutes: 'In the minutes',
  agenda: 'On the agenda',
  analysis: 'In the meeting analysis',
}

/** Where the bill's number was found, in words, with the moment when it was said. */
export function sourceLabel(m: Pick<BillMeeting, 'match_method' | 'start_seconds'>): string {
  const base = SOURCE_LABEL[m.match_method] ?? 'In the meeting record'
  return m.match_method === 'transcript' && m.start_seconds != null
    ? `${base} at ${formatTimestamp(m.start_seconds)}`
    : base
}
