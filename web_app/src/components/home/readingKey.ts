// The v4 position readings on a topic map (#2016): one rule for what colours a state, a county or a town, and one set of
// legend entries and words, shared by the national, state and county maps so they can never disagree. Pure (no component
// imports), so the rule and the key are tested without rendering a map.

import type { LegendItem } from '../chart/ChartFrame'
import {
  TOPIC_COMPARES,
  TOPIC_SIDES,
  type DivergenceArea,
  type PublishReason,
  type TopicAreaReading,
  type TopicCompare,
  type TopicDivergence,
  type TopicNeutral,
  type TopicPlaceCount,
  type TopicSide,
  type TopicStanceStateCount,
} from '../../api/topics'
import { HOUSE_THEME } from '../../utils/houseTheme'
import type { ColourWords } from '../../utils/allQuestionsWords'
import { BOX_COLORS, MEETING_GREYS, tint } from './storyColors'
import { splitBoxes, type StanceCounts } from '../../utils/boxSplit'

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
  /** #3747: residents who spoke for / against (the reads' `public_speakers_*`); null or absent where the response has none. */
  peopleFor?: number | null
  peopleAgainst?: number | null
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
 * Teal or red ONLY where `publishable` AND at least POSITION_FLOOR meetings had a position, by the side that holds more
 * than half of those; or, with LEAN_FLOOR to POSITION_FLOOR - 1 such meetings, where ALL of them took the same side, drawn
 * light (`readingThin`, #2070). Below the publish floor the same small-sample rule draws a side light (#2141); not validated or
 * no summary is plum: talked about it, no clear position, and never a side.
 */
export function readingFill(a: AreaReading | null | undefined): ReadingFill | null {
  if (!a || a.read <= 0) return null
  if (a.publishable && tooFewToCall(a)) return 'neutral' // #3747: 1 for and 1 against: no side, grey
  // #2141 (owner, 8 Dec 2026: "a lighter version of the color if sample size is small but color"): an area below the publish
  // floor still shows its side, light, when every meeting that took a side took the same one. Not validated stays hatched.
  if (!a.publishable) return a.publishReason === 'below_floor' ? smallSampleSide(a) : 'neutral'
  // A side needs its own evidence (#2016, 2026-12-05): at least POSITION_FLOOR meetings where the public took a position,
  // and more than half of those on that side. Alabama homelessness had 148 meetings read, 145 with no public position,
  // 2 for and 1 against: that is "talked about it", not "mostly for".
  // Since #2070 (owner, 2026-12-06) 2 to 4 such meetings all on one side show that side light (see readingThin), not plum.
  const positioned = a.for + a.against + a.split
  if (positioned < LEAN_FLOOR) return 'neutral'
  if (positioned < POSITION_FLOOR) {
    // Few meetings (#2070): a side only when every one of them took it, so 2 for and 1 against stays "talked about it".
    if (a.for === positioned) return 'for'
    if (a.against === positioned) return 'against'
    return residentsMajority(a) ?? 'neutral'
  }
  if (a.for * 2 > positioned) return 'for'
  if (a.against * 2 > positioned) return 'against'
  // #3747: meetings alone give no larger side (a meeting where both sides spoke): the residents' majority does. Only an
  // area `readingDivided` has already ruled out reaches here with a lopsided count; a tie stays plum.
  return residentsMajority(a) ?? 'neutral'
}

/** A small sample's side (#2141): the one side every meeting that took a side took, else no side. */
function smallSampleSide(a: AreaReading): ReadingFill {
  const positioned = a.for + a.against + a.split
  if (positioned < LEAN_FLOOR) return 'neutral'
  if (a.for === positioned) return 'for'
  if (a.against === positioned) return 'against'
  return 'neutral'
}

/**
 * The fill an area is DRAWN with (#2042, owner 6 Dec 2026): `readingFill`, except that while "Exclude neutral (no side)" is
 * ticked (the default, in every Compare mode) an area with readings but no clear side is null, so the map draws it in the
 * "came up" grey by its meetings instead of plum. "Not checked yet" areas keep their fill (the map hatches them, never grey).
 * Unticked (`include`), plum comes back.
 */
export function shownFill(a: AreaReading | null | undefined, neutral: TopicNeutral = DEFAULT_NEUTRAL): ReadingFill | null {
  const f = readingFill(a)
  if (f === 'neutral' && neutral === 'exclude' && a?.publishReason !== 'not_validated') return null
  return f
}

/** Meetings with a position an area needs before it shows a side in full colour: the same 5 as the publish floor (design 3.7). */
export const POSITION_FLOOR = 5

/** Meetings with a position an area needs before it shows a side at all, light below POSITION_FLOOR (#2070; 1 since #2141). */
export const LEAN_FLOOR = 1

/**
 * How far a small sample's colour is mixed toward white (#2070). #2141 (owner, 8 Dec 2026) brings the lighter colour back
 * (it was full colour since #2275): a side from fewer than POSITION_FLOOR meetings is drawn light, its count in the hover.
 */
export const LEAN_TINT = 0.55

/** True where the area shows a side from fewer than POSITION_FLOOR meetings with a position: drawn light (#2070). */
export function readingThin(a: AreaReading | null | undefined): boolean {
  const f = readingFill(a)
  return (f === 'for' || f === 'against') && (!a!.publishable || a!.for + a!.against + a!.split < POSITION_FLOOR)
}

/** The colour of a fill (the shared `BOX_COLORS`), light where the side rests on few meetings. */
export const readingColor = (f: ReadingFill, thin = false, restrict = false): string => {
  // #2134: for a restrict proposition (utils/propositionColor) "for" is drawn red and "against" teal.
  const side: ReadingFill = restrict && f !== 'neutral' ? (f === 'for' ? 'against' : 'for') : f
  return thin && f !== 'neutral' ? tint(BOX_COLORS[side], LEAN_TINT) : BOX_COLORS[side]
}

/**
 * How an area's squares divide by share (#2134, owner 2026-12-06: a state is not 100% one colour). Only a publishable area with
 * at least POSITION_FLOOR meetings that took a position splits: for / against (and split, only when neutral is counted) by
 * share, largest remainder, each side with a meeting getting a square when there are enough. Null for every other area: a thin
 * one (2 to 4 meetings) stays one light colour, a non-publishable or unread one stays as `readingFill` has it, and an area
 * with no clear side while neutral is excluded stays grey.
 */
export function readingSquareSplit(a: AreaReading | null | undefined, neutral: TopicNeutral, total: number): Record<ReadingFill, number> | null {
  if (!a || a.read <= 0 || !a.publishable || total <= 0) return null
  if (a.for + a.against + a.split < POSITION_FLOOR) return null
  const include = neutral === 'include'
  const f = readingFill(a)
  if (f == null || (!include && f === 'neutral')) return null
  const counts: StanceCounts = { speakers_for: a.for, speakers_against: a.against, speakers_question: 0, speakers_neutral: include ? a.split : 0 }
  if (counts.speakers_for + counts.speakers_against + counts.speakers_neutral <= 0) return null
  const s = splitBoxes(counts, total)
  return { for: s.for, against: s.against, neutral: s.neutral }
}

/** The counts an area's squares are banded by, or null where it is drawn in one colour (see `readingSquareSplit`). */
export function readingSquareCounts(a: AreaReading | null | undefined, neutral: TopicNeutral): StanceCounts | null {
  if (!readingSquareSplit(a, neutral, 1)) return null
  return { speakers_for: a!.for, speakers_against: a!.against, speakers_question: 0, speakers_neutral: neutral === 'include' ? a!.split : 0 }
}

/**
 * #3346 (owner: "I need the map to show disagreement"): an area where the public took both sides is drawn Divided, in the
 * plum of `BOX_COLORS.neutral` (the one third colour the palette has; the reads' maps draw no "Spoke, no side" in it).
 * Divided uses the headline's line: the smaller side, counting a meeting where both sides spoke (`split`) on both sides, is at
 * least `DISAGREEMENT_FLOOR` of the sided meetings. 14 only for and 1 only against is not divided (1 of 15); it keeps the
 * for colour, as the headline says "hardly anyone disagreed".
 */
export const DIVIDED_COLOR = BOX_COLORS.neutral
export const DIVIDED_LABEL = 'Divided'
/** #3346: under this share of the sided meetings the smaller side is "hardly anyone" (the headline's "hardly anyone disagreed"; the map's Divided is `DIVIDED_FLOOR`). */
export const DISAGREEMENT_FLOOR = 0.2
/** #3747 (owner, 2026-12-15): an area is Divided only when the smaller side is at least this share (30%) of the residents who took a side. */
export const DIVIDED_FLOOR = 0.3
/** #3747 (owner, 2026-12-15): and at least this many residents took a side; below it a 30% smaller side is too few to call (no colour). Not applied in the meetings fallback. */
export const DIVIDED_MIN_RESIDENTS = 5
/** The counts the 20% line reads: meetings, and (when the response has them) the residents who took a side. */
export interface DisagreementCounts {
  for: number
  against: number
  split: number
  peopleFor?: number | null
  peopleAgainst?: number | null
}

/**
 * #3747 (owner, 2026-12-15: "why is this divided if it is 15 against and 1 for for texas"): the ONE place the 20% line is
 * worked out, so the map, the county map, the headline, the popup, the ⓘ and the card agree. The smaller side's share of
 * the RESIDENTS who took a side (`peopleFor`, `peopleAgainst`); where both people counts are missing, or their sum is 0 (an
 * old response, or no one counted), the share of the sided MEETINGS as before (a meeting where both sides spoke counts on
 * both sides). Null where nobody took a side.
 */
export function disagreementShare(a: DisagreementCounts | null | undefined): { share: number; smaller: number; sided: number; basis: 'residents' | 'meetings' } | null {
  if (!a) return null
  const pf = a.peopleFor == null ? null : Math.max(0, a.peopleFor)
  const pa = a.peopleAgainst == null ? null : Math.max(0, a.peopleAgainst)
  if (pf != null && pa != null && pf + pa > 0) {
    const smaller = Math.min(pf, pa)
    return { share: smaller / (pf + pa), smaller, sided: pf + pa, basis: 'residents' }
  }
  const sided = a.for + a.against + a.split
  if (sided <= 0) return null
  const smaller = Math.min(a.for + a.split, a.against + a.split)
  return { share: smaller / sided, smaller, sided, basis: 'meetings' }
}

export const readingDivided = (a: DisagreementCounts | null | undefined): boolean => {
  const d = disagreementShare(a)
  return d != null && d.share >= DIVIDED_FLOOR && (d.basis === 'meetings' || d.sided >= DIVIDED_MIN_RESIDENTS)
}

/** #3747: under DIVIDED_MIN_RESIDENTS residents with the smaller side at DIVIDED_FLOOR or more: too few to call, drawn with no side. */
export function tooFewToCall(a: DisagreementCounts | null | undefined): boolean {
  const d = disagreementShare(a)
  return d != null && d.basis === 'residents' && d.sided < DIVIDED_MIN_RESIDENTS && d.share >= DIVIDED_FLOOR
}

/** #3747: the side most residents took, or null on a tie or where the people counts are missing. */
export function residentsMajority(a: Pick<AreaReading, 'peopleFor' | 'peopleAgainst'> | null | undefined): 'for' | 'against' | null {
  const pf = a?.peopleFor, pa = a?.peopleAgainst
  if (pf == null || pa == null || pf === pa) return null
  return pf > pa ? 'for' : 'against'
}

/** The one set of words every map's key uses (owner, #2016). */
export const READING_WORDS = {
  against: 'Spoke against',
  for: 'Spoke for',
  neutral: 'Spoke, no side',
  leanAgainst: `Lighter: ${LEAN_FLOOR}–${POSITION_FLOOR - 1} meetings took a side, all against`,
  leanFor: `Lighter: ${LEAN_FLOOR}–${POSITION_FLOOR - 1} meetings took a side, all for`,
  unread: 'Came up, but the meetings have not been read for positions yet (darker = more meetings)',
  /** The same grey while "Exclude neutral" is ticked (#2042): it also holds the areas that were read but took no clear side. */
  unreadOrNoSide: 'Came up, but not read for positions yet, or no clear side (darker = more meetings)',
  /** #2470 (owner: "Explain gray - simply one word like unknown"): the grey of a state or county with no reading of its own. */
  unknown: 'Unknown',
  /** #2141 (owner): a side from a small sample is drawn lighter. */
  lighter: `Lighter: fewer than ${POSITION_FLOOR} meetings took a side`,
  notChecked: 'Not checked yet: no side is shown, because this side’s readings have not been validated',
  empty: 'We record meetings here; this didn’t come up',
  divergence: 'Highlighted: Significant divergence (Public vs. Officials, excluding neutral)',
  divergenceIncl: 'Highlighted: Significant divergence (Public vs. Officials, neutral counted)',
} as const

/** The divergence highlight (#2038): an orange outline over a soft orange tint. The outline is drawn on a white halo, so it
 *  reads on teal, red, plum and grey alike; #c2410c is 5.2:1 on white. */
/** "Not checked yet" (#2038): a light neutral with a diagonal hatch, on every map and in the key; never plum. */
export const NOT_CHECKED = { id: 'not-checked-hatch', fill: 'url(#not-checked-hatch)', base: '#f5f5f4', stripe: '#78716c' } as const

export const DIVERGENCE_COLORS = { stroke: '#c2410c', tint: '#f97316', tintOpacity: 0.22 } as const

/** Where a side's readings are not validated yet: its areas carry `not_validated`. */
export const anyNotChecked = (rs: ReadonlyArray<{ publishReason?: PublishReason | null }>): boolean => rs.some((r) => r.publishReason === 'not_validated')

/**
 * The key of a v4 topic map: the same entries, words and order on the national, state and county maps. Each map adds only
 * what is its own geometry (a ring for a town, a focus county) after these. `notChecked` adds the "not checked yet" entry.
 */
/** The key's for / against words for one question (#2080): red and teal mean against or for THAT question. */
export function questionWords(question?: string | null, restrict = false, colourWords?: ColourWords | null, sideWords?: SideWords | null): { against: string; for: string } {
  // #3346: a question names its two sides in plain words ("Wants it here" / "Not here"); the colours do not change.
  if (sideWords) return { for: sideWords.for, against: sideWords.against }
  // #2592: All questions says what teal and red backed across the topic's questions (merged by colour, so for = teal).
  if (colourWords) return { for: colourWords.teal, against: colourWords.red }
  // #2518: the question is already in the Question control above the map, so the swatches say only For / Against (the
  // reading words when no question is known). On a restrict question (#2134) the teal swatch (against) keeps its note.
  const q = question?.trim()
  const note = restrict ? RESTRICT_NOTE : ''
  if (!q) return { against: `${READING_WORDS.against}${note}`, for: READING_WORDS.for }
  return { against: `Against${note}`, for: 'For' }
}
/** The two sides of one question in plain words (#3346): the API's `for_label` and `against_label`. */
export interface SideWords {
  for: string
  against: string
}
const RESTRICT_NOTE = ' (green is always the side that protects residents)'
/** Teal first (#2465): "for" is teal, except on a restrict question, where "against" is. */
const tealFirst = <T,>(against: T, forItem: T, restrict: boolean): T[] => (restrict ? [against, forItem] : [forItem, against])

/**
 * The map's subtitle line for one question (#2080): what teal and red mean, on every map. Teal is always named first (#2465):
 * on a restrict question (#2134) teal is "against", and the line says why, so the colours never read as switched.
 */
export function questionCaption(question?: string | null, restrict = false): string | null {
  const q = question?.trim()
  if (!q) return null
  const Q = `${q.charAt(0).toUpperCase()}${q.slice(1)}`
  return restrict ? `Green = against, red = for: ${Q} (green is always the side that protects residents)` : `Green = for, red = against: ${Q}`
}

export function topicReadingKey(opts: { notChecked?: boolean; divergence?: TopicNeutral | null; neutral?: TopicNeutral; question?: string | null; restrict?: boolean; colourWords?: ColourWords | null; sideWords?: SideWords | null } = {}): LegendItem[] {
  const words = questionWords(opts.question, opts.restrict === true, opts.colourWords, opts.sideWords)
  const rs = opts.restrict === true
  return [
    ...tealFirst(
      { key: 'against', label: words.against, color: readingColor('against', false, rs) },
      { key: 'for', label: words.for, color: readingColor('for', false, rs) },
      rs,
    ),
    // #2141 (owner, 8 Dec 2026): a side from a small sample is drawn lighter, and the key says so in one row.
    { key: 'lighter', label: READING_WORDS.lighter, color: readingColor('against', true, rs) },
    // "Spoke, no side" is drawn only when neutral is counted (#2042): excluded, those areas are in the "came up" grey.
    ...((opts.neutral ?? DEFAULT_NEUTRAL) === 'include' ? [{ key: 'neutral', label: READING_WORDS.neutral, color: BOX_COLORS.neutral }] : []),
    ...(opts.notChecked ? [{ key: 'not-checked', label: READING_WORDS.notChecked, color: NOT_CHECKED.stripe, shape: 'hatch' as const }] : []),
    { key: 'unknown', label: READING_WORDS.unknown, color: BOX_COLORS.meetings },
    { key: 'meetings', label: (opts.neutral ?? DEFAULT_NEUTRAL) === 'exclude' ? READING_WORDS.unreadOrNoSide : READING_WORDS.unread, color: MEETING_GREYS[2], shape: 'ramp' as const, ramp: MEETING_GREYS },
    { key: 'empty', label: READING_WORDS.empty, color: HOUSE_THEME.neutral },
    ...(opts.divergence
      ? [{ key: 'divergence', label: opts.divergence === 'include' ? READING_WORDS.divergenceIncl : READING_WORDS.divergence, color: DIVERGENCE_COLORS.stroke, shape: 'box' as const }]
      : []),
  ]
}

/**
 * #2449 (owner: "green if for and red if against and gray if neither"): the key of the state-level county maps. Three rows,
 * For, Against and Unknown (#2468), and a divergence row only where that highlight is drawn. The same grey as the county fill.
 * `lighter: false` drops the "Lighter" row, for a map whose county fill never draws a side's small-sample colour (the story
 * county map fills with `countyShade`, which ignores the count; #3014). The home map's `countySolid` does draw it: default on.
 */
export function countyReadingKey(opts: { divergence?: TopicNeutral | null; question?: string | null; restrict?: boolean; colourWords?: ColourWords | null; sideWords?: SideWords | null; lighter?: boolean } = {}): LegendItem[] {
  const words = questionWords(opts.question, opts.restrict === true, opts.colourWords, opts.sideWords)
  const rs = opts.restrict === true
  return [
    ...tealFirst(
      { key: 'against', label: words.against, color: readingColor('against', false, rs) },
      { key: 'for', label: words.for, color: readingColor('for', false, rs) },
      rs,
    ),
    ...(opts.lighter === false ? [] : [{ key: 'lighter', label: READING_WORDS.lighter, color: readingColor('against', true, rs) }]),
    { key: 'unknown', label: READING_WORDS.unknown, color: BOX_COLORS.meetings },
    ...(opts.divergence
      ? [{ key: 'divergence', label: opts.divergence === 'include' ? READING_WORDS.divergenceIncl : READING_WORDS.divergence, color: DIVERGENCE_COLORS.stroke, shape: 'box' as const }]
      : []),
  ]
}

export const DEFAULT_SIDE: TopicSide = 'public'

/** Neutral (no side) is left out by default, in every Compare mode (#2042). */
export const DEFAULT_NEUTRAL: TopicNeutral = 'exclude'

// --- The Compare menu (#2038) -----------------------------------------------------------------------------------------

/** What the map shows when the URL names nothing: the public's comments (#2123, owner 2026-12-06 "red and green"). Officials
 *  mostly read "for", so All comments floods the map green; disagreement shows up in public comment. */
export const DEFAULT_COMPARE: TopicCompare = 'public'

export interface CompareChoice {
  compare: TopicCompare
  /** Meetings with no side taken left out (the checkbox, ticked by default): in every mode areas with no clear side are drawn
   *  in the "came up" grey, not plum; in divergence it is also the base of the sides' percentages. */
  neutral: TopicNeutral
}

/**
 * The compare choice from the URL: `?compare=all|public|officials|divergence` and `&neutral=exclude|include`. Old links with
 * `?side=public|council|officials|all` still work (public -> public, council or officials -> officials, all -> all); an
 * explicit `compare` wins. Neutral is excluded by default, in every mode (#2042).
 */
export function parseCompare(sp: Pick<URLSearchParams, 'get'>): CompareChoice {
  const raw = sp.get('compare')
  const side = sp.get('side')
  let compare: TopicCompare = DEFAULT_COMPARE
  if ((TOPIC_COMPARES as readonly string[]).includes(raw ?? '') || raw === 'survey') compare = raw as TopicCompare
  else if (side === 'public') compare = 'public'
  else if (side === 'council' || side === 'officials') compare = 'officials'
  else if (side === 'all') compare = 'all'
  return { compare, neutral: sp.get('neutral') === 'include' ? 'include' : 'exclude' }
}

/**
 * #3112: Survey is offered only where the topic has a survey measure. An old `?compare=survey` link on a topic with none
 * reads the default view; while the answer is still on its way the choice is kept (the page waits rather than flash a map).
 */
export function resolveCompare(asked: CompareChoice, survey: { available: boolean; pending: boolean }): CompareChoice {
  return asked.compare === 'survey' && !survey.available && !survey.pending ? { ...asked, compare: DEFAULT_COMPARE } : asked
}

/** Writes the choice into URL params (default values are left out) and drops the old `side`. */
export function writeCompare(params: URLSearchParams, choice: CompareChoice): URLSearchParams {
  params.delete('side')
  if (choice.compare === DEFAULT_COMPARE) params.delete('compare')
  else params.set('compare', choice.compare)
  if (choice.neutral === 'include') params.set('neutral', 'include')
  else params.delete('neutral')
  return params
}

/** The `side` the page's data (state map, county map, meetings, positions, caption facts) is read for, so the label and the
 *  data move together: all -> all, public -> public, officials -> council. Divergence colours by the public's reading
 *  (the officials' position is what the highlight compares it with). */
export const compareSide = (c: TopicCompare): TopicSide => (c === 'all' ? 'all' : c === 'officials' ? 'council' : 'public')

/**
 * The side the page reads (#2038, owner): "All comments" folds in the officials only once their readings are validated;
 * until then it is the public's alone, and the page says so. It switches back to `all` by itself when they validate.
 */
export const effectiveSide = (c: TopicCompare, officialsValidated: boolean): TopicSide =>
  c === 'all' && !officialsValidated ? 'public' : compareSide(c)

export const COMPARE_WORDS: Record<TopicCompare, string> = {
  all: 'All comments',
  public: 'Public comments',
  officials: 'Voting officials',
  divergence: 'Public vs. Voting Officials (Divergence)',
  survey: 'Survey',
}

/** The label next to the map's title: what the map is filtered to (CLAUDE.md, scope label rule). */
export function compareScopeLabel(c: CompareChoice): string {
  switch (c.compare) {
    case 'all':
      return 'All comments: the public’s or the voting officials’ position'
    case 'public':
      return 'Public comments: the public’s position'
    case 'officials':
      return 'Voting officials: the voting officials’ position'
    case 'survey':
      return 'Survey: what a sample of residents reports, not what was said at meetings'
    default:
      return `Public vs. Voting Officials: where they took opposite sides (${c.neutral === 'exclude' ? 'neutral excluded' : 'neutral counted'})`
  }
}

/** The neutral half of the scope label (#2042): what the colours leave out, so the label matches the map. */
export function neutralScopeNote(c: CompareChoice): string {
  return c.neutral === 'exclude' ? 'no-side areas shown in grey' : 'no-side areas shown in plum'
}

/**
 * In divergence the officials' readings decide what can be said. Until that axis is validated, a read area is "not checked
 * yet" (no side, no highlight) rather than coloured as fact; once it is, the reading stands unchanged.
 */
export function compareReading(r: AreaReading, compare: TopicCompare, officialsValidated: boolean): AreaReading {
  if (compare !== 'divergence' || officialsValidated || r.read <= 0) return r
  return { ...r, publishable: false, publishReason: 'not_validated' }
}

const pctSide = (side: 'for' | 'against' | null, pct: number | null) =>
  side && pct != null ? `${pct}% ${side === 'for' ? 'For' : 'Against'}` : null

/**
 * The hover / tap note of a highlighted area, from its real counts: "Public: 82% Against · Officials: 71% For (DIVERGENCE) ·
 * 38 meetings". Null where the area is not divergent: no note is made up for the others.
 */
export function divergenceNote(a: DivergenceArea | null | undefined): string | null {
  if (!a || !a.divergence) return null
  const pub = pctSide(a.public.majority, a.public.majority_pct)
  const off = pctSide(a.officials.majority, a.officials.majority_pct)
  if (!pub || !off) return null
  return `Public: ${pub} · Officials: ${off} (DIVERGENCE) · ${meetingsOf(a.meetings)}`
}

/** The divergent areas of one level, by area id; empty unless the officials axis is validated. */
export function divergentAreas(d: TopicDivergence | null | undefined, level: 'state' | 'county'): Map<string, DivergenceArea> {
  const out = new Map<string, DivergenceArea>()
  if (!d || !d.available) return out
  for (const a of d.areas) if (a.divergence && a.area_level === level) out.set(a.area_id, a)
  return out
}

/** The side in the URL (?side=), the public's when absent or not one of the three. */
export function parseSide(raw: string | null | undefined): TopicSide {
  return (TOPIC_SIDES as readonly string[]).includes(raw ?? '') ? (raw as TopicSide) : DEFAULT_SIDE
}

const SIDE_NOUN: Record<TopicSide, string> = { public: 'public', council: 'voting officials', all: 'public and voting officials' }
/** "public", "council" or "public and council": the side a reading is of, in a sentence. */
export const sideNoun = (s: TopicSide): string => SIDE_NOUN[s]
/** #2906: the possessive, "public’s" or "voting officials’" (a plural noun takes the apostrophe alone). */
export const sidePossessive = (s: TopicSide): string => (SIDE_NOUN[s].endsWith('s') ? `${SIDE_NOUN[s]}’` : `${SIDE_NOUN[s]}’s`)
/** The label next to the title: which side the map shows. */
export const sideScopeLabel = (s: TopicSide): string =>
  s === 'public' ? 'The public’s position' : s === 'council' ? 'The voting officials’ position' : 'The public’s or the voting officials’ position'

const fmt = (n: number) => n.toLocaleString('en-US')
const meetingsOf = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`

/**
 * One area's reading as a sentence for a hover line, from its real counts; null when no meeting there was read.
 * "5 meetings read: the public was mostly for in 3 · mostly against in 1 · no clear position in 1". Where the area is not
 * publishable it says so, and "not checked yet" where the side's readings are not validated.
 */
export function readingLine(a: AreaReading | null | undefined, side: TopicSide, words?: { red: string; teal: string } | null): string | null {
  // #2944: under All questions the counts are colour sides, so they take the legend's words (teal can mean against).
  const forW = words?.teal ?? 'for'
  const againstW = words?.red ?? 'against'
  if (!a || a.read <= 0) return null
  if (a.publishReason === 'not_validated') {
    return `${meetingsOf(a.read)} read, but not checked yet: the ${sideNoun(side)} readings have not been validated, so no side is shown.`
  }
  const parts = [
    a.for > 0 ? `mostly ${forW} in ${fmt(a.for)}` : '',
    a.against > 0 ? `mostly ${againstW} in ${fmt(a.against)}` : '',
    a.split > 0 ? `split in ${fmt(a.split)}` : '',
    a.silent > 0 ? `no one spoke to it in ${fmt(a.silent)}` : '',
  ].filter(Boolean)
  const head = `${meetingsOf(a.read)} read for the ${sidePossessive(side)} position`
  const body = parts.length ? `: ${parts.join(' · ')}` : ''
  const lean = readingFill(a)
  const tail = a.publishable
    ? ''
    : lean === 'for' || lean === 'against'
      ? `. Only a few meetings read, so the colour is lighter.`
      : '. Too few meetings read to say which way it leaned, so no side is shown.'
  return `${head}${body}${tail || '.'}`
}
