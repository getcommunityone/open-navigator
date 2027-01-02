// API client for the policy-topic taxonomy (browse of topics + their keyword
// clusters). Backs the Browse Topics page.
import api from '../lib/api'
import type { components } from '../lib/api.types'
import type { HeadlineFields } from '../components/HeadlineSummary'

export interface TopicSummary {
  topic_id: number
  name: string
  query_id: string | null
  keywords: string[]
  /** Transcript snippets tagged with this topic — the API sorts by this desc.
   *  0 for curated topics (CivicSearch never tagged them). */
  transcript_occurrences: number
  /** 'civicsearch' (CivicSearch taxonomy) or 'curated' (hand-authored, e.g.
   *  "Data centers"). Older API builds omit it. */
  source?: 'civicsearch' | 'curated' | string
  /** Meetings whose transcript matched the topic, in the requested scope
   *  (national, state, or city when both `state` and `city` are passed).
   *  null/undefined = no count available. */
  meeting_count?: number | null
  /** One topic system (#1851). Absent on older API builds = active. */
  status?: TopicStatus
  /** Merged themes: the curated slug they map to. */
  merged_into?: string | null
}

/** `inactive`: a curated topic not yet published (#2100). */
export type TopicStatus = 'active' | 'merged' | 'retired' | 'inactive'

/** `GET /api/topics/{ref}/status` (#1851). `name` is null for merged and retired themes. */
export interface TopicDetail {
  topic_id: number | null
  name: string | null
  query_id: string | null
  source: string | null
  status: TopicStatus
  merged_into: string | null
}

/** A topic's status by id or slug. Unknown topics reject with a 404 (the caller shows its not-found page). */
export async function fetchTopicStatus(ref: string): Promise<TopicDetail> {
  const res = await api.get<TopicDetail>(`/topics/${encodeURIComponent(ref)}/status`)
  return res.data
}

export interface InactiveTopics {
  ids: Set<number>
  slugs: Set<string>
}

export function inactiveTopics(topics: TopicSummary[]): InactiveTopics {
  const out: InactiveTopics = { ids: new Set(), slugs: new Set() }
  for (const t of topics) {
    if (t.status && t.status !== 'active') {
      out.ids.add(t.topic_id)
      if (t.query_id) out.slugs.add(t.query_id)
    }
  }
  return out
}

/** The merged and retired themes (ids and slugs), for lists that do not come from `/api/topics` (yoy, rankings). */
export async function fetchInactiveTopics(): Promise<InactiveTopics> {
  const res = await api.get<TopicSummary[]>('/topics', { params: { include_inactive: true } })
  return inactiveTopics(res.data)
}

/** Drop merged and retired themes from any list keyed by topic id or slug. */
export function dropInactive<T extends { topic_id: number; slug?: string | null }>(rows: T[], inactive: InactiveTopics | undefined): T[] {
  if (!inactive) return rows
  return rows.filter((r) => !inactive.ids.has(r.topic_id) && !(r.slug && inactive.slugs.has(r.slug)))
}

/** Fetch the topic catalog. Pass a 2-letter `state` (and optional `city`) to
 *  restrict to topics discussed there and get matching meeting_count grain. */
export async function fetchTopics(state?: string, city?: string): Promise<TopicSummary[]> {
  const params: Record<string, string> = {}
  if (state) params.state = state
  if (state && city) params.city = city
  const res = await api.get<TopicSummary[]>('/topics', {
    params: Object.keys(params).length ? params : undefined,
  })
  return res.data
}

