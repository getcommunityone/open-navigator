// The v4 position readings on a topic map (#2016): one rule for what colours a state, a county or a town, and one set of
// legend entries and words, shared by the national, state and county maps so they can never disagree. Pure (no component
// imports), so the rule and the key are tested without rendering a map.

import type { LegendItem } from '../chart/ChartFrame'
import { TOPIC_SIDES, type PublishReason, TopicAreaReading, TopicPlaceCount, TopicSide, TopicStanceStateCount } from '../../api/topics'
import { HOUSE_THEME } from '../../utils/houseTheme'
import { BOX_COLORS, MEETING_GREYS } from './storyColors'

/** What fills an area: teal (for), muted red (against) or plum (talked about it, no clear public position). */
export type ReadingFill = 'for' | 'against' | 'neutral'

/** The counts one area (state, county or town) is read from; all are MEETINGS the API counted. */
export interface AreaReading {
  /** Meetings read for the side's position. */
  read: number
  for: number
  against: number
  split: number
  silent: number
  /** True only where the area meets the floor and the side was validated. */
  publishable: boolean
  publishReason?: PublishReason | null
}

export const stateReading = (s: TopicStanceStateCount): AreaReading => ({
  read: Math.max(0, s.lean_meetings),
  for: Math.max(0, s.public_for_meetings),
  against: Math.max(0, s.public_against_meetings),
  split: Math.max(0, s.no_side_meetings),
  silent: Math.max(0, s.silent_meetings ?? 0),
  publishable: s.publishable === true,
  publishReason: s.publish_reason ?? null,
})

/** The fields of a place row a v4 reading is read from (a `TopicPlaceCount`, or the county map's `PlaceCount`). */
export type PlaceReadingFields = Partial<Pick<TopicPlaceCount, 'lean_meetings' | 'speakers_for' | 'speakers_against' | 'speakers_neutral' | 'silent_meetings' | 'publishable' | 'publish_reason'>>

export const placeReading = (p: PlaceReadingFields): AreaReading => ({
  read: Math.max(0, p.lean_meetings ?? 0),
  for: Math.max(0, p.speakers_for ?? 0),
  against: Math.max(0, p.speakers_against ?? 0),
  split: Math.max(0, p.speakers_neutral ?? 0),
  silent: Math.max(0, p.silent_meetings ?? 0),
  publishable: p.publishable === true,
  publishReason: p.publish_reason ?? null,
})

export const areaReading = (a: TopicAreaReading): AreaReading => ({
  // meetings with a usable reading (enough evidence), the same count the caption and /positions use (#2016)
  read: Math.max(0, a.meetings_enough_evidence),
  for: Math.max(0, a.for_meetings),
  against: Math.max(0, a.against_meetings),
  split: Math.max(0, a.split_meetings),
  silent: Math.max(0, a.silent_meetings),
  publishable: a.publishable === true,
  publishReason: a.publish_reason ?? null,
})

/** Counts summed over several areas (a county's governments). Publishable only where every part with a reading is. */
export function sumReadings(parts: readonly AreaReading[]): AreaReading {
  const sum = (k: 'read' | 'for' | 'against' | 'split' | 'silent') => parts.reduce((n, p) => n + p[k], 0)
  const withReading = parts.filter((p) => p.read > 0)
  return {
    read: sum('read'),
    for: sum('for'),
    against: sum('against'),
    split: sum('split'),
    silent: sum('silent'),
    publishable: withReading.length > 0 && withReading.every((p) => p.publishable),
    publishReason: withReading.find((p) => !p.publishable)?.publishReason ?? null,
  }
}

/**
 * The fill of an area, or null when no meeting there has been read for positions (it then stays grey by meetings).
 * Teal or red ONLY where `publishable` AND at least POSITION_FLOOR meetings had a public position, by the side that holds
 * more than half of those; otherwise plum. Anything read but not publishable (below the floor, not validated, no summary) is plum: talked about it, no clear
 * public position, and never a side.
 */
export function readingFill(a: AreaReading | null | undefined): ReadingFill | null {
  if (!a || a.read <= 0) return null
  if (!a.publishable) return 'neutral'
  // A side needs its own evidence (#2016, 2026-12-05): at least POSITION_FLOOR meetings where the public took a position,
  // and more than half of those on that side. Alabama homelessness had 148 meetings read, 145 with no public position,
  // 2 for and 1 against: that is "talked about it", not "mostly for".
  const positioned = a.for + a.against + a.split
  if (positioned < POSITION_FLOOR) return 'neutral'
  if (a.for * 2 > positioned) return 'for'
  if (a.against * 2 > positioned) return 'against'
  return 'neutral'
}

