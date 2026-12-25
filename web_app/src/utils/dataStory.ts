// Pure copy and structure for the data stories (#884). Every sentence is computed from an API response: a figure is stated
// only when the endpoint returned it for the whole scope (never from a capped list), missing data gives a neutral
// description, and nothing here invents a number. Voice: contrasts, counts, rankings, shares and change over time. No causes,
// forecasts, judgments or claims about what people in general think: the records are meeting records, not a survey.
import { placeLoadingText, placePhase } from './placePhase'
import { loadingText } from '../components/loading/words'
import type {
  AreaConcernsResponse,
  CommunityEventsResponse,
  DataCenterAgendaItemsResponse,
  DataCenterDecisionsResponse,
  DataCenterMeetingMentionsResponse,
  DataCenterPositionsResponse,
  DataCenterProjectsResponse,
  DataCenterSitesResponse,
  JobClaimsResponse,
} from '../api/dataCenters'
import { communityEventKindLabel, concernLabel, siteSourcesText, siteTotal } from '../lib/dataCenterJobs'
import type { StanceQuestion } from '../api/stance'
import type { TimelineScope } from '../api/topicTimeline'
import { questionText } from './storyQuestion'
import { activeSiteCount } from './homeSignals'
import { countClauses, joinClauses } from './clauses'
import { recordName } from './recordNames'
import STORY_COPY from '../data/seo/story-copy.json'
import {
  DOT_CAP,
  cap,
  chartTitle,
  concernList,
  fmt,
  speakerCounts,
  statusLabel,
  tally,
  where,
  yearOf,
  type ChartData,
  type ChartKey,
  decisionsSentence,
} from './stanceGame'
import { PLAIN_NAMES } from './plainNames'

/** The place a story shows. `city` is only ever set together with a state. */
export interface StoryScope {
  stateCode?: string
  stateName: string | null
  city: string | null
  /**
   * The city as the label names it (#2175): the API's canonical `scope.city` once a response has it, else the city asked.
   * Labels only; queries keep `city`.
   */
  cityLabel?: string | null
  countyGeoid?: string | null
  county?: string | null
}

export type StoryData = Partial<Record<ChartKey, ChartData | null | undefined>>
export type LoadState = 'loading' | 'error' | 'ready'
export type StoryStatus = Partial<Record<ChartKey, LoadState>>

export interface StoryScreen {
  id: string
  /** The short word above the headline. Never a number. */
  eyebrow: string
  /** The dataset behind the screen's chart, or null for a screen without one. */
  chart: ChartKey | null
  /**
   * `overview` opens the record, `scope` sets the place, `verdict` asks the story's question after the record and shows how
   * readers answered (#950). `question` remains a kind for tests and any legacy screen helper; the story no longer opens on
   * it. `chart` is one dataset.
   */
  kind: 'question' | 'overview' | 'chart' | 'verdict' | 'upcoming' | 'nonprofits' | 'outcomes' | 'timeline' | 'next-steps'
  /** "For context": the screen is records about the topic that are not something said in a meeting (sites, projects). */
  kicker?: string
}

/** The Data Center Story: overview first, then voices and the record, then the question at the end (#950). */
export const DATA_CENTER_STORY: StoryScreen[] = [
  { id: 'overview', eyebrow: 'Overview', chart: null, kind: 'overview' },
  // What's coming up (#1302): scheduled meetings, hearings and open state bills; second, where a reader can still act.
  // Not recordName('upcoming'): this screen lists open state bills as well as hearings, so it keeps the wider name; its link
  // to the hearings section still says "Hearings coming up" (#1696).
  { id: 'upcoming', eyebrow: 'Coming up', chart: null, kind: 'upcoming' },
  // Who's working on this (#1345): the nonprofits in the place tied to data centers by the record.
  { id: 'nonprofits', eyebrow: 'Nonprofits', chart: null, kind: 'nonprofits' },
  // What happened next (#1314): the chain from the meetings to what followed.
  { id: 'outcomes', eyebrow: 'What happened', chart: null, kind: 'outcomes' },
  { id: 'voices', eyebrow: PLAIN_NAMES.comments, chart: 'positions', kind: 'chart' },
  { id: 'sites', eyebrow: recordName('sites'), chart: 'sites', kind: 'chart', kicker: 'For context' },
  // Data centers over time (#1348): sites by the year of their earliest real date, animated, with proposed sites ahead.
  { id: 'over-time', eyebrow: 'Over time', chart: null, kind: 'timeline', kicker: 'For context' },
  { id: 'projects', eyebrow: recordName('projects'), chart: 'projects', kind: 'chart', kicker: 'For context' },
  { id: 'jobs', eyebrow: recordName('jobs'), chart: 'job-claims', kind: 'chart' },
  { id: 'concerns', eyebrow: 'Concerns', chart: 'concerns', kind: 'chart' },
  { id: 'meetings', eyebrow: recordName('meetings'), chart: 'meeting-mentions', kind: 'chart' },
  { id: 'agendas', eyebrow: recordName('agendas'), chart: 'agenda-items', kind: 'chart' },
  { id: 'decisions', eyebrow: 'Decisions', chart: 'decisions', kind: 'chart' },
  { id: 'gatherings', eyebrow: recordName('gatherings'), chart: 'community-events', kind: 'chart' },
  // What you can do (#1692): every place's story has this step, whatever the data (never dropped when empty).
  { id: 'next-steps', eyebrow: 'What you can do', chart: null, kind: 'next-steps' },
  { id: 'verdict', eyebrow: 'Your answer', chart: null, kind: 'verdict' },
]

/**
 * Topics with a story. A story needs meeting recordings or transcripts behind it: figure-only data, such as census
 * measures, is shown under Explore, not here. `question` is the story's sentence, for lists (the home page, the hub).
 */
/**
 * Hand-counted speaker basis thresholds (#989, #1714, #1781). No headline says "hates" or "loves" (#4419); lean titles are
 * built in `storyCaption.ts` and only past its gates.
 */
export interface StorySpeakerBasis {
  side: 'for' | 'against'
  minRatio: number
  minSpeakers: number
}

export interface StoryEntry {
  /** The curated topic the story's maps read the v4 position readings for (#2042): `/api/topics/{topicId}/state-map`, `/places`, `/divergence`. */
  topicId: number
  title: string
  topic: string
  pack: string
  question: string
  screens: typeof DATA_CENTER_STORY
  speakerBasis?: StorySpeakerBasis
}

export const STORIES: Record<string, StoryEntry> = {
  'data-centers': {
    topicId: 100001,
    // Title, topic and question live in data/seo/story-copy.json, which the server's page meta reads too (#1430).
    title: STORY_COPY.stories['data-centers'].title,
    topic: STORY_COPY.stories['data-centers'].topic,
    pack: 'data-centers',
    question: STORY_COPY.stories['data-centers'].question,
    screens: DATA_CENTER_STORY,
    speakerBasis: {
      side: 'against',
      minRatio: 2,
      minSpeakers: 10,
    },
  },
}

const fmtN = (n: number) => n.toLocaleString('en-US')

export type StoryTitlePart = string | { blank: 'place' | 'topic' }

