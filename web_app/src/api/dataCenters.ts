// API client for the data-center "Jobs promised" panel (issue #246, DC-1.1).
// Backs GET /api/data-centers/job-claims, which returns verbatim jobs claims
// made in public meetings, split by phase. No fabricated rows — an empty
// `items` array means no claims were found for the scope.
//
import type { components } from '../lib/api.types'
import type { DecisionPeople } from './topics'
import api from '../lib/api'
import { withSpan } from '../instrumentation'

// Generated from the FastAPI schema (`npm run gen:api`), so the page and the API
// can't drift apart.
type Schemas = components['schemas']

// --- who spoke for and against, and the recorded votes (#930) ------------------------------------------------------
// Written by hand to match `DataCenterPositionsResponse` in api/routes/data_centers.py; `npm run gen:api` adds the same
// shapes to api.types.ts.

export interface PositionTotals {
  /** Meetings the counts come from. */
  meetings: number | null
  /** Analysed meetings in scope where a data center came up. */
  meetings_reviewed: number | null
  speakers_for: number | null
  speakers_against: number | null
  speakers_question: number | null
  speakers_neutral: number | null
  decisions_with_tally: number | null
  /** Null (never 0) when no decision recorded a tally. */
  votes_for: number | null
  votes_against: number | null
}

export interface PositionQuote {
  public_comment_id: string
  /** The speaker's own words, verbatim from the transcript. */
  quote: string
  speaker_role?: string | null
  /** "Audra T." (#1036): first name + last initial, or the first name only; null when no name was heard. */
  speaker_display_name?: string | null
  jurisdiction_name?: string | null
  state_code?: string | null
  meeting_date?: string | null
  video_url?: string | null
  start_seconds?: number | null
  jump_url?: string | null
  /** The item the comment is on (a contested decision or an uncontested item); null for general public comment. */
  decision_headline?: string | null
  /** Why the comment counts (#932): its decision or uncontested item names a data center, its own words do, or another speaker on the same item does. */
  match_basis?: 'data_center_decision' | 'data_center_item' | 'own_words' | 'same_item' | 'caption_shape' | null
}

/** One state's speaker sums for the home box map (#1087); national, never narrowed by the scope. Generated type. */
export type PositionStateCount = Schemas['PositionStateCount']

/**
 * One government's speaker sums in a drilled state (#2400): the same `data_center_meeting_position` rows (or caption-shape
 * fallback) that colour the state on the national map, matched to the government the way `/api/topics/{id}/places` is,
 * so `jurisdiction_id` lines up with that endpoint's rows. Written by hand to match `DataCenterPositionPlace`.
 */
export interface DataCenterPositionPlace {
  jurisdiction_id: string
  jurisdiction_name?: string | null
  speakers_for: number
  speakers_against: number
  speakers_question: number
  speakers_neutral: number
  meetings: number
}

export interface DataCenterPositionsResponse {
  scope: Schemas['JobClaimScope']
  /** False when the table is not in the database yet: every total is null, not zero. */
  available: boolean
  totals: PositionTotals
  quotes: { for: PositionQuote[]; against: PositionQuote[]; question: PositionQuote[] }
  /** Speakers per state across the country (#1087); empty when the table isn't loaded. Optional for older servers. */
  by_state?: PositionStateCount[]
  /** #2400: speakers per government in the scope's state; filled only when `state` is given. Optional for older servers. */
  by_place?: DataCenterPositionPlace[]
  /** National totals of Jev's meeting readings for the home hero (#1122); null when the lean table isn't loaded. */
  lean_totals?: Schemas['LeanTotals'] | null
  /** The same AI-reading totals narrowed to the scope (#1134); equal to lean_totals nationally. */
  scope_lean_totals?: Schemas['LeanTotals'] | null
  /** Analysed public comments, caption stance_shape cues, or both (#1500). */
  speaker_source?: 'analysis' | 'caption_shape' | 'mixed' | null
}