/** A meeting whose transcript matched a curated topic's keywords. */
export interface TopicMeeting extends HeadlineFields {
  video_id: string
  title: string | null
  /** ISO yyyy-mm-dd or null. */
  date: string | null
  state_code: string | null
  state: string | null
  city: string | null
  jurisdiction_name: string | null
  video_url: string | null
  /** Verbatim transcript passage with the matched words in <mark>…</mark>.
   *  Render with highlightSnippet (React-escaped), never as raw HTML. */
  excerpt: string | null
  /** #3265: 'openpublica_summary' = a passage of Open Publica's AI meeting summary, not the recording's words
   *  (no moment in the video). Absent on the transcript lists. */
  excerpt_source?: 'transcript' | 'openpublica_summary' | null
  n_keyword_hits: number
  /** Seconds into the recording where the topic first comes up, from timed captions (#2547); null without timings. */
  start_seconds?: number | null
  /** The recording's YouTube id when `video_id` is not one (#2725): an Open Publica transcript ('openpublica:<id>') whose
   *  recording is on YouTube. `video_url` stays the openpublica.com citation page. Null otherwise. */
  youtube_id?: string | null
  /** Direct playable https://archive.org/ media URL for an Open Publica meeting (#3064); `video_url` stays the citation. */
  audio_url?: string | null
  /** #3500: https still of a recording not on YouTube (Open Publica's thumbnail); null/absent: no image box. */
  thumbnail_url?: string | null
  /** Who said the passage, from their self-introduction in the recording (#1231): an official's name, a resident's
   *  "First L.", or null (unknown, or withheld for a student, a minor or a school board resident). /states only. */
  speaker_display_name?: string | null
  /** The official's title, or "Resident" when they said they live here; null otherwise. */
  speaker_role?: string | null
  /** On `/states` `newest` (#1230) and `/meetings` (#1293): how the public leaned at this meeting in the AI reading
   *  (topic_meeting_lean, same thresholds as the map): 'against' | 'for' | 'split' | 'silent', or null when not read. */
  public_stance?: 'against' | 'for' | 'split' | 'silent' | null
  /** `/meetings` (#1293): the meeting's five-position public reading (water fluoridation), only when on the same side. */
  public_position?: string | null
  /** `/meetings`: what the council or board did on the topic, in the same AI reading. */
  vote?: 'advanced' | 'blocked' | 'tabled_or_deferred' | null
  /** `/meetings`: the card's position chip key and where it comes from; both null = no chip. 'meeting' is the meeting's
   *  overall public position, never the quoted speaker's. */
  position?: string | null
  position_source?: 'speaker' | 'meeting' | 'vote' | null
  /** `/meetings`: named public commenters whose words matched the topic ("First L."), up to 3, and how many in all. */
  commenters?: string[]
  commenter_count?: number
  /** `/meetings`: no person, no public position and no vote on record. */
  in_passing?: boolean
  /** `/meetings`: the meeting's page in the app, or null. */
  meeting_url?: string | null
  /** Viral signal fields (#1887; populated for topic_id = 100902). */
  viral_level?: number | null
  viral_stars?: string | null
  view_z_score?: number | null
  view_count?: number | null
  channel_mean_views?: number | null
  view_delta?: number | null
  peak_timestamp_seconds?: number | null
  peak_timestamp_label?: string | null
  peak_timestamp_mentions?: number | null
  peak_timestamp_url?: string | null
}

/** `/meetings` (#1293): the scope's meetings by what the record says about people and positions. Never speakers. */
export interface TopicSaidCounts {
  against: number
  for: number
  split: number
  silent: number
  unread: number
  vote_advanced: number
  vote_blocked: number
  vote_tabled: number
  with_person: number
  public_position_meetings: number
  in_passing: number
}

export interface TopicMeetingList {
  topic_id: number
  total: number
  items: TopicMeeting[]
  /** First page only; null on later pages or on a serving copy without the tables. */
  position_counts?: TopicSaidCounts | null
  /** #5615: how many of `total` the AI read for the topic: "In passing" counts only these. Sent with `position_counts`. */
  read_total?: number | null
}

/** #3265: Open Publica meetings tied to the topic only by their summary. Not in the topic's meeting count. */
export async function fetchTopicSummaryMeetings(
  topicId: number,
  params: { state?: string; city?: string; limit?: number; offset?: number } = {},
): Promise<TopicMeetingList> {
  const res = await api.get<TopicMeetingList>(`/topics/${topicId}/summary-meetings`, { params })
  return res.data
}

export async function fetchTopicMeetings(
  topicId: number,
  params: { state?: string; city?: string; limit?: number; offset?: number; sort?: 'newest' | 'people'; side?: TopicSide; proposition?: string } = {},
): Promise<TopicMeetingList> {
  const res = await api.get<TopicMeetingList>(`/topics/${topicId}/meetings`, { params })
  return res.data
}