/** States with at least one hand-counted speaker in positions `by_state` (#1134), counted from the data. */
export function speakerStateCount(res: DataCenterPositionsResponse | null | undefined): number {
  const rows = res?.available ? (res.by_state ?? []) : []
  return rows.filter((r) => (r.speakers_for ?? 0) + (r.speakers_against ?? 0) + (r.speakers_question ?? 0) + (r.speakers_neutral ?? 0) > 0).length
}

/** Screen ids that were renamed: an old link still lands on the screen that replaced it. */
// 'scope' (Where) folded into the Overview, whose title carries the place picker (#1134).
const SCREEN_ALIASES: Record<string, string> = { turn: 'verdict', question: 'overview', scope: 'overview' }

/** The position of the screen a `?screen=` value names, or -1. */
export function storyScreenIndex(screens: ReadonlyArray<{ id: string }>, param: string | null | undefined): number {
  if (!param) return -1
  const id = SCREEN_ALIASES[param] ?? param
  return screens.findIndex((s) => s.id === id)
}

/**
 * The position, in a new list of screens, of the screen that was at `active` in the old one (#1731). A story drops its empty
 * screens as each request answers, so a position alone points at a neighbour once a screen before it has gone. When the
 * screen itself is gone, or there was no screen at that position, the position is returned as it was: where the reader
 * goes then is the landing rule's decision (`useStoryScreens`), not this function's.
 */
export function keptScreenIndex(prev: ReadonlyArray<{ id: string }>, next: ReadonlyArray<{ id: string }>, active: number): number {
  const id = prev[active]?.id
  if (!id) return active
  const at = next.findIndex((s) => s.id === id)
  return at >= 0 ? at : active
}

/** Every dataset the story reads. */
export const STORY_CHARTS: ChartKey[] = DATA_CENTER_STORY.flatMap((s) => (s.chart ? [s.chart] : []))

/** "Tuscaloosa, Alabama" / "Jefferson County, Alabama" / "Alabama" / "National": exactly what the story shows. */
export function storyScopeLabel(scope: StoryScope): string {
  if (!scope.stateName) return 'National'
  if (scope.county) return `${scope.county}, ${scope.stateName}`
  return scope.city ? `${scope.cityLabel || scope.city}, ${scope.stateName}` : scope.stateName
}

/**
 * The city a scope label names (#2175). The topic timeline and yoy endpoints answer `scope.city` with the government's
 * canonical name (#1354), so once that response is here for this state at city scope the label uses it ("tuscaloosa" ->
 * "Tuscaloosa"). Until then, and for a response about another state or level, it is the city asked, as typed: nothing is
 * guessed. An unknown city comes back echoed as passed, so it stays as typed. Null without a city or a state.
 */
export function canonicalScopeCity(
  askedCity: string | null | undefined,
  stateCode: string | null | undefined,
  res: { scope: Pick<TimelineScope, 'level' | 'state_code' | 'city'> } | null | undefined,
): string | null {
  if (!askedCity || !stateCode) return null
  const s = res?.scope
  const name = s?.city?.trim()
  if (!s || s.level !== 'city' || (s.state_code ?? '').toUpperCase() !== stateCode.toUpperCase() || !name) return askedCity
  return name
}

/**
 * One extra context line for a concerns round whose statement is about land use: how often land and property concerns appear in
 * the same data. Null unless that category is really in the data for the scope (never a placeholder).
 */
export function landConcernNote(res: AreaConcernsResponse | null | undefined, place: string | null): string | null {
  if (!res) return null
  const list = concernList(res, place) ?? []
  const total = list.reduce((a, c) => a + c.mention_count, 0)
  const land = list.find((c) => c.concern === 'land')
  if (!land || land.mention_count <= 0 || total <= 0) return null
  return `${cap(concernLabel('land'))} appear in ${fmt(land.mention_count)} of ${plural(total, 'concern mention')} (${Math.round((100 * land.mention_count) / total)}%).`
}

/** Where a "For context" screen's figures come from (they are not from meeting recordings or transcripts), or null. */
export function contextSourceFor(key: string | null | undefined): string | null {
  if (key === 'sites' || key === 'over-time') return 'Epoch AI and the US Data Center Registry'
  if (key === 'projects') return 'curated announcements and Epoch AI'
  return null
}

/** The place as it reads in "What did local meetings in ___ say about ...?": "the United States", "Alabama" or "Tuscaloosa, Alabama". */
export function storyPlaceDisplay(scope: StoryScope): string {
  return scope.stateName ? storyScopeLabel(scope) : 'the United States'
}

/**
 * The scope one chart really shows. Sites carry no city (the source has none), so with a city chosen the sites screen shows
 * the state and says so.
 */
export function chartScopeLabel(key: string, scope: StoryScope): string {
  if (key === 'sites' && scope.city) return scope.stateName ?? 'National'
  return storyScopeLabel(scope)
}

/** The place name a sentence uses (`null` is national). */
function placeFor(key: string, scope: StoryScope): string | null {
  const label = chartScopeLabel(key, scope)
  return label === 'National' ? null : label
}

const plural = (n: number, one: string, many = `${one}s`) => `${fmt(n)} ${n === 1 ? one : many}`
/** "Nationally, 84 meeting agendas name a data center." (#1709): the count is the subject, the verb agrees with it, and
 * the place comes first because a headline never starts with a figure. */
export const namesDataCenter = (n: number, thing: 'agenda' | 'passage', place: string | null, verb: 'name' | 'mention') =>
  `${place ? `In ${place}` : 'Nationally'}, ${plural(n, `meeting ${thing}`)} ${n === 1 ? `${verb}s` : verb} a data center.`
const lower = (s: string) => s.charAt(0).toLowerCase() + s.slice(1)

// --- the row of large counts --------------------------------------------------------------------------------------

export interface StoryStat {
  key: string
  value: number
  label: string
}

/**
 * Real whole-scope counts from the endpoints' own totals. A count that is zero or missing is left out. Until the meetings
 * response (the lead) has loaded there is no row at all, so a later count never stands in as the lead. Under a city
 * scope a count the source cannot narrow to a city (sites) keeps its own, wider scope in its label ("data center sites in
 * Alabama") instead of passing for a city figure; `statsScopeNote` says so under the row.
 */
export function storyStats(
  data: StoryData,
  scope: StoryScope = { stateName: null, city: null },
  status?: StoryStatus,
  readMeetings?: number | null,
): StoryStat[] {
  // The lead count's own data has not loaded: no row yet. Without this the next count (agendas) briefly leads (#1705);
  // a count that loaded as zero still drops out. When the lead's request has failed there is nothing to wait for, so the
  // counts that did load are shown.
  if (data['meeting-mentions'] == null && status?.['meeting-mentions'] !== 'error') return []
  return countedStats(data, scope, readMeetings)
}

/** The counts that are above zero, with no wait for the lead: the opener's text reads from what is there. */
/** #3012: a data-center meeting count is meetings whose records mention the words, not a confirmed facility reading. */
function dataCenterMeetingsLabel(): string {
  return 'meetings whose records mention data centers'
}

function dataCenterMeetingsHeadline(meetings: number, place: string | null): string {
  return `${place ?? 'America'} has ${plural(meetings, 'meeting')} whose records mention data centers.`
}

