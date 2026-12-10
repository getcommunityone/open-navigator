/**
 * #3006, #3025: a topic's state map drawn from the unit readings (`GET /api/data-centers/unit-readings`, and
 * `GET /api/topics/{slug}/unit-readings` for every other topic). The readings give two separate counts per government:
 * meetings where the topic came up, and public comments about it. The words name data centers unless a topic's own words
 * are passed (`unitReadingTopics.ts`). These helpers
 * turn them into the map's place rows and into the plain lines under the map. Pure, so the words are held by tests.
 */
import type { DataCenterUnitReadingsResponse, UnitReadingCounts, UnitReadingPlace } from '../../api/dataCenters'
import { DATA_CENTERS_UNIT_WORDS, type UnitReadingTopicWords } from './unitReadingTopics'

const fmt = (n: number) => n.toLocaleString('en-US')
const count = (n: number | null | undefined) => Math.max(0, n ?? 0)
const things = (n: number, one: string, many: string) => `${fmt(n)} ${n === 1 ? one : many}`

/** A unit-reading place as the county map's place row: meetings shade the county, public comments colour it. */
export interface UnitReadingPlaceRow {
  jurisdiction_id: string
  jurisdiction_name: string | null
  jurisdiction_type: string | null
  geoid: string | null
  county_geoid: string | null
  latitude: number | null
  longitude: number | null
  /** Meetings where data centers came up. */
  meetings: number
  /** Public comments, by group. `comments_unclear` has no colour: it is said in the line under the map. */
  speakers_for: number
  speakers_against: number
  speakers_question: number
  speakers_neutral: number
  lean_meetings: number
  silent_meetings: number
  public_against_meetings: number
  disagreement_meetings: number
  publishable: null
}

/** True when the response can draw a map: available, with at least one place where data centers came up. */
export function hasUnitReadings(data: DataCenterUnitReadingsResponse | null | undefined): data is DataCenterUnitReadingsResponse {
  return Boolean(data?.available && data.by_place.length > 0)
}

/** The map's place rows, or null when the state has no unit readings (the map then keeps what it drew before). */
export function unitReadingPlaces(data: DataCenterUnitReadingsResponse | null | undefined): UnitReadingPlaceRow[] | null {
  if (!hasUnitReadings(data)) return null
  return data.by_place.map((p: UnitReadingPlace) => ({
    jurisdiction_id: p.jurisdiction_id,
    jurisdiction_name: p.jurisdiction_name ?? null,
    jurisdiction_type: p.jurisdiction_type ?? null,
    geoid: p.geoid ?? null,
    county_geoid: p.county_geoid ?? null,
    latitude: p.latitude ?? null,
    longitude: p.longitude ?? null,
    meetings: count(p.discussion_meetings),
    speakers_for: count(p.comments_for),
    speakers_against: count(p.comments_against),
    speakers_question: count(p.comments_question),
    speakers_neutral: count(p.comments_neutral),
    lean_meetings: 0,
    silent_meetings: 0,
    public_against_meetings: 0,
    disagreement_meetings: 0,
    publishable: null,
  }))
}

/** Meetings where data centers came up that match no county: said under the map, shaded nowhere. */
export function unplacedDiscussionMeetings(data: DataCenterUnitReadingsResponse | null | undefined): number {
  return count(data?.unplaced?.discussion_meetings)
}

/**
 * Public comments with no clear side in the places the map draws. The map's title takes its share over the placed
 * comments, so this leaves out any comment of a meeting that matches no county (those are in `totals` only).
 */
export function placedUnclearComments(data: DataCenterUnitReadingsResponse | null | undefined): number {
  if (!hasUnitReadings(data)) return 0
  return data.by_place.reduce((sum, p) => sum + count(p.comments_unclear), 0)
}

/**
 * "46 meetings where data centers came up. 101 public comments: 72 against, 3 for, 6 asked a question, 1 raised concerns
 * or took no position, 19 with no clear side." The two counts are separate sentences and are never added. A group with
 * none is left out. "Neutral" is both of Jev's answers that are not a side: concerns only, and no position.
 */
export function unitReadingCountsLine(t: UnitReadingCounts | null | undefined, words: UnitReadingTopicWords = DATA_CENTERS_UNIT_WORDS, period: string | null = null): string | null {
  if (!t) return null
  const meetings = count(t.discussion_meetings)
  if (!meetings) return null
  // #3036: the period the counts cover ("in the past 3 months") is said with them; all time is left unsaid.
  const head = `${things(meetings, 'meeting', 'meetings')} where ${words.subject} came up${period ? ` in ${period}` : ''}.`
  const comments = count(t.public_comments)
  if (!comments) return `${head} No public comment about ${words.plural ? 'them' : 'it'} is on record.`
  const parts = [
    count(t.comments_against) ? `${fmt(count(t.comments_against))} against` : null,
    count(t.comments_for) ? `${fmt(count(t.comments_for))} for` : null,
    count(t.comments_question) ? `${fmt(count(t.comments_question))} asked a question` : null,
    count(t.comments_neutral) ? `${fmt(count(t.comments_neutral))} raised concerns or took no position` : null,
    count(t.comments_unclear) ? `${fmt(count(t.comments_unclear))} with no clear side` : null,
  ].filter(Boolean)
  return `${head} ${things(comments, 'public comment', 'public comments')}: ${parts.join(', ')}.`
}

/** Open Publica's AI summary, on a line of its own: never added to the transcript's public comments. Null with none. */
export function unitReadingSummaryLine(t: UnitReadingCounts | null | undefined): string | null {
  const n = count(t?.summary_comments)
  if (!n) return null
  const parts = [
    count(t?.summary_against) ? `${fmt(count(t?.summary_against))} against` : null,
    count(t?.summary_for) ? `${fmt(count(t?.summary_for))} for` : null,
  ].filter(Boolean)
  const sides = parts.length ? ` (${parts.join(', ')})` : ''
  return `Reported in Open Publica’s AI summary: ${things(n, 'comment', 'comments')}${sides}. These are counted separately, not added to the public comments above.`
}

/**
 * Meetings that used the words but could not be confirmed as being about data centers: left out of the count, and said so.
 * Null with none. (Meetings matching no county are said by the map's own "couldn't be placed" note.)
 */
export function unitReadingLeftOutLine(data: DataCenterUnitReadingsResponse | null | undefined, words: UnitReadingTopicWords = DATA_CENTERS_UNIT_WORDS, period: string | null = null): string | null {
  const unclear = count(data?.totals?.meetings_unclear)
  if (!unclear) return null
  return `${things(unclear, 'more meeting', 'more meetings')}${period ? ` in ${period}` : ''} used the words, but we could not confirm ${unclear === 1 ? 'it was' : 'they were'} about ${words.subject}, so ${unclear === 1 ? 'it is' : 'they are'} not counted.`
}

/** What this map does not cover, and what is left out on purpose (#3006). */
export const UNIT_READING_COVERAGE_NOTE =
  'Not covered: industrial development boards, utility boards and state bodies. School board meetings are left out on purpose.'

/** How a comment gets on this map, for a reader who doesn't know how the data is made. */
export const UNIT_READING_METHOD_NOTE =
  'A comment counts as public only where the recording shows it: the speaker introduces themselves, the chair calls them, or public comment was opened. Software then read each comment for its side. Where it was not sure, the comment is listed as having no clear side, never guessed.'
