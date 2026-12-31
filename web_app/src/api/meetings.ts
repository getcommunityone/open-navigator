// API client for the flat meeting browse list (GET /api/meetings). Meeting-grain
// cards linked to topics/questions through transcripts; each card drills into its
// own decisions via fetchDecisions({ meetingId }).
import api from '../lib/api'
import type { components } from '../lib/api.types'
import type { HeadlineFields } from '../components/HeadlineSummary'

/** `places` (#5566): the newest meeting of every place, newest first, so two busy towns don't fill the country's list. */
export type MeetingSort = 'recent' | 'places' | 'interesting' | 'decisions'

/** The lead decision GET /api/meetings returns for an analyzed meeting (only the fields a card shows). */
export interface LeadDecision {
  event_decision_id?: string | null
  decision_headline: string
  /** What was decided, in a sentence. Home addresses are already removed. */
  decision_statement?: string | null
  outcome?: string | null
  yes?: number | null
  no?: number | null
  /** The subject our reading gave it, as recorded ("Zoning and Land Use"). */
  primary_theme?: string | null
  /** The topic of the short list that subject belongs to ("Housing and zoning", #5566); null when it belongs to none. */
  topic_label?: string | null
  /** The one of the 18 themes that subject belongs to, by its slug (utils/meetingsPage.ts names it, #5596); null when none. */
  theme?: string | null
  /** The second in the meeting's recording where the decision comes up; null when we don't hold it. */
  start_seconds?: number | null
}

export interface MeetingCard extends HeadlineFields {
  /** The governing body's name ('City Council'); null when unknown. */
  body_type_label?: string | null
  /** The analysis summary of an analyzed meeting; null when absent. */
  meeting_summary?: string | null
  /** Lead decision of an analyzed meeting; null when absent. */
  lead_decision?: LeadDecision | null
  /** event_meeting_id; null for a meeting that isn't analyzed yet (no meeting page). */
  meeting_id: number | null
  title: string | null
  jurisdiction: string | null
  /** The id of the meeting's place, the one `/jurisdiction/:id` and a follow use (#5479). The API serves it only when
   *  the place table holds the place and it is in the card's state; otherwise null. */
  jurisdiction_id?: string | null
  /** That place's own name: what a Follow button says, so it names what is followed. */
  jurisdiction_place_name?: string | null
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
  /** Up to three items of its agenda, in the agenda's own words (#5814); empty when we have none. */
  agenda_items?: string[]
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
  /** A topic of the short list, by its slug (`fetchDecisionTopics`): meetings with a decision on it, which the card leads with. */
  topic?: string
  /** Only meetings with a decision a card can lead with. */
  decided?: boolean
  /** Only meetings where a No vote is on record for a decision, which the card leads with. */
  split?: boolean
  /** The kind of public body that met (`body_type`, #2822). */
  bodyType?: string
  /** Only read meetings with at least one decision (#5596). With `theme`, that decision is on it and leads the card. */
  hasDecisions?: boolean
  /** Only meetings with a decision that has at least one No vote, which the card leads with. */
  splitVote?: boolean
  /** ISO date: only meetings held on that day or later. */
  since?: string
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
      topic: params.topic || undefined,
      decided: params.decided || undefined,
      split: params.split || undefined,
      body_type: params.bodyType,
      has_decisions: params.hasDecisions || undefined,
      split_vote: params.splitVote || undefined,
      since: params.since,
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

/** One meeting read from a meeting platform (#5915), or null when we hold no such meeting (a 404 is "none", not an error). */
export async function fetchPlatformMeeting(platformMeetingId: string): Promise<MeetingCard | null> {
  try {
    const res = await api.get<MeetingCard>(`/meetings/platform/${encodeURIComponent(platformMeetingId)}`)
    return res.data
  } catch (err) {
    if ((err as { response?: { status?: number } })?.response?.status === 404) return null
    throw err
  }
}

/** A place's governing bodies with meeting counts, for the "Body" dropdown (#2823). */
export async function fetchMeetingBodies(state: string, city: string): Promise<MeetingBodiesResponse> {
  const res = await api.get<MeetingBodiesResponse>('/meetings/bodies', { params: { state, city } })
  return res.data
}

/** A topic of the short list decisions are shown under (#5566, api/decision_topics.py): the only place the list lives. */
export type DecisionTopic = components['schemas']['MeetingTopic']

/** The topics decisions in this scope belong to, in the list's own order. It is no ranking. */
export async function fetchDecisionTopics(scope: { jurisdictionId?: string; state?: string; city?: string } = {}): Promise<DecisionTopic[]> {
  const res = await api.get<components['schemas']['MeetingTopicsResponse']>('/meetings/topics', {
    params: { jurisdiction_id: scope.jurisdictionId, state: scope.state, city: scope.city },
  })
  return res.data.topics
}

/** One public meeting that is still to come (#5566). */
export type NextMeeting = components['schemas']['NextMeeting']
export type NextMeetings = components['schemas']['NextMeetings']

/** The next public meetings, soonest first: one place's, with the number its page shows, or a few across a state or the country. */
export async function fetchNextMeetings(o: { limit: number; jurisdictionId?: string; stateCode?: string }): Promise<NextMeetings> {
  const res = await api.get<NextMeetings>('/meetings/next', {
    params: { limit: o.limit, jurisdiction_id: o.jurisdictionId, state_code: o.stateCode },
  })
  return res.data
}

/** One public meeting still to come, with its town (#5596): the fields a town's own page has, and which town it is. */
export type PlacedMeeting = components['schemas']['PlacedMeeting']
export type ComingMeetings = components['schemas']['ComingMeetings']

/** Every public meeting from today on, soonest first: a state's, or the country's. `total` is counted as a town's page counts. */
export async function fetchComingMeetings(o: { state?: string; limit: number; offset?: number }): Promise<ComingMeetings> {
  const res = await api.get<ComingMeetings>('/meetings/upcoming', { params: { state: o.state, limit: o.limit, offset: o.offset } })
  return res.data
}