function countedStats(data: StoryData, scope: StoryScope, readMeetings?: number | null): StoryStat[] {
  const mentions = data['meeting-mentions'] as DataCenterMeetingMentionsResponse | null | undefined
  const agendas = data['agenda-items'] as DataCenterAgendaItemsResponse | null | undefined
  const sites = data.sites as DataCenterSitesResponse | null | undefined
  const claims = data['job-claims'] as JobClaimsResponse | null | undefined
  const projects = data.projects as DataCenterProjectsResponse | null | undefined
  const k = sites?.counts
  const sitesOnRecord = siteTotal(k)
  // Counts from meeting recordings and transcripts lead; counts from other sources follow with their source named.
  const all: StoryStat[] = [
    // #2077, #5136: the lead count is the meetings the map and the headline count; the passages come from those same meetings.
    { key: 'meetings', value: readMeetings ?? mentions?.counts?.meetings ?? 0, label: dataCenterMeetingsLabel() },
    { key: 'passages', value: mentions?.counts?.passages ?? 0, label: readMeetings != null && mentions?.counts?.meetings != null ? `meeting passages quoted, from ${fmt(mentions.counts.meetings)} meetings whose records mention data centers` : 'meeting passages quoted' },
    // #1292: the list's own total when served (it counts undated agendas too), so the tile and its list agree.
    { key: 'agendas', value: agendas?.total ?? (agendas?.counts ? agendas.counts.upcoming + agendas.counts.past : 0), label: 'meeting agendas that name a data center' },
    { key: 'claims', value: claims?.total ?? (claims?.totals?.construction ?? 0) + (claims?.totals?.operations ?? 0), label: 'jobs claims made in meetings' },
    { key: 'sites', value: sitesOnRecord, label: `data center sites on record${scope.city && scope.stateName ? ` in ${scope.stateName}` : ''}${k?.cancelled ? ', cancelled ones included' : ''}, from ${siteSourcesText(sites?.items, sitesOnRecord) ?? 'Epoch AI'}` },
    { key: 'projects', value: projects?.total ?? 0, label: 'data center projects on record, from announcements and Epoch AI' },
  ]
  return all.filter((s) => s.value > 0)
}

/**
 * The topic whose meetings the Overview's meetings tile opens (#1292), or null when the tile stays plain. The list
 * (`/api/topics/{topic}/counted-meetings`) adds up to the caption facts' `meetings` only when the API says so
 * (`meetings_listed`: the nation's or a state's topic_meeting_year count). Never under a city, and not before the
 * caption facts load (the tile then shows the older mention count).
 */
export function meetingsDrillTopic(
  topic: string,
  caption: { meetings?: number | null; meetings_listed?: boolean | null } | null | undefined,
  city: string | null | undefined,
): string | null {
  if (!caption || caption.meetings == null || city || caption.meetings_listed !== true) return null
  return topic
}

/** The scope a count's list is for: sites are listed by state, so under a city their list (and label) is the state's (#1292). */
export function recordDrillScope(kind: 'passages' | 'agendas' | 'claims' | 'sites' | 'projects', scope: StoryScope): { drill: { stateCode?: string; city: string | null }; label: string } {
  if (kind === 'sites') {
    // The list is always fetched without the city, so the label never names one.
    return { drill: { stateCode: scope.stateCode, city: null }, label: scope.stateName ?? 'National' }
  }
  return { drill: { stateCode: scope.stateCode, city: scope.city }, label: storyScopeLabel(scope) }
}

/** The note under a row of counts: which place they are for, and which of them are wider than that. */
export function statsScopeNote(stats: StoryStat[], scope: StoryScope, readMeetings?: number | null): string {
  const label = scope.stateName ? storyScopeLabel(scope) : 'the whole country'
  // #2077: the lead count is the map's meetings; the others each name their own source in their label.
  const lead = readMeetings != null && stats.some((s) => s.key === 'meetings') ? " The first count is meetings whose records mention data centers. A meeting counts when its records mention data centers, including a city's own server room or a software contract." : ''
  if (scope.city && scope.stateName && stats.some((s) => s.key === 'sites')) {
    return `Counts for ${label}, except sites: those are listed by state, so that count is for ${scope.stateName}.${lead}`
  }
  return `Counts for ${label}.${lead}`
}

// --- headline and context per screen ------------------------------------------------------------------------------

export interface ScreenText {
  headline: string
  /** One line of context, ending in a question when the next screen answers it. */
  context: string
  /** Nothing in scope for this screen: the screen offers to broaden. */
  empty: boolean
  /** The data could not be loaded (not the same as empty). */
  failed: boolean
  /** The headline is only a place holder while the counts load (#2125): drawn as a skeleton of the final size, not as words. */
  loading?: boolean
}

const noData = (scope: StoryScope): ScreenText => ({
  headline: scope.stateName ? 'No data available for this place.' : 'No data available.',
  context: scope.stateName
    ? `Nothing is on record here for ${storyScopeLabel(scope)}. Try a wider place.`
    : 'Nothing is on record here yet.',
  empty: true,
  failed: false,
})

// --- who spoke up (#930) ---------------------------------------------------------------------------------------------

/** One of the five figures that lead the hub and the "Who spoke up" screen. `value` null reads "not recorded", with `reason`. */
export interface PositionFigure {
  key: 'for' | 'against' | 'question' | 'votes_for' | 'votes_against'
  label: string
  value: number | null
  reason: string | null
}

export const VOTES_NOT_RECORDED = 'Votes were not recorded for these decisions.'
export const SPEAKERS_NOT_RECORDED = 'No public comment on a data center item is on record for these meetings.'
/** Meetings were reviewed and none had a speaker on a data center item (#1059): the count is a real 0, said plainly. */
export function speakersNoneFound(reviewed: number, scope?: StoryScope | null): string {
  const place = scope?.stateName ? ` in ${storyScopeLabel(scope)}` : ''
  // What was reviewed first, then what was missing (#1774): never "None of the 1 ...".
  return `The ${fmt(reviewed)} ${reviewed === 1 ? 'meeting' : 'meetings'} reviewed${place} had no public speaker on a data center item.`
}
/** The one quiet line the hub and the story show while the table behind these figures is not in the database. */
export const POSITIONS_NOT_LOADED = 'Who spoke for and against is not loaded yet.'

/** The table is in the database and answered (it may still hold nothing for the place). */
export function positionsLoaded(res: DataCenterPositionsResponse | null | undefined): res is DataCenterPositionsResponse {
  return Boolean(res && res.available === true && res.totals)
}

/**
 * The five figures, or null when the table is not loaded. Speakers are 0 when meetings were reviewed and none had a speaker
 * on a data center item (said so in the reason, #1059), and null ("not recorded") only when no meeting in scope was
 * reviewed. Votes are null when no decision recorded a tally. A real 0 beside real counts stays 0.
 */
/** Reviewed meetings with no counted speaker while our captions hold public comments (#1290): people spoke, sides unknown. */
export function speakerSidesNotRecorded(comments: number): string {
  return `${plural(comments, 'public comment')} ${comments === 1 ? 'is' : 'are'} on record in our meeting records here, but no speaker’s side is recorded yet.`
}