/** Public speakers for and against a data center item, questions asked and recorded votes, for the scope (#930). */
export async function fetchDataCenterPositions(params: {
  state?: string
  city?: string
  limit?: number
  /** Up to this many quotes per state and side instead of `limit` per side (the home map, named speakers first). */
  perState?: number
}): Promise<DataCenterPositionsResponse> {
  const q: Record<string, string> = {}
  if (params.limit) q.limit = String(params.limit)
  if (params.perState) q.per_state = String(params.perState)
  if (params.state) q.state = params.state
  if (params.city) q.city = params.city
  const scopeLevel = params.city ? 'city' : params.state ? 'state' : 'national'
  return withSpan(
    'data-centers.positions.load',
    async (span) => {
      const res = await api.get<DataCenterPositionsResponse>('/data-centers/positions', { params: q })
      span.setAttribute('data_centers.positions.available', res.data?.available === true)
      return res.data
    },
    { 'data_centers.scope_level': scopeLevel },
  )
}

/** One decision a local meeting took on a data center item, debated or taken up without debate (#933). */
export interface DataCenterDecision extends DecisionPeople {
  data_center_decision_id: string
  /** True: debated. False: taken up without debate (consent agenda). */
  contested: boolean
  headline?: string | null
  outcome?: string | null
  /** Recorded yes / no votes; null unless a debated decision's tally records both sides. */
  votes_for?: number | null
  votes_against?: number | null
  /** How an item taken up without debate, as said ("voice vote", "5-0"); never parsed into numbers. */
  vote_text?: string | null
  meeting_date?: string | null
  jurisdiction_name?: string | null
  state_code?: string | null
  video_url?: string | null
  /** Site path of the decision's page; debated decisions only. */
  decision_url?: string | null
  /** The meeting's page in the app (#1293). */
  meeting_url?: string | null
  /** On a data center, or only mentioning one (#1293, api/routes/topic_relevance.py). Absent on older servers. */
  relevance?: 'on_topic' | 'in_passing' | null
  relevance_basis?: string | null
}

export interface DataCenterDecisionsResponse {
  scope: Schemas['JobClaimScope']
  /** False when the table is not in the database yet: every count is null, not zero. */
  available: boolean
  counts: {
    contested?: number | null
    uncontested?: number | null
    meetings?: number | null
    /** #1293: whole-scope split; absent on older servers. */
    on_topic?: number | null
    in_passing?: number | null
  }
  items: DataCenterDecision[]
}

/** A data center hearing whose official government page states the date together with the data center item (#955). */
export interface DataCenterHearing {
  data_center_hearing_id: string
  jurisdiction_id?: string | null
  jurisdiction_name?: string | null
  state_code?: string | null
  state?: string | null
  body_name?: string | null
  topic?: string | null
  meeting_date: string
  /** The official page that states the hearing. */
  source_url: string
  source_name?: string | null
  /** Verbatim excerpt of the official page; matched words in <mark>. */
  evidence?: string | null
  /** The page calls the date tentative, expected, not final or to be determined. */
  tentative?: boolean
  checked_at?: string | null
  is_upcoming: boolean
}

export interface DataCenterHearingsResponse {
  scope: Schemas['JobClaimScope']
  /** False when the table is not loaded: counts are null, not zero. */
  available: boolean
  counts: { upcoming?: number | null; past?: number | null }
  items: DataCenterHearing[]
}

/** Verified upcoming data center hearings for the scope, soonest first (#955). */
export async function fetchDataCenterHearings(params: {
  state?: string
  city?: string
  when?: 'upcoming' | 'past' | 'all'
}): Promise<DataCenterHearingsResponse> {
  const q: Record<string, string> = { when: params.when ?? 'upcoming' }
  if (params.state) q.state = params.state
  if (params.city) q.city = params.city
  const scopeLevel = params.city ? 'city' : params.state ? 'state' : 'national'
  return withSpan(
    'data-centers.hearings.load',
    async (span) => {
      const res = await api.get<DataCenterHearingsResponse>('/data-centers/hearings', { params: q })
      span.setAttribute('data_centers.hearings.count', res.data?.items?.length ?? 0)
      return res.data
    },
    { 'data_centers.scope_level': scopeLevel },
  )
}