/** Meetings with a public position an area needs before it can show a side: the same 5 as the publish floor (design 3.7). */
export const POSITION_FLOOR = 5

/** The colour of a fill (the shared `BOX_COLORS`). */
export const readingColor = (f: ReadingFill): string => BOX_COLORS[f]

/** The one set of words every map's key uses (owner, #2016). */
export const READING_WORDS = {
  against: 'The public was mostly against',
  for: 'The public was mostly for',
  neutral: 'Talked about it, no clear public position',
  unread: 'Came up, but the meetings have not been read for positions yet (darker = more meetings)',
  notChecked: 'Not checked yet: no side is shown, because this side’s readings have not been validated',
  empty: 'Didn’t come up',
} as const

/** Where a side's readings are not validated yet: its areas carry `not_validated`. */
export const anyNotChecked = (rs: ReadonlyArray<{ publishReason?: PublishReason | null }>): boolean => rs.some((r) => r.publishReason === 'not_validated')

/**
 * The key of a v4 topic map: the same entries, words and order on the national, state and county maps. Each map adds only
 * what is its own geometry (a ring for a town, a focus county) after these. `notChecked` adds the "not checked yet" entry.
 */
export function topicReadingKey(opts: { notChecked?: boolean } = {}): LegendItem[] {
  return [
    { key: 'against', label: READING_WORDS.against, color: BOX_COLORS.against },
    { key: 'for', label: READING_WORDS.for, color: BOX_COLORS.for },
    { key: 'neutral', label: READING_WORDS.neutral, color: BOX_COLORS.neutral },
    ...(opts.notChecked ? [{ key: 'not-checked', label: READING_WORDS.notChecked, color: BOX_COLORS.neutral }] : []),
    { key: 'meetings', label: READING_WORDS.unread, color: MEETING_GREYS[2], shape: 'ramp' as const, ramp: MEETING_GREYS },
    { key: 'empty', label: READING_WORDS.empty, color: HOUSE_THEME.neutral },
  ]
}

export const DEFAULT_SIDE: TopicSide = 'public'

/** The side in the URL (?side=), the public's when absent or not one of the three. */
export function parseSide(raw: string | null | undefined): TopicSide {
  return (TOPIC_SIDES as readonly string[]).includes(raw ?? '') ? (raw as TopicSide) : DEFAULT_SIDE
}

const SIDE_NOUN: Record<TopicSide, string> = { public: 'public', council: 'council', all: 'public and council' }
/** "public", "council" or "public and council": the side a reading is of, in a sentence. */
export const sideNoun = (s: TopicSide): string => SIDE_NOUN[s]
/** The label next to the title: which side the map shows. */
export const sideScopeLabel = (s: TopicSide): string =>
  s === 'public' ? 'The public’s position' : s === 'council' ? 'The council’s position' : 'The public’s or the council’s position'

const fmt = (n: number) => n.toLocaleString('en-US')
const meetingsOf = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`

/**
 * One area's reading as a sentence for a hover line, from its real counts; null when no meeting there was read.
 * "5 meetings read: the public was mostly for in 3 · mostly against in 1 · no clear position in 1". Where the area is not
 * publishable it says so, and "not checked yet" where the side's readings are not validated.
 */
export function readingLine(a: AreaReading | null | undefined, side: TopicSide): string | null {
  if (!a || a.read <= 0) return null
  if (a.publishReason === 'not_validated') {
    return `${meetingsOf(a.read)} read, but not checked yet: the ${sideNoun(side)} readings have not been validated, so no side is shown.`
  }
  const parts = [
    a.for > 0 ? `mostly for in ${fmt(a.for)}` : '',
    a.against > 0 ? `mostly against in ${fmt(a.against)}` : '',
    a.split > 0 ? `split in ${fmt(a.split)}` : '',
    a.silent > 0 ? `no one spoke to it in ${fmt(a.silent)}` : '',
  ].filter(Boolean)
  const head = `${meetingsOf(a.read)} read for the ${sideNoun(side)}’s position`
  const body = parts.length ? `: ${parts.join(' · ')}` : ''
  const tail = a.publishable ? '' : '. Too few meetings read to say which way it leaned, so no side is shown.'
  return `${head}${body}${tail || '.'}`
}