export function positionFigures(
  res: DataCenterPositionsResponse | null | undefined,
  scope?: StoryScope | null,
  /** #1290, #2980: public comments in our meeting records in scope (YouTube captions and Open Publica); with some and no counted speaker, the speaker figures are a dash. */
  captionComments?: number | null,
): PositionFigure[] | null {
  if (!positionsLoaded(res)) return null
  const t = res.totals
  const c = speakerCounts(res)
  const tallies = t.decisions_with_tally ?? 0
  const reviewed = t.meetings_reviewed ?? 0
  const vote = (v: number | null) => (tallies > 0 && v != null ? v : null)
  // Reviewed meetings with no speaker found are a real 0 (#1059); "not recorded" only when nothing was reviewed.
  // 0 only when nobody spoke (#1290): comments in our meeting records mean people did, with no side recorded yet: a dash.
  const spokeUncounted = !c && reviewed > 0 && (captionComments ?? 0) > 0
  const sp = (v: number | undefined) => (c ? (v ?? 0) : reviewed > 0 && !spokeUncounted ? 0 : null)
  const spReason = c
    ? null
    : spokeUncounted
      ? speakerSidesNotRecorded(captionComments!)
      : reviewed > 0
        ? speakersNoneFound(reviewed, scope)
        : SPEAKERS_NOT_RECORDED
  const voReason = tallies > 0 ? null : VOTES_NOT_RECORDED
  return [
    { key: 'for', label: 'spoke for', value: sp(c?.for), reason: spReason },
    { key: 'against', label: 'spoke against', value: sp(c?.against), reason: spReason },
    { key: 'question', label: 'asked a question', value: sp(c?.question), reason: spReason },
    { key: 'votes_for', label: 'votes for', value: vote(t.votes_for), reason: voReason },
    { key: 'votes_against', label: 'votes against', value: vote(t.votes_against), reason: voReason },
  ]
}

/** A figure as it reads: the count, or "—" when it is not available yet (never a made-up 0, #1289). */
export function figureDisplay(v: number | null | undefined): string {
  return v == null ? '—' : fmt(v)
}

/**
 * The line under the figures: what they count, where, and how many meetings and decisions they come from. With nobody
 * speaking it says so (#1289): never "From 1 meeting", which counted the meeting with the vote and read as if someone spoke.
 */
export function positionsCaption(
  res: DataCenterPositionsResponse | null | undefined,
  scope: StoryScope,
  captionComments?: number | null,
): string | null {
  if (!positionsLoaded(res)) return null
  const t = res.totals
  const label = scope.stateName ? storyScopeLabel(scope) : null
  const place = label ? `in ${label}` : 'across the country'
  const tallies = t.decisions_with_tally ?? 0
  const reviewed = t.meetings_reviewed ?? 0
  if (!speakerCounts(res)) {
    const votes = tallies > 0 ? ` Votes from ${plural(tallies, 'decision')} with a recorded vote.` : ''
    if (reviewed > 0 && (captionComments ?? 0) > 0) {
      return `No speaker’s side is recorded in the ${plural(reviewed, 'meeting')} reviewed ${place}.${votes}`
    }
    if (reviewed > 0) return `No public speakers in the ${plural(reviewed, 'meeting')} reviewed ${place}.${votes}`
    return `Public speakers are not available yet for ${label ?? 'the country'}: no meeting here has been reviewed.${votes}`
  }
  const from: string[] = []
  if ((t.meetings ?? 0) > 0) from.push(plural(t.meetings!, 'meeting'))
  if (tallies > 0) from.push(`${plural(tallies, 'decision')} with a recorded vote`)
  return `Speakers at local meetings ${place} where a data center item was discussed.${from.length ? ` From ${from.join(' and ')}.` : ''}`
}

/**
 * "Of 6 people who spoke on a data center item at local meetings in Texas, 2 spoke for it and 1 against." (#1134): zero sides
 * are left out and the larger side leads; with no one for or against, it says only how many spoke.
 */
export function speakersHeadline(c: { for: number; against: number; total: number }, place: string | null): string {
  const sides = [
    { n: c.for, side: 'for' },
    { n: c.against, side: 'against' },
  ]
    .filter((x) => x.n > 0)
    .sort((a, b) => b.n - a.n)
  const lead = `${plural(c.total, 'person', 'people')} who spoke on a data center item at local meetings ${where(place)}`
  if (sides.length === 0) return `${lead.charAt(0).toUpperCase()}${lead.slice(1)}.`.replace(' who spoke on', ' spoke on')
  const clauses = joinClauses(sides.map((x, i) => (i === 0 ? `${fmt(x.n)} spoke ${x.side} it` : `${fmt(x.n)} ${x.side}`)))
  return `Of ${lead}, ${clauses}.`
}

function positionsText(res: DataCenterPositionsResponse, scope: StoryScope): ScreenText {
  const title = `${PLAIN_NAMES.comments} about data centers`
  if (!positionsLoaded(res)) return { headline: title, context: POSITIONS_NOT_LOADED, empty: false, failed: false }
  const c = speakerCounts(res)
  const t = res.totals
  const place = placeFor('positions', scope)
  const tallies = t.decisions_with_tally ?? 0
  // No zero clause in a title (#1134): "Votes cast: 5 for, in 1 decision.", never "and 0 against".
  const voteSides =
    tallies > 0 && t.votes_for != null && t.votes_against != null
      ? countClauses([
          { n: t.votes_for, text: (n) => `${fmt(n)} for` },
          { n: t.votes_against, text: (n) => `${fmt(n)} against` },
        ])
      : ''
  const votes = voteSides ? `Votes cast: ${voteSides}, in ${plural(tallies, 'decision')}.` : null
  if (!c) {
    if (!votes) {
      return noData(scope)
    }
    // Votes only: the figures beside the headline say why the speaker counts are not recorded.
    return { headline: `${votes.replace(/\.$/, '')} ${where(place)}.`, context: 'How often does it come up?', empty: false, failed: false }
  }
  const headline = speakersHeadline(c, place)
  // Questions and no-side speakers go in the context line, only when there are any (#1134).
  const others = countClauses([
    { n: c.question, text: (n) => `${fmt(n)} asked a question` },
    { n: c.neutral, text: (n) => `${fmt(n)} took no side` },
  ])
  const rest = others ? `${others.charAt(0).toUpperCase()}${others.slice(1)}. ` : ''
  // Caption clear_for / clear_against is a keyword cue, not the paid stance pass (#1500).
  const shapeNote =
    res.speaker_source === 'caption_shape' || res.speaker_source === 'mixed'
      ? 'Counts use caption wording cues where analysed speakers are not loaded yet. '
      : ''
  // With no recorded tally the figures say so once ("not recorded", with the reason); the line here does not repeat it.
  return { headline, context: `${rest}${shapeNote}${votes ? `${votes} ` : ''}How often does it come up?`, empty: false, failed: false }
}

/**
 * The Sites headline when no site is listed as operating (#1774): what there is first, then what is missing, right for one
 * site and for many, with no count of 0 ("0 are planned") and never "None of the 1 ...". `pipeline` is planned plus under
 * construction; `place` null is the nation.
 */