/** A decision whose record matched the topic (#1293), with its meeting and why it is on the topic or only in passing. */
export interface TopicDecision extends DecisionPeople {
  /** The record's own id (#6071). `event_decision_id` is set only for a debated decision, which has its own page. */
  decision_id: string
  source: 'youtube' | 'openpublica'
  /** Debated on the record; false for an item taken up without debate. */
  contested: boolean
  event_decision_id?: string | null
  title: string
  /** Matched passage, terms in <mark> (render with highlightSnippet). */
  excerpt?: string | null
  outcome?: string | null
  jurisdiction_name?: string | null
  state_code?: string | null
  state?: string | null
  meeting_name?: string | null
  meeting_date?: string | null
  /** The decision's own page; null for an item with no debate and for an Open Publica vote, which open their meeting. */
  decision_url?: string | null
  meeting_url?: string | null
  /** Open Publica's page for a vote it records, to credit it. */
  source_url?: string | null
  video_url?: string | null
  video_id?: string | null
  relevance: 'on_topic' | 'in_passing'
  relevance_basis: string
}

/** One person on a decision's side (#1320): an official by full name and reliable role, anyone else "First L.". */
export interface DecisionPerson {
  name: string
  role?: string | null
  kind: 'official' | 'resident'
}

/** Who was on each side of a decision, and its recorded vote (#1320). All optional: older servers omit them. */
export interface DecisionPeople {
  supported_by?: DecisionPerson[]
  opposed_by?: DecisionPerson[]
  spoke_on_it?: DecisionPerson[]
  supported_view?: string | null
  /** false: no counter view on record; null: the record has no competing views. */
  opposition_recorded?: boolean | null
  vote_yes?: number | null
  vote_no?: number | null
}

export interface TopicDecisionList {
  topic_id: number
  topic_slug?: string | null
  total: number
  on_topic_total: number
  in_passing_total: number
  on_topic: TopicDecision[]
  in_passing: TopicDecision[]
}

/** `GET /api/topics/{id}/decisions`: every decision on the topic (#6071) and ones that only mention it (#1293). */
export async function fetchTopicDecisions(
  topicId: number,
  params: { state?: string; city?: string; limit?: number; offset?: number } = {},
): Promise<TopicDecisionList> {
  const res = await api.get<TopicDecisionList>(`/topics/${topicId}/decisions`, { params })
  return res.data
}

export interface TopicStateCount {
  state_code: string
  state: string | null
  meetings: number
  /** #3202: the state's recorded meetings, all years: the denominator of the map's share. Null when not served. */
  recorded_meetings?: number | null
}

export interface TopicStates {
  topic_id: number
  total_meetings: number
  states: TopicStateCount[]
  /** The newest matched meeting per state, with its verbatim passage. */
  newest: TopicMeeting[]
}

/** Meetings per state for a curated topic, and each state's newest passage(s) (#1013, #1357). */
export async function fetchTopicStates(
  topicId: number,
  params: { state?: string; quotes_per_state?: number } = {},
): Promise<TopicStates> {
  const res = await api.get<TopicStates>(`/topics/${topicId}/states`, { params })
  return res.data
}

/** Whose position a topic map shows (#2016): the public's, the council's (officials), or either. The API default is public. */
export type TopicSide = 'public' | 'council' | 'all'
export const TOPIC_SIDES: readonly TopicSide[] = ['public', 'council', 'all']

/** What the Compare menu shows (#2038): all comments, the public's, the voting officials', or where the two took opposite sides. */
export type TopicCompare = 'all' | 'public' | 'officials' | 'divergence' | 'survey'
/** The v4 menu's default options. `survey` is left out on purpose (#3112): it appears only where the topic has a survey measure. */
export const TOPIC_COMPARES: readonly TopicCompare[] = ['all', 'public', 'officials', 'divergence']
/** Whether meetings where a side was heard but took no position count in a side's base (divergence only). */
export type TopicNeutral = 'exclude' | 'include'

/** One axis in one area of the divergence view (#2038): all counts are meetings. */
export interface DivergenceSide {
  positioned_meetings: number
  for_meetings: number
  against_meetings: number
  neutral_meetings: number
  majority: 'for' | 'against' | null
  /** The majority side's share of `positioned_meetings`, whole percent. */
  majority_pct: number | null
  publishable: boolean
}

export interface DivergenceArea {
  area_level: 'county' | 'state'
  /** 5-digit county geoid, or the 2-letter state code. */
  area_id: string
  area_name?: string | null
  public: DivergenceSide
  officials: DivergenceSide
  officials_validated: boolean
  /** Meetings read in the area (the larger of the two axes'). */
  meetings: number
  divergence: boolean
  divergence_reason: string
}