/** Decisions on data center items for the scope, newest first, with whole-scope counts (#933). */
export async function fetchDataCenterDecisions(params: {
  state?: string
  city?: string
  limit?: number
}): Promise<DataCenterDecisionsResponse> {
  const q: Record<string, string> = {}
  if (params.limit) q.limit = String(params.limit)
  if (params.state) q.state = params.state
  if (params.city) q.city = params.city
  const scopeLevel = params.city ? 'city' : params.state ? 'state' : 'national'
  return withSpan(
    'data-centers.decisions.load',
    async (span) => {
      const res = await api.get<DataCenterDecisionsResponse>('/data-centers/decisions', { params: q })
      span.setAttribute('data_centers.decisions.count', res.data?.items?.length ?? 0)
      return res.data
    },
    { 'data_centers.scope_level': scopeLevel },
  )
}
export type JobClaim = Schemas['JobClaim']
export type JobClaimPhase = JobClaim['phase']
export type JobClaimsScope = Schemas['JobClaimScope']
export type JobClaimsResponse = Schemas['JobClaimsResponse']
export type DataCenterSite = Schemas['DataCenterSite']
export type DataCenterSiteStatus = NonNullable<DataCenterSite['status']>
export type DataCenterSitesResponse = Schemas['DataCenterSitesResponse']
export type DataCenterSitePoints = Schemas['SitePoints']
/** One site's matched building outline (#2663); `footprint` is a GeoJSON geometry. */
export interface DataCenterSiteStructure {
  data_center_site_id: string
  match_method: 'contains_point' | 'nearest_large' | string
  distance_m?: number | null
  square_feet?: number | null
  height_m?: number | null
  image_date?: string | null
  footprint: Record<string, unknown>
  source_url?: string | null
  license?: string | null
  attribution?: string | null
}
export async function fetchDataCenterSiteStructure(siteId: string): Promise<DataCenterSiteStructure> {
  const res = await api.get<DataCenterSiteStructure>(`/data-centers/sites/${encodeURIComponent(siteId)}/structure`)
  return res.data
}
export type DataCenterAgendaItem = Schemas['DataCenterAgendaItem']
export type DataCenterAgendaItemsResponse = Schemas['DataCenterAgendaItemsResponse']
export type DataCenterMeetingMention = Schemas['DataCenterMeetingMention']
export type DataCenterMeetingMentionsResponse = Schemas['DataCenterMeetingMentionsResponse']
export type AreaConcern = Schemas['AreaConcern']
export type AreaConcernsResponse = Schemas['AreaConcernsResponse']
export type CommunityEvent = Schemas['CommunityEvent']
export type CommunityEventsResponse = Schemas['CommunityEventsResponse']
export type DataCenterProject = Schemas['DataCenterProject']
export type DataCenterProjectsResponse = Schemas['DataCenterProjectsResponse']

export async function fetchJobClaims(params: {
  state?: string
  city?: string
  limit?: number
}): Promise<JobClaimsResponse> {
  const q: Record<string, string> = {}
  if (params.limit) q.limit = String(params.limit)
  if (params.state) q.state = params.state
  if (params.city) q.city = params.city
  const scopeLevel = params.city ? 'city' : params.state ? 'state' : 'national'
  // Low-cardinality attributes only (scope level, not the place name).
  return withSpan(
    'data-centers.job-claims.load',
    async (span) => {
      const res = await api.get<JobClaimsResponse>('/data-centers/job-claims', { params: q })
      span.setAttribute('data_centers.job_claims.count', res.data?.items?.length ?? 0)
      return res.data
    },
    { 'data_centers.scope_level': scopeLevel },
  )
}

/** Data center sites (DC-4.1, #249): Epoch AI, CC BY 4.0. Narrows by state only. */
/** Every mapped site, lean, for a map's "Data center locations" layer (#2233). No `state`: the whole country. */
export async function fetchDataCenterSitePoints(params: { state?: string } = {}): Promise<DataCenterSitePoints> {
  const res = await api.get<DataCenterSitePoints>('/data-centers/site-points', { params: params.state ? { state: params.state } : {} })
  return res.data
}

export async function fetchDataCenterSites(params: { state?: string; limit?: number }): Promise<DataCenterSitesResponse> {
  const q: Record<string, string> = {}
  if (params.state) q.state = params.state
  if (params.limit) q.limit = String(params.limit)
  return withSpan(
    'data-centers.sites.load',
    async (span) => {
      const res = await api.get<DataCenterSitesResponse>('/data-centers/sites', { params: q })
      span.setAttribute('data_centers.sites.count', res.data?.items?.length ?? 0)
      return res.data
    },
    { 'data_centers.scope_level': params.state ? 'state' : 'national' },
  )
}