export function sitesNoneOperatingHeadline(total: number, pipeline: number, place: string | null): string {
  if (total === 1) {
    return pipeline > 0
      ? `The 1 data center site ${where(place)} is planned or under construction, not operating yet.`
      : `The 1 data center site ${where(place)} is not listed as operating, planned or under construction.`
  }
  // A headline never starts with a figure: the place comes first.
  const sites = `${place ? `In ${place}` : 'Nationally'}, ${plural(total, 'data center site')} are listed`
  return pipeline > 0
    ? `${sites}: none as operating yet, ${fmt(pipeline)} as planned or under construction.`
    : `${sites}: none as operating, planned or under construction.`
}

function sitesText(res: DataCenterSitesResponse, scope: StoryScope): ScreenText | null {
  const k = res.counts
  if (!k) return null
  const onRecord = siteTotal(k)
  if (onRecord <= 0) return null
  // The same count as the National tile and the home card (#5250): cancelled and dropped sites go in the line below, not
  // in the sentence. Where those are all there is, the sentence counts them.
  const total = activeSiteCount(res) || onRecord
  const place = placeFor('sites', scope)
  const pipeline = k.planned + k.under_construction
  const headline =
    k.operating === 0
      ? sitesNoneOperatingHeadline(total, pipeline, place)
      : `Of ${plural(total, 'data center site')} ${where(place)}, ${fmt(k.operating)} ${k.operating === 1 ? 'is' : 'are'} operating, and ${fmt(pipeline)} more ${pipeline === 1 ? 'is' : 'are'} planned or under construction.`
  const rest: string[] = []
  if ((k.cancelled ?? 0) > 0) rest.push(`${fmt(k.cancelled ?? 0)} cancelled, per the source`)
  if (k.no_longer_listed > 0) rest.push(`${fmt(k.no_longer_listed)} no longer listed`)
  if (k.status_not_published > 0) rest.push(`${fmt(k.status_not_published)} with no published status`)
  const lead = rest.length ? `Also on record: ${rest.join(' and ')}. ` : ''
  const byState = scope.city ? `Sites are listed by state, so this is ${scope.stateName}. ` : ''
  return { headline, context: `${lead}${byState}What is proposed?`, empty: false, failed: false }
}

function projectsText(res: DataCenterProjectsResponse, scope: StoryScope): ScreenText | null {
  const items = res.items ?? []
  if (items.length === 0) return null
  const place = placeFor('projects', scope)
  const total = Math.max(res.total ?? 0, items.length)
  const t = tally(items, (p) => statusLabel(p.status))
  const phrase = (k: string) => (k === 'Status not published' ? 'with no published status' : `listed as ${lower(k)}`)
  const top = t[0]!
  const second = t[1]
  const complete = total <= items.length
  const headline = complete
    ? `Of ${plural(total, 'data center project')} on record ${where(place)}, ${fmt(top.count)} ${top.count === 1 ? 'is' : 'are'} ${phrase(top.key)}${second ? ` and ${fmt(second.count)} ${phrase(second.key)}` : ''}.`
    : `Of ${plural(total, 'data center project')} on record ${where(place)}, ${fmt(items.length)} ${items.length === 1 ? 'is' : 'are'} listed here, and ${fmt(top.count)} of those ${top.count === 1 ? 'is' : 'are'} ${phrase(top.key)}.`
  return {
    headline,
    context: `${complete ? '' : `The figure shows the ${fmt(items.length)} listed. `}What gets promised in meetings?`,
    empty: false,
    failed: false,
  }
}

/** No claims on record: the screen leads with actual payroll jobs (BLS QCEW, #1019) when they are published. */
function payrollText(res: JobClaimsResponse, scope: StoryScope): ScreenText | null {
  const rows = res.employment ?? []
  const own = rows.find((r) => r.area_level === 'state') ?? rows.find((r) => r.area_level === 'national')
  if (!own || !own.disclosed || own.employment == null) return null
  const where = own.area_level === 'national' ? 'Across the U.S.,' : `In ${own.area_name},`
  const cityNote = scope.city && own.area_level === 'state' ? ` BLS counts by county and state, not city, so this is ${own.area_name}.` : ''
  const pct = own.employment_change_pct
  return {
    headline: `${where} ${fmt(own.employment)} people worked on payroll in the industry that includes data centers in ${own.year}.`,
    context: `${pct != null ? `That is ${pct > 0 ? 'up' : pct < 0 ? 'down' : 'unchanged'}${pct ? ` ${Math.abs(pct)}%` : ''} from the year before. ` : ''}No jobs promises are on record in meetings here yet.${cityNote} What concerns come up?`,
    empty: false,
    failed: false,
  }
}

function jobsText(res: JobClaimsResponse, scope: StoryScope): ScreenText | null {
  const c = res.totals?.construction ?? 0
  const o = res.totals?.operations ?? 0
  if (c + o <= 0) return payrollText(res, scope)
  const place = placeFor('job-claims', scope)
  // No zero clause (#1134): a side with no claims is left out of the title.
  const headline = `Meetings ${where(place)} include ${countClauses([
    { n: c, text: (n) => `${plural(n, 'claim')} about construction jobs` },
    { n: o, text: (n) => `${plural(n, 'claim')} about operations jobs` },
  ])}.`
  const gap = Math.abs(c - o)
  const lead = c > 0 && o > 0 && gap > 0 ? `${c > o ? 'Construction' : 'Operations'} claims outnumber ${c > o ? 'operations' : 'construction'} claims by ${fmt(gap)}. ` : ''
  return {
    headline,
    context: `${lead}Each one was said in a local meeting. What concerns come up?`,
    empty: false,
    failed: false,
  }
}

/** "a", "a and b", "a, b and c". */
const andList = (xs: string[]) => (xs.length <= 1 ? (xs[0] ?? '') : `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}`)

/** Concerns with mentions, one per concern (rows for the same concern are merged), most mentioned first. */
function rankedConcerns(list: Array<{ concern: string; mention_count: number; jurisdictions?: string[] | null }>) {
  const m = new Map<string, { concern: string; mention_count: number; jurisdictions: string[] }>()
  for (const c of list) {
    if (!(c.mention_count > 0)) continue
    const prev = m.get(c.concern)
    const towns = [...(prev?.jurisdictions ?? []), ...(c.jurisdictions ?? [])]
    m.set(c.concern, { concern: c.concern, mention_count: (prev?.mention_count ?? 0) + c.mention_count, jurisdictions: [...new Set(towns)].sort() })
  }
  return [...m.values()].sort((a, b) => b.mention_count - a.mention_count || a.concern.localeCompare(b.concern))
}

/** "Nationally, traffic leads, then water, then land and property." from the real national rows; null when there are none. */
export function nationalConcernNote(res: AreaConcernsResponse | null | undefined): string | null {
  const nat = rankedConcerns(res?.national ?? [])
  if (nat.length === 0) return null
  const lead = nat.filter((c) => c.mention_count === nat[0]!.mention_count)
  const rest = nat.slice(lead.length, Math.max(3, lead.length + 1)).map((c) => concernLabel(c.concern))
  const head = `Nationally, ${andList(lead.map((c) => concernLabel(c.concern)))} ${lead.length > 1 ? 'lead' : 'leads'}`
  return `${head}${rest.length ? `, then ${rest.join(', then ')}` : ''}.`
}