export interface TopicDivergence {
  topic_id: number
  proposition?: string | null
  neutral: TopicNeutral
  position_floor: number
  officials_validated: boolean
  available: boolean
  areas: DivergenceArea[]
}

/** `GET /api/topics/{id}/divergence` (#2038): public vs. voting officials per state (or per county of `state`). */
export async function fetchTopicDivergence(
  topicId: number,
  params: { state?: string; neutral?: TopicNeutral; proposition?: string } = {},
): Promise<TopicDivergence> {
  const res = await api.get<TopicDivergence>(`/topics/${topicId}/divergence`, { params })
  return res.data
}

/** The survey a topic's Survey map reads (#3112): one measure, from a free professionally run survey. Dates are ISO strings. */
export interface SurveyMeasure {
  measure_id: string
  kind: 'experience' | 'opinion' | string
  publisher: string
  survey_name: string
  /** The measure in plain words. */
  measure_label: string
  /** The question or measure wording, as the publisher gives it. */
  definition: string
  population: string | null
  unit: string
  higher_means: string | null
  is_modelled: boolean
  /** The finest level the source publishes. */
  area_level: 'county' | 'state' | string
  period_start: string | null
  period_end: string | null
  source_url: string
  citation_text: string | null
  fetched_at?: string | null
}

/** One area's estimate (#3112). `fips_code` is 5 digits for a county, 2 for a state; `value_pct` null means no estimate. */
export interface SurveyArea {
  jurisdiction_id: string
  fips_code: string
  state_code: string
  state: string | null
  county_name: string | null
  value_pct: number | null
  ci_low: number | null
  ci_high: number | null
  sample_size: number | null
  /** State opinion polls only (#3444): each state's own poll, because the wording differs by state; value_pct is then the share opposed. */
  pollster?: string | null
  question_text?: string | null
  population?: string | null
  field_start?: string | null
  field_end?: string | null
  favor_label?: string | null
  favor_pct?: number | null
  unsure_pct?: number | null
  poll_url?: string | null
}

export interface TopicSurveyMap {
  topic_id: number | null
  topic_slug: string
  state_code: string | null
  /** False when the survey tables are not published yet. */
  available: boolean
  /** Null: the topic has no survey measure and the map offers no Survey option. */
  measure: SurveyMeasure | null
  areas: SurveyArea[]
}

/** `GET /topics/{topic}/survey-map` (#3112): the topic's survey measure and its area estimates. `topic` is a slug or numeric id. */
export async function fetchTopicSurveyMap(topic: string | number, params: { state?: string } = {}): Promise<TopicSurveyMap> {
  const res = await api.get<TopicSurveyMap>(`/topics/${encodeURIComponent(String(topic))}/survey-map`, { params })
  return res.data
}

/** One of a topic's v4 propositions (#2016): its full slug and the label shown under the map title. */
export interface TopicProposition {
  slug: string
  label: string
}

/** Why a state, county or place is not coloured with a side (#2016). `null`/absent when it is publishable. */
export type PublishReason = 'below_floor' | 'not_validated' | 'no_reading'

/** Which reading fed a map: 'v4' (proposition readings; side and proposition apply) or 'v1' (topic_meeting_lean). */
export type TopicReadingVersion = 'v1' | 'v4'

/** One state's meetings and the AI reading of them (#1127): distinct meetings, never counted speakers. */
export interface TopicStanceStateCount {
  state_code: string
  state: string | null
  meetings: number
  lean_meetings: number
  public_against_meetings: number
  public_for_meetings: number
  /** Read as split (#1200): the public spoke but was divided, or the reading was unsure (mixed, or a lean under P 0.7). */
  no_side_meetings: number
  /** Read, but the public didn't speak on the topic (#1200): missing, never split. Absent on older servers. */
  silent_meetings?: number
  /** The public mostly opposed while officials mostly supported it. */
  disagreement_meetings: number
  /** v4 (#2016): always 'state' on this map. */
  area_level?: 'state'
  /** v4: true only where the state meets the floor and the side's reading was validated; null on a v1 topic (no gate). */
  publishable?: boolean | null
  publish_reason?: PublishReason | null
}

