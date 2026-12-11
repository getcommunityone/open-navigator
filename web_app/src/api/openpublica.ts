// API client for Open Publica meetings (#2191, story #2186): meetings for places we don't record ourselves, with
// Open Publica's AI summary, topics, links and an on-demand transcript. Text arrives already privacy-redacted
// ("First L." for private residents); speakers are "Speaker N", never names.
import api from '../lib/api'
import { withSpan } from '../instrumentation'

export interface OpenPublicaTopic {
  topic: string
  conversation_percentage: number | null
}

export interface OpenPublicaMeetingCard {
  meeting_id: string
  title: string | null
  /** ISO yyyy-mm-dd */
  meeting_date: string | null
  body_name: string | null
  jurisdiction_id: string | null
  jurisdiction_name: string | null
  jurisdiction_type: string | null
  state_code: string | null
  state: string | null
  summary_preview: string | null
  topics: OpenPublicaTopic[]
  video_id: string | null
  /** The government's own recording or meeting page. */
  source_url: string | null
  /** The meeting's page on openpublica.com (always link it: their citation rule). */
  openpublica_url: string
  /** True when we also analysed this recording; our_event_meeting_id is our meeting page. */
  in_our_archive: boolean
  our_event_meeting_id: number | null
}

export interface OpenPublicaMeetingDetail extends OpenPublicaMeetingCard {
  summary: string | null
  video_url: string | null
  thumbnail_url: string | null
  duration_seconds: number | null
  transcript_available: boolean
  attribution: string
}

export interface OpenPublicaMeetingList {
  items: OpenPublicaMeetingCard[]
  pagination: { total: number; limit: number; offset: number }
  attribution: string
}

export interface OpenPublicaTranscriptSegment {
  start: number | null
  end: number | null
  speaker: string | null
  text: string
}

export interface OpenPublicaTranscript {
  meeting_id: string
  jurisdiction_name: string | null
  state_code: string | null
  body_name: string | null
  segments: OpenPublicaTranscriptSegment[]
  openpublica_url: string
  source_url: string | null
  attribution: string
}

export interface OpenPublicaListParams {
  jurisdictionId?: string
  state?: string
  city?: string
  q?: string
  limit?: number
  offset?: number
}

export function openPublicaMeetingPath(meetingId: string): string {
  return `/meetings/openpublica/${encodeURIComponent(meetingId)}`
}

export async function fetchOpenPublicaMeetings(p: OpenPublicaListParams = {}): Promise<OpenPublicaMeetingList> {
  return withSpan('openpublica.meetings.list', async () => {
    const res = await api.get<OpenPublicaMeetingList>('/openpublica/meetings', {
      params: {
        jurisdiction_id: p.jurisdictionId,
        state: p.state,
        city: p.city,
        q: p.q,
        limit: p.limit,
        offset: p.offset,
      },
    })
    return res.data
  })
}

export async function fetchOpenPublicaMeeting(meetingId: string): Promise<OpenPublicaMeetingDetail> {
  return withSpan('openpublica.meetings.detail', async () => {
    const res = await api.get<OpenPublicaMeetingDetail>(`/openpublica/meetings/${encodeURIComponent(meetingId)}`)
    return res.data
  })
}

/** Open Publica's copy of one of our recordings, or null when they don't have it. */
export async function fetchOpenPublicaByVideo(videoId: string): Promise<OpenPublicaMeetingDetail | null> {
  return withSpan('openpublica.meetings.by_video', async () => {
    const res = await api.get<OpenPublicaMeetingDetail | null>(
      `/openpublica/meetings/by-video/${encodeURIComponent(videoId)}`,
    )
    return res.data ?? null
  })
}

export async function fetchOpenPublicaTranscript(meetingId: string): Promise<OpenPublicaTranscript> {
  return withSpan('openpublica.meetings.transcript', async () => {
    const res = await api.get<OpenPublicaTranscript>(
      `/openpublica/meetings/${encodeURIComponent(meetingId)}/transcript`,
    )
    return res.data
  })
}

export interface MeetingByVideoRef {
  event_meeting_id: number | null
  openpublica_meeting_id: string | null
}

/** Our meeting page for a recording (#3069): the analyzed event_meeting for a YouTube id, else the Open Publica meeting
 *  that holds it (matched on `url`, an archive.org recording, when given). Both null when we hold neither. */
export async function fetchMeetingByVideo(videoId: string, url?: string): Promise<MeetingByVideoRef> {
  return withSpan('meeting.by_video', async () => {
    const res = await api.get<MeetingByVideoRef>(`/meeting/by-video/${encodeURIComponent(videoId)}`, {
      params: url ? { url } : undefined,
    })
    return res.data
  })
}