function concernsText(res: AreaConcernsResponse, scope: StoryScope): ScreenText | null {
  const place = placeFor('concerns', scope)
  const sorted = rankedConcerns(concernList(res, place) ?? [])
  const total = sorted.reduce((a, c) => a + c.mention_count, 0)
  if (sorted.length === 0 || total <= 0) return null
  const records = !place ? 'in meeting records nationally' : scope.city ? `in meeting records in ${place}` : `in ${place} meeting records`
  const top = sorted[0]!
  const tied = sorted.filter((c) => c.mention_count === top.mention_count)
  const pct = Math.round((100 * top.mention_count) / total)
  const name = concernLabel(top.concern)
  let headline: string
  if (sorted.length === 1) {
    // The towns are named only for a state: under a city they would repeat the place.
    const towns = scope.city ? [] : top.jurisdictions
    const shown = towns.length > 3 ? [...towns.slice(0, 3), plural(towns.length - 3, 'other place')] : towns
    headline = `${cap(name)} was the only concern raised ${records}: ${plural(top.mention_count, 'mention')}${shown.length ? `, in ${andList(shown)}` : ''}.`
  } else if (tied.length > 1) {
    headline = `${cap(andList(tied.map((c) => concernLabel(c.concern))))} are tied as the most raised concerns ${records}: ${plural(top.mention_count, 'mention')} each, of ${fmt(total)}.`
  } else {
    const second = sorted[1]!
    const next = sorted.filter((c) => c.mention_count === second.mention_count)
    headline = `${cap(name)} is raised most ${records}: ${fmt(top.mention_count)} of ${plural(total, 'mention')} (${pct}%), ahead of ${andList(next.map((c) => concernLabel(c.concern)))} with ${fmt(second.mention_count)}${next.length > 1 ? ' each' : ''}.`
  }
  const national = place ? nationalConcernNote(res) : null
  return {
    headline,
    context: `${national ? `${national} ` : ''}These count passages in meeting transcripts, not people. When does it come up?`,
    empty: false,
    failed: false,
  }
}

function meetingsText(res: DataCenterMeetingMentionsResponse, scope: StoryScope, captionMeetings?: number | null): ScreenText | null {
  const items = res.items ?? []
  const passages = res.counts?.passages ?? 0
  // #2594: the meetings the page's map, caption and the home panel's Meetings row count (the caption facts', #2077), never the
  // wider mention set (which also holds undated and unlinked recordings: Alabama 91 against 89).
  const meetings = captionMeetings ?? res.counts?.meetings ?? 0
  if (items.length === 0 && passages <= 0) return null
  const place = placeFor('meeting-mentions', scope)
  // The timeline's year (#1140): only from a complete list, so "most of them" is a real count of distinct meetings.
  const byYearMeetings = new Map<string, Set<string>>()
  if (passages > 0 && items.length >= passages) {
    for (const m of items) {
      const y = yearOf(m.meeting_date)
      if (y) byYearMeetings.set(y, (byYearMeetings.get(y) ?? new Set()).add(m.video_id))
    }
  }
  const ranked = [...byYearMeetings.entries()].sort((a, b) => b[1].size - a[1].size || b[0].localeCompare(a[0]))
  const peak = ranked[0]
  const tied = ranked.length > 1 && ranked[1]![1].size === peak![1].size
  const peakPhrase = peak && byYearMeetings.size > 1 && !tied ? (peak[1].size * 2 > meetings ? `most of them in ${peak[0]}` : `the most in ${peak[0]}`) : null
  const headline =
    meetings > 0 && passages > 0 && peakPhrase
      ? `${place ?? 'America'} has ${plural(meetings, 'meeting')} whose records mention data centers, ${peakPhrase} (${plural(passages, 'quoted passage')}).`
      : meetings > 0 && passages > 0
      ? `${place ?? 'America'} has ${plural(meetings, 'meeting')} whose records mention data centers, in ${plural(passages, 'quoted passage')}.`
      : passages > 0
        ? namesDataCenter(passages, 'passage', place, 'mention')
        : namesDataCenter(items.length, 'passage', place, 'mention')
  const years = tally(items, (m) => yearOf(m.meeting_date)).sort((a, b) => a.key.localeCompare(b.key))
  let lead = ''
  const complete = passages > 0 && items.length >= passages
  if (years.length >= 2 && complete) {
    const a = years[0]!
    const z = years[years.length - 1]!
    lead = `By year of the meeting: ${plural(a.count, 'passage')} in ${a.key}, ${plural(z.count, 'passage')} in ${z.key}. `
  }
  // A capped list (most recent 500) cannot say which year has the most: the chart states the peak from the full yearly counts.
  return { headline, context: `${lead}What is on the agenda?`, empty: false, failed: false }
}

/**
 * The Agendas headline (#1774): how many agendas name a data center, then which meetings they are for. It reads right for
 * one and for many, states no count of 0 and never starts "None of the 1 ...". `upcoming` + `past` must be more than 0;
 * `place` null is the nation.
 */
export function agendasHeadline(upcoming: number, past: number, place: string | null): string {
  const n = upcoming + past
  const names = n === 1 ? 'names' : 'name'
  // A headline never starts with a figure: the place comes first.
  const lead = `${place ? `In ${place}` : 'Nationally'}, ${plural(n, 'meeting agenda')} ${names} a data center`
  // "Past" is an agenda whose meeting date has passed; whether the meeting was held is not on record.
  if (upcoming === 0) return n === 1 ? `${lead}. Its meeting date has passed.` : `${lead}. All are for meetings whose date has passed.`
  if (past === 0) return n === 1 ? `${lead}, for an upcoming meeting.` : `${lead}, all for upcoming meetings.`
  return `${lead}: ${fmt(upcoming)} for ${upcoming === 1 ? 'an upcoming meeting' : 'upcoming meetings'}, ${fmt(past)} for ${past === 1 ? 'a past one' : 'past ones'}.`
}

function agendasText(res: DataCenterAgendaItemsResponse, scope: StoryScope): ScreenText | null {
  const u = res.counts?.upcoming ?? 0
  const p = res.counts?.past ?? 0
  if (u + p <= 0) return null
  const place = placeFor('agenda-items', scope)
  return {
    headline: agendasHeadline(u, p, place),
    context: 'Upcoming means the meeting date has not passed. What did the meetings decide?',
    empty: false,
    failed: false,
  }
}

export const DECISIONS_NOT_LOADED = 'Decisions on data center items are not loaded yet.'

/** "12 are on a data center; 2 only mention one in passing. " (#1293), from the server's whole-scope split; '' without it. */
export function decisionsRelevanceLine(res: DataCenterDecisionsResponse): string {
  const on = res.counts?.on_topic
  const off = res.counts?.in_passing
  if (on == null || off == null || on + off <= 0) return ''
  return `${fmtN(on)} ${on === 1 ? 'is' : 'are'} on a data center${off > 0 ? `; ${fmtN(off)} only ${off === 1 ? 'mentions' : 'mention'} one in passing` : ''}. `
}