/** Agendas that mention a data center (DC-4.2, #250), upcoming meetings first. */
export async function fetchDataCenterAgendaItems(params: {
  state?: string
  city?: string
  limit?: number
}): Promise<DataCenterAgendaItemsResponse> {
  const q: Record<string, string> = {}
  if (params.limit) q.limit = String(params.limit)
  if (params.state) q.state = params.state
  if (params.city) q.city = params.city
  const scopeLevel = params.city ? 'city' : params.state ? 'state' : 'national'
  return withSpan(
    'data-centers.agenda-items.load',
    async (span) => {
      const res = await api.get<DataCenterAgendaItemsResponse>('/data-centers/agenda-items', { params: q })
      span.setAttribute('data_centers.agenda_items.count', res.data?.items?.length ?? 0)
      return res.data
    },
    { 'data_centers.scope_level': scopeLevel },
  )
}

/** What residents object to in their meetings (DC-4.3, #251), for the area and nationally. */
export async function fetchAreaConcerns(params: { state?: string; city?: string }): Promise<AreaConcernsResponse> {
  const q: Record<string, string> = {}
  if (params.state) q.state = params.state
  if (params.city) q.city = params.city
  const res = await api.get<AreaConcernsResponse>('/data-centers/concerns', { params: q })
  return res.data
}

/** Meeting passages where a data center was discussed (#445), quoted from the transcript. */
export async function fetchDataCenterMeetingMentions(params: {
  state?: string
  city?: string
  limit?: number
  /** For the story map cards (#1230): up to this many passages per state, real meetings only, meetings where the
   *  public mostly opposed first, newest first (instead of the newest `limit`). Counts are unchanged. */
  quotesPerState?: number
}): Promise<DataCenterMeetingMentionsResponse> {
  const q: Record<string, string> = {}
  if (params.limit) q.limit = String(params.limit)
  if (params.quotesPerState) q.quotes_per_state = String(params.quotesPerState)
  if (params.state) q.state = params.state
  if (params.city) q.city = params.city
  const scopeLevel = params.city ? 'city' : params.state ? 'state' : 'national'
  return withSpan(
    'data-centers.meeting-mentions.load',
    async (span) => {
      const res = await api.get<DataCenterMeetingMentionsResponse>('/data-centers/meeting-mentions', { params: q })
      span.setAttribute('data_centers.meeting_mentions.count', res.data?.items?.length ?? 0)
      return res.data
    },
    { 'data_centers.scope_level': scopeLevel },
  )
}

/** Company-hosted data center meetings found in news and press releases (#532). */
export async function fetchCommunityEvents(params: {
  state?: string
  city?: string
  projectId?: string
  limit?: number
}): Promise<CommunityEventsResponse> {
  const q: Record<string, string> = {}
  if (params.limit) q.limit = String(params.limit)
  if (params.state) q.state = params.state
  if (params.city) q.city = params.city
  if (params.projectId) q.project_id = params.projectId
  const scopeLevel = params.city ? 'city' : params.state ? 'state' : 'national'
  return withSpan(
    'data-centers.community-events.load',
    async (span) => {
      const res = await api.get<CommunityEventsResponse>('/data-centers/community-events', { params: q })
      span.setAttribute('data_centers.community_events.count', res.data?.items?.length ?? 0)
      return res.data
    },
    { 'data_centers.scope_level': scopeLevel },
  )
}

/** Data center projects with companies, sourced figures and a timeline (#531/#532). */
export async function fetchDataCenterProjects(params: {
  state?: string
  city?: string
  source?: 'curated' | 'epoch'
}): Promise<DataCenterProjectsResponse> {
  const q: Record<string, string> = {}
  if (params.state) q.state = params.state
  if (params.city) q.city = params.city
  if (params.source) q.source = params.source
  const scopeLevel = params.city ? 'city' : params.state ? 'state' : 'national'
  return withSpan(
    'data-centers.projects.load',
    async (span) => {
      const res = await api.get<DataCenterProjectsResponse>('/data-centers/projects', { params: q })
      span.setAttribute('data_centers.projects.count', res.data?.items?.length ?? 0)
      return res.data
    },
    { 'data_centers.scope_level': scopeLevel },
  )
}

// --- comment-level metrics from our own captions (#1233) -----------------------------------------------------------
// Shapes from the FastAPI schema (`CommentMetricsResponse` in api/routes/data_center_comments.py).
export type DataCenterCommentMetrics = Schemas['CommentMetricsResponse']