export interface TopicStanceMap {
  topic_id: number
  reading?: TopicReadingVersion
  side?: TopicSide
  /** v4: the ONE proposition read (full slug) and the topic's propositions, p1 first. */
  proposition?: string | null
  propositions?: TopicProposition[]
  /** #2101: how the proposition was chosen; `fallback_p1` means no question is contested in this scope yet. */
  default_reason?: TopicDefaultReason | null
  contested?: boolean
  contested_counts?: { for: number; against: number } | null
  /** False until the AI reading (`topic_meeting_lean`, #1126) has this topic: the map shows meetings only. */
  available: boolean
  by_state: TopicStanceStateCount[]
}

/** Meetings per state with the AI reading behind a topic story's four-colour box map (#1127). */
/** #2101: how a page's question was chosen. `unavailable` = p1 because the summary could not be read (not "nothing contested"). */
export type TopicDefaultReason = 'most_contested' | 'fallback_p1' | 'explicit' | 'unavailable'

/** The question a topic page opens on for its scope (#2101), asked once per page so every map, caption and list agree. */
export interface TopicDefaultProposition {
  topic_id: number
  proposition: string | null
  propositions: { slug: string; label: string }[]
  default_reason: TopicDefaultReason | null
  contested: boolean
  contested_counts: { for: number; against: number } | null
}

export async function fetchTopicDefaultProposition(
  topicId: number,
  params: { state?: string; city?: string } = {},
): Promise<TopicDefaultProposition> {
  const res = await api.get<TopicDefaultProposition>(`/topics/${topicId}/default-proposition`, { params })
  return res.data
}

export async function fetchTopicStanceMap(
  topicId: number,
  params: { state?: string; side?: TopicSide; proposition?: string } = {},
): Promise<TopicStanceMap> {
  const res = await api.get<TopicStanceMap>(`/topics/${topicId}/state-map`, { params })
  return res.data
}

/**
 * One government's meetings on a topic in a state (#1349), in the data-center map's `by_place` shape, so StoryCountyMap
 * reads it as it is. `speakers_*` are MEETINGS as the AI read them (public mostly opposed / supported / split), never
 * counted speakers; 0 where the government has no reading.
 */
export interface TopicPlaceCount {
  jurisdiction_id: string
  jurisdiction_name: string | null
  jurisdiction_type: string | null
  geoid: string | null
  /** #2916: the county this government lies in (a county is its own), so a county's meetings include its towns'. Null for a school district. */
  county_geoid?: string | null
  latitude: number | null
  longitude: number | null
  meetings: number
  lean_meetings: number
  speakers_against: number
  speakers_for: number
  speakers_neutral: number
  speakers_question: number
  silent_meetings: number
  public_against_meetings: number
  disagreement_meetings: number
  /** v4 (#2016): true only where this government meets the floor and the side was validated; null on a v1 topic. */
  publishable?: boolean | null
  publish_reason?: PublishReason | null
  /** #2961: public comments on the topic here (`topic_place_comment`), each in one bucket; optional until the API serves them. */
  meetings_with_public_comment?: number
  comments?: number
  comments_for?: number
  comments_against?: number
  comments_question?: number
  comments_neutral?: number
}

/** A county, or the state, rolled up from `proposition_area_summary` for one topic and side (#2016). */
export interface TopicAreaReading {
  area_level: 'county' | 'state'
  /** 5-digit county geoid, or the 2-letter state code. */
  area_id: string
  area_name?: string | null
  axis: string
  meetings_read: number
  meetings_enough_evidence: number
  for_meetings: number
  against_meetings: number
  split_meetings: number
  silent_meetings: number
  publishable: boolean
  publish_reason?: PublishReason | null
}

export interface TopicPlaces {
  topic_id: number
  reading?: TopicReadingVersion
  side?: TopicSide
  proposition?: string | null
  propositions?: TopicProposition[]
  state_area?: TopicAreaReading | null
  by_county?: TopicAreaReading[]
  state_code: string
  /** Distinct meetings on the topic in the state (the same count as /states for it). */
  total_meetings: number
  /** Meetings whose government can't be drawn: total minus the sum of `by_place`. Footnoted, never spread. */
  unplaced_meetings: number
  /** False until `topic_place_meeting` is published: the page keeps the state outline. */
  available: boolean
  by_place: TopicPlaceCount[]
  /** #3202: every government with recorded meetings in the state (with or without a meeting on the topic), the share's
   *  denominator. Null or absent when not served: the map then has no share to draw. */
  recorded_places?: TopicRecordedPlace[] | null
}