function decisionsText(res: DataCenterDecisionsResponse, scope: StoryScope): ScreenText | null {
  const c = res.counts?.contested ?? 0
  const u = res.counts?.uncontested ?? 0
  if (c + u <= 0) return null
  return {
    headline: decisionsSentence(c, u, placeFor('decisions', scope)),
    context: `${decisionsRelevanceLine(res)}Without debate means on the consent agenda or by a routine vote, and includes items that were tabled or denied. What about meetings the companies host?`,
    empty: false,
    failed: false,
  }
}

function gatheringsText(res: CommunityEventsResponse, scope: StoryScope): ScreenText | null {
  const items = res.items ?? []
  if (items.length === 0) return null
  const place = placeFor('community-events', scope)
  const kinds = tally(items, (e) => e.event_kind)
  const phrase = (k: { key: string; count: number }) => {
    const label = lower(communityEventKindLabel(k.key))
    return `${fmt(k.count)} ${k.count === 1 ? label : `${label}s`}`
  }
  const shown = kinds.slice(0, 2)
  const other = kinds.slice(2).reduce((a, k) => a + k.count, 0)
  const atLeast = items.length >= DOT_CAP ? 'at least ' : ''
  const parts = shown.map(phrase)
  const named = other > 0 ? `${parts.join(', ')} and ${fmt(other)} of other kinds` : parts.length === 2 ? `${parts[0]} and ${parts[1]}` : parts[0]!
  const headline = `${place ? `In ${place}` : 'Nationally'}, ${atLeast}${plural(items.length, 'company-hosted data center meeting')} ${items.length === 1 ? 'is' : 'are'} listed: ${named}.`
  return {
    headline,
    context: 'Listed in news and company announcements. That is the record. Where do you stand now?',
    empty: false,
    failed: false,
  }
}

/** The share of speakers one side needs before the overview says which way the place's speakers went (#1115). */
export const OVERVIEW_LEAN_SHARE = 2 / 3

/**
 * The overview headline for a place from its speaker counts (#1115), or null when fewer speakers are on record than the
 * national conclusion needs (`minSpeakers`). Counts are the scope's whole positions totals: speakers for, against, asking a
 * question and taking no side. A side with at least two thirds of them leads; otherwise the place was split. These are
 * counts of speakers at meetings, not a survey, and the sentence says only that.
 */
export function overviewLean(res: DataCenterPositionsResponse | null | undefined, place: string): string | null {
  const c = speakerCounts(res)
  const min = STORIES['data-centers']!.speakerBasis!.minSpeakers
  if (!c || c.total < min) return null
  // #1289: a lean opposite the recorded votes is not stated as a lean.
  const t = res?.available ? res.totals : null
  const tallies = t?.decisions_with_tally ?? 0
  const vf = t?.votes_for ?? 0
  const va = t?.votes_against ?? 0
  const votes = tallies > 0 && vf !== va ? (vf > va ? 'for' : 'against') : null
  const lean = c.against / c.total >= OVERVIEW_LEAN_SHARE ? 'against' : c.for / c.total >= OVERVIEW_LEAN_SHARE ? 'for' : null
  if (lean && votes && lean !== votes) {
    // Ballots, so "votes cast" (#1705); a side with none is left out (no zero is stated).
    const cast = [vf > 0 ? `${fmt(vf)} for` : '', va > 0 ? `${fmt(va)} against` : ''].filter(Boolean).join(' and ')
    return `In ${place}, ${fmt(c[lean])} of ${plural(c.total, 'speaker')} spoke ${lean} data centers, while officials' votes cast were ${cast}.`
  }
  if (c.against / c.total >= OVERVIEW_LEAN_SHARE) {
    return `In ${place}, ${fmt(c.against)} of ${plural(c.total, 'speaker')} spoke against data centers.`
  }
  if (c.for / c.total >= OVERVIEW_LEAN_SHARE) {
    return `In ${place}, ${fmt(c.for)} of ${plural(c.total, 'speaker')} spoke for data centers.`
  }
  // A split needs speakers on both sides; never "0 spoke for" (#1134).
  if (c.for <= 0 || c.against <= 0) return null
  return `In ${place}, ${fmt(c.for)} speakers spoke for and ${fmt(c.against)} against data centers.`
}

const normTitle = (t: string) => t.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim()

/**
 * A screen headline that is not the page's title (#1222): the first candidate that differs from `title` (ignoring case and
 * punctuation), or null. The story header states the title; the Overview (and a topic story's) leads with its own line.
 */
export function distinctHeadline(title: string | null | undefined, ...candidates: (string | null | undefined)[]): string | null {
  const t = title ? normTitle(title) : ''
  for (const c of candidates) if (c && normTitle(c) !== t) return c
  return null
}

function overviewText(data: StoryData, scope: StoryScope, caption?: ScreenCaption | null): ScreenText {
  const stats = countedStats(data, { stateName: null, city: null }, caption?.meetings)
  const place = scope.stateName ? storyScopeLabel(scope) : null
  const byKey = new Map(stats.map((s) => [s.key, s.value]))
  const context = 'First, where are they?'
  // #2077: the meetings the headline counts are the ones the map counts (the caption facts' count), never the wider mention set.
  // A caption that carries the count but has none (the facts failed): the wider set's count is not offered in its place.
  const meetings = caption && 'meetings' in caption && caption.meetings == null ? undefined : byKey.get('meetings')
  const passages = byKey.get('passages')
  const agendas = byKey.get('agendas')
  // The opener's headline is always a claim from meeting records; sites and projects never lead it.
  // At a state or city scope with enough speakers on record, the headline says which way they spoke (#1115) and the meeting
  // count becomes the context line. Below the national conclusion's minimum the neutral count stays: nothing is overstated.
  // The title is said once (#1222, owner 2026-11-26): the header states the caption; the Overview never repeats it. With a
  // conclusion caption it leads with its own count of the record instead (and never a different, stronger speaker claim).
  if (caption && caption.kind !== 'question' && caption.text) {
    const lead = distinctHeadline(
      caption.text,
      meetings ? dataCenterMeetingsHeadline(meetings, place) : null,
      passages ? namesDataCenter(passages, 'passage', place, 'mention') : null,
      agendas ? namesDataCenter(agendas, 'agenda', place, 'name') : null,
    )
    if (lead) return { headline: lead, context, empty: false, failed: false }
  }
  const lean = place ? overviewLean(data.positions as DataCenterPositionsResponse | null | undefined, place) : null
  if (lean) {
    return {
      headline: lean,
      context: meetings ? `${scope.stateName ? storyScopeLabel(scope) : 'America'} has ${plural(meetings, 'meeting')} whose records mention data centers. ${context}` : context,
      empty: false,
      failed: false,
    }
  }
  if (meetings) return { headline: dataCenterMeetingsHeadline(meetings, place), context, empty: false, failed: false }
  if (passages) return { headline: namesDataCenter(passages, 'passage', place, 'mention'), context, empty: false, failed: false }
  if (agendas) return { headline: namesDataCenter(agendas, 'agenda', place, 'name'), context, empty: false, failed: false }
  if (stats.length === 0) return noData(scope)
  return {
    headline: scope.stateName ? 'No meeting records are available for this place.' : 'No meeting records are available.',
    context: 'These counts come from other sources. Try a wider place for meeting records.',
    empty: Boolean(scope.stateName),
    failed: false,
  }
}