/** Public comments about data centers segmented from our YouTube captions, with free keyword counts (#1233). */
export async function fetchDataCenterCommentMetrics(params: {
  year?: number
  state?: string
  city?: string
}): Promise<DataCenterCommentMetrics> {
  return withSpan('fetch-data-center-comment-metrics', async () => {
    const q: Record<string, string> = { year: String(params.year ?? 2026) }
    if (params.state) q.state = params.state
    if (params.city) q.city = params.city
    const res = await api.get<DataCenterCommentMetrics>('/data-centers/comment-metrics', { params: q })
    return res.data
  })
}

// --- unit readings (#3006): a state's map numbers from the reading of each comment, turn and passage -------------------
// Written by hand to match `DataCenterUnitReadingsResponse` in api/routes/data_center_unit_readings.py.

/** Counts for a place, the unplaced meetings or the whole state. Meetings and public comments are separate counts. */
export interface UnitReadingCounts {
  /** Meetings where data centers came up. Each meeting once, whichever source it came from. */
  discussion_meetings: number
  discussion_meetings_youtube: number
  discussion_meetings_openpublica: number
  /** Meetings where it is not established that data centers came up; not in `discussion_meetings`. */
  meetings_unclear: number
  meetings_with_public_comment: number
  /** Comments by members of the public about data centers: the five `comments_*` groups added up. */
  public_comments: number
  comments_for: number
  comments_against: number
  /** No clear side, and asked a question. */
  comments_question: number
  /** Raised concerns or took no position, and asked no question. */
  comments_neutral: number
  /** The side could not be told. Never shown as neutral. */
  comments_unclear: number
  /** Public comments that ask a question, whatever their side. */
  public_questions: number
  passages_role_unknown_or_official: number
  /** Comments reported in Open Publica's AI summary. Never part of `public_comments`. */
  summary_comments: number
  summary_for: number
  summary_against: number
  summary_neutral: number
  summary_unclear: number
}

export interface UnitReadingPlace extends UnitReadingCounts {
  jurisdiction_id: string
  jurisdiction_name?: string | null
  jurisdiction_type?: string | null
  geoid?: string | null
  county_geoid?: string | null
  latitude?: number | null
  longitude?: number | null
  first_meeting_date?: string | null
  last_meeting_date?: string | null
}

export interface DataCenterUnitReadingsResponse {
  state_code?: string | null
  state?: string | null
  /** False when the state has no unit readings: the map then keeps what it drew before. */
  available: boolean
  totals?: UnitReadingCounts | null
  /** The state's meetings that match no county: in the totals, in no place. */
  unplaced?: UnitReadingCounts | null
  by_place: UnitReadingPlace[]
  last_read_at?: string | null
}

export async function fetchDataCenterUnitReadings(params: { state: string }): Promise<DataCenterUnitReadingsResponse> {
  return withSpan(
    'data-centers.unit-readings.load',
    async (span) => {
      const res = await api.get<DataCenterUnitReadingsResponse>('/data-centers/unit-readings', { params: { state: params.state } })
      span.setAttribute('data_centers.unit_readings.available', res.data?.available === true)
      return res.data
    },
    { 'data_centers.state_code': params.state },
  )
}

/**
 * #3025, #3036: the same counts for any topic the unit readings cover, data centers included, for one period
 * (`GET /api/topics/{slug}/unit-readings?window=`). `available` says whether the state has unit readings at any time;
 * the counts and places cover `window` only, so a period with no meeting has zero counts and no places.
 */
export interface TopicUnitReadingsResponse extends DataCenterUnitReadingsResponse {
  topic_slug: string
  topic_id?: number | null
  /** The period counted, by the day of the meeting: `quarter` (the past 92 days), `year` or `all`. */
  window?: string
  /** The first day of the period; null for all time. */
  since?: string | null
}

export async function fetchTopicUnitReadings(params: { topic: string; state: string; window?: string }): Promise<TopicUnitReadingsResponse> {
  return withSpan(
    'topics.unit-readings.load',
    async (span) => {
      const res = await api.get<TopicUnitReadingsResponse>(`/topics/${encodeURIComponent(params.topic)}/unit-readings`, {
        params: { state: params.state, ...(params.window ? { window: params.window } : {}) },
      })
      span.setAttribute('topics.unit_readings.available', res.data?.available === true)
      return res.data
    },
    { 'topics.topic_slug': params.topic, 'topics.state_code': params.state, 'topics.window': params.window ?? '' },
  )
}