/** #3202: one government's recorded meetings (all years) and its meetings on the topic, placed like a `TopicPlaceCount`. */
export interface TopicRecordedPlace {
  jurisdiction_id: string
  jurisdiction_type: string | null
  geoid: string | null
  county_geoid?: string | null
  latitude: number | null
  longitude: number | null
  meetings: number
  recorded_meetings: number
}

/** `GET /api/topics/{id}/places?state=` (#1349): a topic's meetings per government for the state's county map. */
export async function fetchTopicPlaces(
  topicId: number,
  state: string,
  opts: { side?: TopicSide; proposition?: string } = {},
): Promise<TopicPlaces> {
  const res = await api.get<TopicPlaces>(`/topics/${topicId}/places`, { params: { state, ...opts } })
  return res.data
}

/** A company's newest mention: verbatim evidence with the matched words in <mark> (render with highlightSnippet). */
export interface TopicCompanyMention {
  mention_kind: string
  title?: string | null
  /** ISO yyyy-mm-dd or null. */
  date?: string | null
  jurisdiction_name?: string | null
  state_code?: string | null
  url?: string | null
  evidence?: string | null
}

/** One company a topic names (#1052), with its real meeting and decision counts in scope. */
export interface TopicCompany {
  company_key: string
  company_name: string
  aliases: string[]
  website_url?: string | null
  /** The organization page id, when the company is in MDM. */
  master_org_id?: string | null
  meetings: number
  decisions: number
  newest?: TopicCompanyMention | null
}

export interface TopicCompanies {
  topic_query_id: string
  scope: { level: string; state_code?: string | null; city?: string | null }
  companies: TopicCompany[]
}

/** `GET /api/topics/{queryId}/companies?state=&city=`: each company's meetings and decisions in scope, busiest first. */
export async function fetchTopicCompanies(queryId: string, state?: string, city?: string | null): Promise<TopicCompanies> {
  const params: Record<string, string> = {}
  if (state) params.state = state
  if (state && city) params.city = city
  const res = await api.get<TopicCompanies>(`/topics/${encodeURIComponent(queryId)}/companies`, {
    params: Object.keys(params).length ? params : undefined,
  })
  return res.data
}

/** One state's meetings for a topic, with its population when on record (#1125). */
export interface CaptionStateCount {
  state_code: string
  state: string | null
  meetings: number
  population: number | null
  /**
   * #2464: meetings on the topic and all recorded meetings in the state, this calendar year (to date) and last
   * (topic_meeting_year over recorded_meeting_year, as /api/topics/yoy). Null where the year isn't on record or the read
   * failed; absent on older servers. No trend is stated without both years.
   */
  meetings_this_year?: number | null
  meetings_last_year?: number | null
  recorded_this_year?: number | null
  recorded_last_year?: number | null
}