/** What "Pause for now" means, in one line under the answers. */
export const PAUSE_NOTE = 'A pause is a moratorium: no new approvals until the rules are settled.'

/** Headline and context for one screen. Loading and failed screens get a neutral description, never a number. */
/** The caption's kind and its plain sentence, for the Overview (#1134); from pickCaption + captionText. */
export interface ScreenCaption {
  kind: string
  text: string
  /**
   * #2077: the meetings the page's map and caption count (the caption facts' `meetings`). The Overview's headline and its
   * lead count read this, so they equal the map title; the wider mention set is only named in the counts that use it.
   */
  meetings?: number | null
  /** The caption facts are still on their way: the Overview holds its place text rather than show the wider set's count. */
  loading?: boolean
}

/**
 * A screen's supporting line without the next screen's question (#1290, owner screenshot 27 Nov 2026: "… 159 passages in
 * 2026. What is on the agenda?"): the line says what this screen shows; Next leads on. The closing screen keeps its question
 * (it is the screen's own).
 */
export function dropNextQuestion(context: string): string {
  return context.replace(/\s*[^.?!]*\?$/, '').trim()
}

export function screenText(
  screen: StoryScreen,
  data: StoryData,
  status: StoryStatus,
  scope: StoryScope,
  question?: Pick<StanceQuestion, 'text' | 'place_text'> | null,
  caption?: ScreenCaption | null,
): ScreenText {
  const t = screenTextRaw(screen, data, status, scope, question, caption)
  return screen.kind === 'chart' || screen.kind === 'overview' ? { ...t, context: dropNextQuestion(t.context) } : t
}

function screenTextRaw(
  screen: StoryScreen,
  data: StoryData,
  status: StoryStatus,
  scope: StoryScope,
  question?: Pick<StanceQuestion, 'text' | 'place_text'> | null,
  /** The page's caption (utils/storyCaption, #1125): the Overview states it when it is a conclusion (#1134). */
  caption?: ScreenCaption | null,
): ScreenText {
  // The three screens around the record carry the story's question, worded for the place in scope.
  if (screen.kind === 'question') {
    return { headline: question ? questionText(question, scope) : 'The question', context: PAUSE_NOTE, empty: false, failed: false }
  }
  if (screen.kind === 'verdict') {
    return {
      headline: "You've seen the record. Where do you stand now?",
      context: question ? questionText(question, scope) : '',
      empty: false,
      failed: false,
    }
  }
  if (screen.kind === 'outcomes') {
    return { headline: 'What happened after data centers came up', context: '', empty: false, failed: false }
  }
  if (screen.kind === 'nonprofits') {
    // The page words this screen from its own query (utils/topicOrganizations.nonprofitsHeadline); this is the fallback.
    return { headline: "Who's working on data centers", context: '', empty: false, failed: false }
  }
  if (screen.kind === 'timeline') {
    // The page words this screen from its own query (utils/siteTimeline.timelineHeadline); this is the fallback.
    return { headline: 'Data center sites over time', context: '', empty: false, failed: false }
  }
  if (screen.kind === 'next-steps') {
    return { headline: 'What you can do next', context: '', empty: false, failed: false }
  }
  if (screen.kind === 'upcoming') {
    // The page words this screen from its own query (utils/topicUpcoming.upcomingHeadline); this is the fallback.
    return { headline: "What's coming up on data centers", context: '', empty: false, failed: false }
  }
  if (screen.kind === 'overview') {
    // The meeting counts are what the headline is built from (#1708). Until they are in the place is loading, and a state's
    // view says which place; if they could not be loaded that is a failure. Only a loaded place can have "no records".
    const phase = placePhase({ settling: false, meetings: caption?.loading ? 'loading' : status['meeting-mentions'] })
    if (phase === 'pending') {
      return scope.stateName
        ? placeLoadingText(storyScopeLabel(scope))
        : { headline: 'Data centers in the public record', context: 'Loading the records…', empty: false, failed: false, loading: true }
    }
    if (phase === 'failed') {
      return { headline: 'Data centers in the public record', context: 'The records could not be loaded right now.', empty: false, failed: true }
    }
    return overviewText(data, scope, caption)
  }
  const key = screen.chart!
  const st = status[key] ?? 'loading'
  const neutral = chartTitle(key)
  if (st === 'loading') return { headline: neutral, context: loadingText('this part of the data'), empty: false, failed: false }
  // The table behind "Who spoke up" may not be in the database yet: that is a quiet line, not an error.
  if (key === 'positions' && (st === 'error' || !positionsLoaded(data[key] as DataCenterPositionsResponse | null | undefined))) {
    return { headline: `${PLAIN_NAMES.comments} about data centers`, context: POSITIONS_NOT_LOADED, empty: false, failed: false }
  }
  // Same for the decisions table (#933): not loaded is not "no data here", and broadening can't help.
  if (key === 'decisions' && st === 'ready' && (data[key] as DataCenterDecisionsResponse | null | undefined)?.available === false) {
    return { headline: 'Decisions on data center items', context: DECISIONS_NOT_LOADED, empty: false, failed: false }
  }
  if (st === 'error') return { headline: neutral, context: 'This part of the data could not be loaded right now.', empty: false, failed: true }
  const d = data[key]
  if (!d) return noData(scope)
  let out: ScreenText | null = null
  switch (key) {
    case 'positions':
      return positionsText(d as DataCenterPositionsResponse, scope)
    case 'sites':
      out = sitesText(d as DataCenterSitesResponse, scope)
      break
    case 'projects':
      out = projectsText(d as DataCenterProjectsResponse, scope)
      break
    case 'job-claims':
      out = jobsText(d as JobClaimsResponse, scope)
      break
    case 'concerns':
      out = concernsText(d as AreaConcernsResponse, scope)
      break
    case 'meeting-mentions':
      out = meetingsText(d as DataCenterMeetingMentionsResponse, scope, caption?.meetings)
      break
    case 'agenda-items':
      out = agendasText(d as DataCenterAgendaItemsResponse, scope)
      break
    case 'decisions':
      out = decisionsText(d as DataCenterDecisionsResponse, scope)
      break
    case 'community-events':
      out = gatheringsText(d as CommunityEventsResponse, scope)
      break
  }
  return out ?? noData(scope)
}

/** The accessible name of a progress stop: the screen's headline when the data gives one, otherwise its eyebrow word. */
export function stopLabel(screen: StoryScreen, text: ScreenText): string {
  return text.empty || text.failed ? screen.eyebrow : text.headline
}

// --- links the story offers -------------------------------------------------------------------------------------------

/** "?state=AL&city=Tuscaloosa" (or an empty string): the scope carried to every link. */
export function scopeQuery(scope: Pick<StoryScope, 'stateCode' | 'city' | 'countyGeoid'>): string {
  const q = new URLSearchParams()
  if (scope.stateCode) q.set('state', scope.stateCode)
  if (scope.stateCode && scope.countyGeoid) q.set('county', scope.countyGeoid)
  else if (scope.stateCode && scope.city) q.set('city', scope.city)
  const s = q.toString()
  return s ? `?${s}` : ''
}

