// API client for the flat meeting browse list (GET /api/meetings). Meeting-grain
// cards linked to topics/questions through transcripts; each card drills into its
// own decisions via fetchDecisions({ meetingId }).
import api from '../lib/api'
import type { HeadlineFields } from '../components/HeadlineSummary'

export type MeetingSort = 'recent' | 'interesting' | 'decisions'

/** The one decision a meeting's card leads with: a No vote first, then a recorded view against, else the first. */
export interface LeadDecision {
  event_decision_id: string
  decision_headline: string
  decision_statement: string | null
  outcome: string | null
  primary_theme: string | null
  yes: number | null
  no: number | null
  reason: 'split_vote' | 'both_sides' | null
}

export interface SpeakerQuote {
  quote: string
  speaker: string
  speaker_group: string
  start_seconds: number
}

/** What people argued about most at a meeting read in full, voted on or not. */
export interface LeadItem {
  decision_headline: string
  /** "No vote" when none was taken. */
  outcome: string | null
  yes: number | null
  no: number | null
  spoke_for: number
  spoke_against: number
  /** Null when nobody spoke for that side, or their captions were garbled. */
  quote_for: SpeakerQuote | null
  quote_against: SpeakerQuote | null
}

export interface MeetingCard extends HeadlineFields {
  /** Analyzed meetings only: the stored AI summary and the decision to lead with. */
  views?: { text: string }[]
  meeting_summary?: string | null
  lead_decision?: LeadDecision | null
  /** Only for meetings read in full; shown in place of lead_decision. */
  lead_item?: LeadItem | null
  /** event_meeting_id; null for a meeting that isn't analyzed yet (no meeting page). */
  meeting_id: number | null
  title: string | null
  jurisdiction: string | null
  city: string | null
  state_code: string | null
  state: string | null
  /** meeting_date coerced to ISO yyyy-mm-dd, or null. */
  date: string | null
  decision_count: number
  question_count: number
  has_decisions: boolean
  video_id: string | null
  /** False for a recent transcribed meeting with no AI analysis yet (#509): it has
   *  no decisions or counts (0 is "unknown yet", never shown as a count) and links
   *  to its recording. Only `sort=recent` without a content filter returns these. */
  analyzed: boolean
  /** Recording URL (set on not-yet-analyzed meetings). */
  video_url?: string | null
  /** Verbatim transcript passage with the matched words in <mark>…</mark>, from the
   *  meeting's curated topic/question link; render via highlightSnippet. */
  evidence?: string | null
  /** What the passage matched: a curated topic name or a policy question. */
  evidence_label?: string | null
  /** The recording at the passage's moment; null when the transcript is untimed. */
  jump_url?: string | null
  /** 'openpublica' for a meeting from Open Publica (#2191): link openPublicaMeetingPath(openpublica_meeting_id). */
  source?: string | null
  openpublica_meeting_id?: string | null
  openpublica_url?: string | null
  /** A meeting read from a meeting platform (source 'platform', #4605): never transcribed or analyzed here.
   *  record_label says what it links to ("Agenda and minutes"); the card opens source_url, the meeting's page on
   *  the government's platform (platform_label names it). */
  platform_meeting_id?: string | null
  platform?: string | null
  platform_label?: string | null
  record_label?: string | null
  source_url?: string | null
  agenda_url?: string | null
  minutes_url?: string | null
}

export interface MeetingListParams {
  /** CivicSearch topic id — meetings whose transcript matches the topic keywords. */
  topicId?: number
  /** Canonical AI theme slug — the fallback topic axis. */
  theme?: string
  /** Policy-question id — meetings that instantiate it (via their decisions). */
  questionId?: string
  /** 2-letter state code or full state name. */
  state?: string
  city?: string
  /** One government, by its exact id (#4204); the state and city are then ignored. */
  jurisdictionId?: string
  /** Free-text filter over meeting title / jurisdiction. */
  q?: string
  sort?: MeetingSort
  /** sort=recent without a content filter: also list Open Publica meetings for these places (#2191). */
  includeOpenpublica?: boolean
  limit?: number
  offset?: number
}

export interface MeetingListResponse {
  items: MeetingCard[]
  pagination: { total: number; limit: number; offset: number }
}

/** Fetch a page of meeting cards, filtered/sorted server-side. Empty `items`
 *  (with total 0) is an honest "no meetings match" — never fabricated. */
export async function fetchMeetings(params: MeetingListParams = {}): Promise<MeetingListResponse> {
  const res = await api.get<MeetingListResponse>('/meetings', {
    params: {
      topic_id: params.topicId,
      theme: params.theme,
      question_id: params.questionId,
      state: params.state,
      city: params.city,
      jurisdiction_id: params.jurisdictionId,
      q: params.q,
      sort: params.sort,
      include_openpublica: params.includeOpenpublica || undefined,
      limit: params.limit,
      offset: params.offset,
    },
  })
  return res.data
}

/** One governing body that held meetings in a place (#2822). */
export interface MeetingBody {
  body_type: string
  body_type_label: string
  meetings: number
}

export interface MeetingBodiesResponse {
  /** Most meetings first; empty when the place has none. */
  bodies: MeetingBody[]
  meetings_with_body: number
  meetings_total: number
}

/** A place's governing bodies with meeting counts, for the "Body" dropdown (#2823). */
export async function fetchMeetingBodies(state: string, city: string): Promise<MeetingBodiesResponse> {
  const res = await api.get<MeetingBodiesResponse>('/meetings/bodies', { params: { state, city } })
  return res.data
}