/** The real counts behind a topic caption for one scope (#1125). Null means not on record, never zero. */
export interface TopicCaptionFacts {
  topic: string
  topic_id: number
  scope: { level: string; state_code: string | null; state: string | null; city: string | null; county_geoid?: string | null; county?: string | null }
  meetings: number | null
  /** #1292: true when `meetings` is the nation's or a state's topic_meeting_year count, which `/counted-meetings` lists. */
  meetings_listed?: boolean
  /** #1776: the phrases a transcript must use for its meeting to count (curated topics, not data centers); else null. */
  phrases?: string[] | null
  /** Meetings per state for the whole country, largest first (never narrowed by the scope). */
  states: CaptionStateCount[]
  top_state: string | null
  /** #2464: the calendar years the states' *_this_year / *_last_year counts are for, as strings; null when unread. */
  this_year?: string | null
  last_year?: string | null
  ratio_to_next: number | null
  /** City scope: the place name the city matched, and meetings per place in the state. */
  place: string | null
  places: { name: string; meetings: number }[] | null
  /** Counted speakers (data centers only); `states` is how many states in scope have any (#1134). */
  speakers: { for: number; against: number; question: number; neutral: number; states?: number; meetings_reviewed?: number } | null
  /**
   * Recorded votes in scope (data centers only, #1289): decisions with a tally and their summed votes. Null when no meeting
   * in scope was reviewed; absent on older servers.
   */
  votes?: CaptionVotes | null
  /** #1330: officials' position in the meeting reading (P >= 0.7 for a side), and meetings with any position. */
  official_against_meetings?: number | null
  official_for_meetings?: number | null
  official_divided_meetings?: number | null
  /** Meetings with any recorded position, public (against, for or split) or official. */
  position_meetings?: number | null
  /** Meetings where both the public and officials took a position. */
  both_position_meetings?: number | null
  /** #1290, #2980: public comments in our meeting records in scope (YouTube captions and Open Publica; data centers only); their side isn't classified yet. */
  caption_comments?: { comments: number; governments: number; youtube?: number; openpublica?: number | null } | null
  /**
   * #1391: public speakers in scope whose own words on the topic a classifier read with confidence (low-confidence readings
   * are never served). A separate, labelled source ("speakers' own words, classifier"), never added to `speakers`.
   */
  classifier_speakers?: {
    source: string
    for: number
    against: number
    concerns_only: number
    no_position: number
    meetings: number
  } | null
  /** AI readings (Jev) of meeting transcripts: never counted speakers. */
  lean_meetings: number | null
  public_against_meetings: number | null
  /** States with at least one public-against meeting in scope (#1134); absent on older servers. */
  public_against_states?: number | null
  public_for_meetings: number | null
  /** #1200: meetings where the public spoke but was split or the reading unsure; absent on older servers. */
  public_split_meetings?: number | null
  /** #1200: meetings read where the public didn't speak on the topic; absent on older servers. */
  public_silent_meetings?: number | null
  disagreement_meetings: number | null
  disagreement_states: number | null
  /**
   * The broader scopes' AI readings (#1182): for a city `[state, national]`, for a state `[national]`, nationally null.
   * An entry is left out when no reading is loaded for it. Absent on older servers.
   */
  wider?: CaptionWiderLean[] | null
  /** #2016: which reading the lean fields come from, whose position (`side`) and which proposition (v4 only); absent on older servers. */
  reading?: 'v1' | 'v4'
  side?: TopicSide
  proposition?: string | null
  /**
   * #2077 (data centers only): the speaker, vote, comment and classifier-speaker fields above count this wider set (meetings
   * whose records mention data centers), not the topic's readings the headline and the map count. `meetings` is that set's
   * size in scope. Null for other topics and for a data-centers answer on the v1 reading.
   */
  v1_basis?: { source: string; meetings: number | null; covers: string[] } | null
}

/** Recorded votes in scope (#1289). */
export interface CaptionVotes {
  decisions: number
  for: number
  against: number
  /** #1290: decisions whose vote went for / against the data center (dbt vote_side); null when not available. */
  decisions_for?: number | null
  decisions_against?: number | null
}

/** One broader scope's AI reading (Jev) for the caption's fallback (#1182). */
export interface CaptionWiderLean {
  level: 'state' | 'national'
  state_code: string | null
  state: string | null
  lean_meetings: number
  public_against_meetings: number
  public_against_states: number
  /** #1200: absent on older servers. */
  public_for_meetings?: number
  public_split_meetings?: number
  public_silent_meetings?: number
  disagreement_meetings: number
  /** #1807: this scope's recorded votes, same meaning as `TopicCaptionFacts.votes`. Null when not read; absent on older servers. */
  votes?: CaptionVotes | null
}

/**
 * `GET /api/topics/{topic}/caption-facts?state=&city=&side=&proposition=` (#1125, #2016). `side` and `proposition` choose
 * the v4 reading the counts come from, the same as the map's fetchers; the server ignores them for a v1 topic.
 */
export async function fetchTopicCaptionFacts(
  topic: string,
  state?: string,
  city?: string | null,
  reading: { side?: TopicSide; proposition?: string; countyGeoid?: string | null } = {},
): Promise<TopicCaptionFacts> {
  const params: Record<string, string> = {}
  if (state) params.state = state
  if (state && reading.countyGeoid) params.county_geoid = reading.countyGeoid
  else if (state && city) params.city = city
  if (reading.side) params.side = reading.side
  if (reading.proposition) params.proposition = reading.proposition
  const res = await api.get<TopicCaptionFacts>(`/topics/${encodeURIComponent(topic)}/caption-facts`, { params })
  return res.data
}

/** `GET /api/topics/{topic}/heat-by-year?state=&city=` (#1418): mean speaker heat per year; thin years are omitted. */
export interface TopicHeatByYear {
  topic: string
  years: { year: string; mean: number; speakers_rated: number; share_heated: number | null; speakers_heated: number | null }[]
}

