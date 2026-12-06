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
import { BOX_COLORS, MEETING_GREYS, tint } from './storyColors'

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
 * Not validated: plum (the maps hatch it "not checked", never a side). Otherwise (#2141, owner 2026-12-06): with LEAN_FLOOR (1)
 * to POSITION_FLOOR - 1 meetings that took a position, ALL on one side, that side drawn light (`readingThin`; a single meeting
 * lighter still, `readingSingle`), whether or not the area is publishable (a small county is "below_floor" but its meeting
 * is real). Full teal or red only where `publishable` AND at least POSITION_FLOOR meetings had a position, by the side that
 * holds more than half. Mixed sides below the floor, no position at all, or no majority is plum ("no side").
 */
export function readingFill(a: AreaReading | null | undefined): ReadingFill | null {
  if (!a || a.read <= 0) return null
  if (a.publishReason === 'not_validated') return 'neutral'
  // A side needs its own evidence (#2016, 2026-12-05): Alabama homelessness had 148 meetings read, 145 with no public
  // position, 2 for and 1 against: that is "talked about it", not "mostly for".
  const positioned = a.for + a.against + a.split
  if (positioned < LEAN_FLOOR) return 'neutral'
  if (positioned < POSITION_FLOOR) {
    // Few meetings: a side only when every one of them took it, so 2 for and 1 against stays "no side".
    if (a.for === positioned) return 'for'
    if (a.against === positioned) return 'against'
    return 'neutral'
  }
  if (!a.publishable) return 'neutral'
  if (a.for * 2 > positioned) return 'for'
  if (a.against * 2 > positioned) return 'against'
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

/** Meetings with a position an area needs before it shows a side at all, light below POSITION_FLOOR (#2070, #2141: one is enough). */
export const LEAN_FLOOR = 1

/** How far a thin side's colour (2 to 4 meetings) is mixed toward white (#2070). */
export const LEAN_TINT = 0.55

/** How far a single meeting's side is mixed toward white (#2141): lighter than LEAN_TINT, still not the flat no-side grey. */
export const SINGLE_TINT = 0.72

/** The flat light grey of areas that were READ but where no one took a side (#2141). Lighter than every step of the meetings
 *  ramp, so it is never mistaken for "came up, not read yet". */
export const NO_SIDE_GREY = '#E7EAEB'

/** True where the area shows a side from fewer than POSITION_FLOOR meetings with a position: drawn light (#2070). */
export function readingThin(a: AreaReading | null | undefined): boolean {
  const f = readingFill(a)
  return (f === 'for' || f === 'against') && a!.for + a!.against + a!.split < POSITION_FLOOR
}

/** True where the side rests on exactly one meeting: drawn lightest, with a side-colour outline (#2141). */
export function readingSingle(a: AreaReading | null | undefined): boolean {
  return readingThin(a) && a!.for + a!.against + a!.split === 1
}

/** The colour of a fill (the shared `BOX_COLORS`), light where the side rests on few meetings, lightest on one. */
export const readingColor = (f: ReadingFill, thin = false, single = false): string =>
  thin && f !== 'neutral' ? tint(BOX_COLORS[f], single ? SINGLE_TINT : LEAN_TINT) : BOX_COLORS[f]

/** What an area is drawn as (#2141): the entries the key can list. `unread` is the meetings ramp (no reading yet). */
export type ReadingKind = 'for' | 'against' | 'thin-for' | 'thin-against' | 'single-for' | 'single-against' | 'neutral' | 'no-side' | 'not-checked' | 'unread'

/** The kind an area is drawn as, or null when no meeting there was read (it is `unread` where it has meetings). */
export function readingKind(a: AreaReading | null | undefined, neutral: TopicNeutral = DEFAULT_NEUTRAL): ReadingKind | null {
  if (!a || a.read <= 0) return null
  if (a.publishReason === 'not_validated') return 'not-checked'
  const f = readingFill(a)
  if (f === 'for' || f === 'against') return readingSingle(a) ? `single-${f}` : readingThin(a) ? `thin-${f}` : f
  return neutral === 'include' ? 'neutral' : 'no-side'
}

/** True where an area was read but no one took a side, and the map draws it in the flat no-side grey (#2141). */
export const isReadNoSide = (a: AreaReading | null | undefined, neutral: TopicNeutral = DEFAULT_NEUTRAL): boolean =>
  readingKind(a, neutral) === 'no-side'

/** The one set of words every map's key uses (owner, #2016). */
export const READING_WORDS = {
  against: 'Spoke against',
  for: 'Spoke for',
  neutral: 'Spoke, no side',
  /** Read, but no one took a side: one flat light grey (#2141). Never merged with `unread`. */
  noSide: 'Read; no one took a side',
  unread: 'Came up; not read yet (darker = more meetings)',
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
export function questionWords(question?: string | null): { against: string; for: string } {
  const q = question?.trim()
  return q ? { against: `Against: ${q}`, for: `For: ${q}` } : { against: READING_WORDS.against, for: READING_WORDS.for }
}

/** The map's subtitle line for one question (#2080): what teal and red mean, on every map. */
export function questionCaption(question?: string | null): string | null {
  const q = question?.trim()
  return q ? `Teal = for, red = against: ${q.charAt(0).toUpperCase()}${q.slice(1)}` : null
}

/** The words of the thin-side entries (#2141), naming the question when one is chosen. */
export function thinWords(side: 'for' | 'against', question?: string | null): { single: string; thin: string } {
  const q = question?.trim()
  const w = q ? `${side}: ${q}` : side
  return { single: `1 meeting took a side: ${w}`, thin: `${LEAN_FLOOR + 1}–${POSITION_FLOOR - 1} meetings took a side, all ${w}` }
}

/**
 * `present` lists the kinds the map actually draws; only those get an entry (#2141). Without it every entry is listed.
 */
export function topicReadingKey(
  opts: { notChecked?: boolean; divergence?: TopicNeutral | null; neutral?: TopicNeutral; question?: string | null; present?: ReadonlySet<ReadingKind> | null } = {},
): LegendItem[] {
  const words = questionWords(opts.question)
  const has = (k: ReadingKind) => !opts.present || opts.present.has(k)
  const aw = thinWords('against', opts.question)
  const fw = thinWords('for', opts.question)
  const include = (opts.neutral ?? DEFAULT_NEUTRAL) === 'include'
  const items: Array<LegendItem | null> = [
    has('against') ? { key: 'against', label: words.against, color: BOX_COLORS.against } : null,
    has('for') ? { key: 'for', label: words.for, color: BOX_COLORS.for } : null,
    has('thin-against') ? { key: 'thin-against', label: aw.thin, color: readingColor('against', true) } : null,
    has('thin-for') ? { key: 'thin-for', label: fw.thin, color: readingColor('for', true) } : null,
    has('single-against') ? { key: 'single-against', label: aw.single, color: readingColor('against', true, true) } : null,
    has('single-for') ? { key: 'single-for', label: fw.single, color: readingColor('for', true, true) } : null,
    // "Spoke, no side" (plum) is drawn only when neutral is counted (#2042).
    include && has('neutral') ? { key: 'neutral', label: READING_WORDS.neutral, color: BOX_COLORS.neutral } : null,
    opts.notChecked ? { key: 'not-checked', label: READING_WORDS.notChecked, color: NOT_CHECKED.stripe, shape: 'hatch' as const } : null,
    !include && has('no-side') ? { key: 'no-side', label: READING_WORDS.noSide, color: NO_SIDE_GREY } : null,
    has('unread') ? { key: 'meetings', label: READING_WORDS.unread, color: MEETING_GREYS[2], shape: 'ramp' as const, ramp: MEETING_GREYS } : null,
    { key: 'empty', label: READING_WORDS.empty, color: HOUSE_THEME.neutral },
    opts.divergence
      ? { key: 'divergence', label: opts.divergence === 'include' ? READING_WORDS.divergenceIncl : READING_WORDS.divergence, color: DIVERGENCE_COLORS.stroke, shape: 'box' as const }
      : null,
  ]
  return items.filter((i): i is LegendItem => i != null)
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
  if ((TOPIC_COMPARES as readonly string[]).includes(raw ?? '')) compare = raw as TopicCompare
  else if (side === 'public') compare = 'public'
  else if (side === 'council' || side === 'officials') compare = 'officials'
  else if (side === 'all') compare = 'all'
  return { compare, neutral: sp.get('neutral') === 'include' ? 'include' : 'exclude' }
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
  const positioned = a.for + a.against + a.split
  const f = readingFill(a)
  // A thin side is shown light, so say how few meetings it rests on rather than that no side is shown (#2141).
  const tail = readingThin(a)
    ? `. Shown light: only ${meetingsOf(positioned)} took a side.`
    : f === 'neutral' && positioned === 0
      ? '. No one took a side.'
      : a.publishable || f === 'for' || f === 'against'
        ? ''
        : '. Too few meetings read to say which way it leaned, so no side is shown.'
  return `${head}${body}${tail || '.'}`
}

const SIDE_SUBJECT: Record<TopicSide, string> = { public: 'The public', council: 'Officials', all: 'The public or officials' }

/**
 * The line under a map for a whole place, with the real counts when they are thin (#2141): "Officials took a side in 5 of
 * 45 meetings read in Alabama: 2 for, 2 against, 1 both." Null where nothing was read.
 */
export function positionSummaryLine(a: AreaReading | null | undefined, side: TopicSide, place: string): string | null {
  if (!a || a.read <= 0) return null
  if (a.publishReason === 'not_validated') return readingLine(a, side)
  const positioned = a.for + a.against + a.split
  const read = `${fmt(a.read)} ${a.read === 1 ? 'meeting' : 'meetings'} read in ${place}`
  if (positioned <= 0) return `No one took a side in the ${read}.`
  const parts = [a.for > 0 ? `${fmt(a.for)} for` : '', a.against > 0 ? `${fmt(a.against)} against` : '', a.split > 0 ? `${fmt(a.split)} both` : ''].filter(Boolean)
  return `${SIDE_SUBJECT[side]} took a side in ${fmt(positioned)} of ${read}: ${parts.join(', ')}.`
}