export async function fetchTopicHeatByYear(topic: string, state?: string, city?: string | null): Promise<TopicHeatByYear> {
  const params: Record<string, string> = {}
  if (state) params.state = state
  if (state && city) params.city = city
  const res = await api.get<TopicHeatByYear>(`/topics/${encodeURIComponent(topic)}/heat-by-year`, { params })
  return res.data
}

/** `GET /api/topics/{topic}/top-concern?state=&city=` (#1418): the most-cited concern in the opposing or heated turns. */
export interface TopicTopConcern {
  topic: string
  label: string | null
  count: number | null
  of: number | null
  basis: 'opposing' | 'heated' | null
  share: number | null
}

export async function fetchTopicTopConcern(topic: string, state?: string, city?: string | null): Promise<TopicTopConcern> {
  const params: Record<string, string> = {}
  if (state) params.state = state
  if (state && city) params.city = city
  const res = await api.get<TopicTopConcern>(`/topics/${encodeURIComponent(topic)}/top-concern`, { params })
  return res.data
}

/** One meeting or meeting document from `GET /api/topics/{topic}/meetings-by-place` (#1894, #4636). */
export interface TopicPlaceMeeting {
  meeting_id: string
  /** 'meeting' for a recorded meeting transcript; 'document' for a linked agenda or minutes PDF (#4636). */
  kind?: 'meeting' | 'document'
  /** Document kind ('minutes' or 'agenda') when kind is 'document'; null for recordings. */
  document_type?: string | null
  jurisdiction_id?: string | null
  jurisdiction_name?: string | null
  jurisdiction_type?: string | null
  /** ISO yyyy-mm-dd or null. */
  meeting_date?: string | null
  meeting_title?: string | null
  /** The meeting page in the app (/meetings/...), else the recording's or document's own URL. */
  url?: string | null
  /** Verbatim matched passage, matched words in <mark> (render with highlightSnippet). */
  snippet?: string | null
  /** The recording's YouTube id when its URL is YouTube's (#2450); null otherwise (then no thumbnail is shown). */
  youtube_id?: string | null
  /** Seconds into the recording where the passage starts, when known. */
  start_seconds?: number | null
  /** Who said the passage, where the record names them (#2450): "First L." for anyone but an official; null otherwise. */
  speaker_label?: string | null
  /** The speaker's recorded role; null without a speaker. */
  speaker_role?: string | null
}

export interface TopicPlaceMeetings {
  topic: string
  state_code: string
  available: boolean
  total: number
  /** How many of `total` are minutes and agendas. Missing means we don't know, so no meeting count is shown. */
  document_total?: number
  items: TopicPlaceMeeting[]
}

/** One page of `GET /api/topics/{topic}/counted-meetings` (#1292), newest first. */
export type CountedMeetings = components['schemas']['CountedMeetingList']
export type CountedMeeting = NonNullable<CountedMeetings['items']>[number]

/**
 * The meetings behind a topic's count (#5597): `total` is the map's own number for the nation, for a state, or, with
 * `jurisdictionIds`, for the governments of one county.
 */
export async function fetchCountedMeetings(
  topic: string,
  scope: { state?: string | null; jurisdictionIds?: readonly string[] | null },
  page: { limit: number; offset: number },
): Promise<CountedMeetings> {
  const params: Record<string, string | number> = { ...page }
  if (scope.state) params.state = scope.state
  if (scope.jurisdictionIds) params.jurisdiction_ids = scope.jurisdictionIds.join(',')
  const res = await api.get<CountedMeetings>(`/topics/${encodeURIComponent(topic)}/counted-meetings`, { params })
  return res.data
}

/** `GET /api/topics/{topic}/meetings-by-place` (#1894, #4636): a topic's meetings (and optionally minutes/agendas) in the governments of one county. `topic` is `data-centers` or a topic id. */
export async function fetchTopicPlaceMeetings(
  topic: string | number,
  state: string,
  jurisdictionIds: string[],
  limit = 20,
  includeDocuments = false,
): Promise<TopicPlaceMeetings> {
  const params: Record<string, string | number | boolean> = {
    state,
    jurisdiction_ids: jurisdictionIds.join(','),
    limit,
  }
  if (includeDocuments) params.include_documents = true
  const res = await api.get<TopicPlaceMeetings>(`/topics/${encodeURIComponent(String(topic))}/meetings-by-place`, {
    params,
  })
  return res.data
}
