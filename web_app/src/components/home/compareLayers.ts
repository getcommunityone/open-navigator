// #3195 (owner, 11 Dec 2026: "our map is still pretty much worthless ... We want to add our old filters of public comment,
// official votes and divergence, plus new ones for where we have surveys"): the home topic map's Compare menu in reads
// mode. One layer at a time (AGENTS.md "One thing at a time"), every one from the checked Claude meeting reads
// (`/api/topics/{topic}/question-readings`), never Jev (#3044). Pure: the API's counts in, the colours, key, plain words
// and the left column's row out, so the rules are tested without a map.
//
// - Public comments: today's view (questionReads.ts), the default.
// - Official votes: votes on the topic's agenda items, coloured by OUTCOME (passed / failed). A vote is on an item, not on
//   a question (Pass 2 ties almost no item to one), and "passed" is not a side: a moratorium that passes limits data
//   centers, an approval that passes allows one. So no vote is ever drawn "for" or "against".
// - Officials vs. public: meetings where the officials took one side of the question shown and the public the other, from
//   what each said (meeting_reading_side), never from a vote.
// - Survey: only on a topic with a survey measure (#3112); drawn by SurveyMap.

import type { ReadArea, ReadCounts, ReadQuote, TopicQuestionReadings } from '../../api/questionReadings'
import type { LegendItem } from '../chart/ChartFrame'
import { DIVERGENCE_COLORS, readingColor } from './readingKey'
import { readMeetingHref } from '../../lib/meetingHref'
import { sidesKpi, spokeAreaLine, spokeAreas, spokeBasis, spokeHeadline, spokeKey, type SidesKpi, type SpokeSide } from './questionReads'
import type { StateStance } from './StoryStatesMap'

export type ReadsLayer = 'public' | 'votes' | 'divergence' | 'survey'

/** The URL parameter the layer is kept in: the one the Compare menu has always used (#2038). */
export const LAYER_PARAM = 'compare'

export const READS_LAYERS: readonly ReadsLayer[] = ['public', 'votes', 'divergence', 'survey']

export const READS_LAYER_WORDS: Record<ReadsLayer, string> = {
  public: 'Public comments',
  votes: 'Official votes',
  divergence: 'Officials vs. public',
  survey: 'Survey',
}

/**
 * The layer the URL asks for: `?compare=votes|divergence|survey`; the story pages' old `officials` (voting officials) reads
 * as votes; anything else (none, `public`, `all`) is Public comments.
 */
export function parseReadsLayer(sp: Pick<URLSearchParams, 'get'>): ReadsLayer {
  const raw = sp.get(LAYER_PARAM)
  if (raw === 'votes' || raw === 'officials') return 'votes'
  if (raw === 'divergence' || raw === 'survey') return raw
  return 'public'
}

/** Writes the layer into URL params; Public comments, the default, is left out. */
export function writeReadsLayer(params: URLSearchParams, layer: ReadsLayer): URLSearchParams {
  if (layer === 'public') params.delete(LAYER_PARAM)
  else params.set(LAYER_PARAM, layer)
  return params
}

/** Votes by outcome: none of the stance colours (teal, red, plum) and none of the meetings blues, so a vote never reads as a side. */
export const VOTE_COLORS = { passed: '#B07A12', failed: '#36489F', mixed: '#354F52' } as const
/** A county or state with nothing to show on a votes or divergence layer: a pale grey, so the white county lines show. */
export const LAYER_BASE = '#E7EBEE'
/** Officials against the public: the divergence orange the story maps outline with (#2038); the same side: a quiet grey. */
export const AGREE_COLORS = { divergent: DIVERGENCE_COLORS.stroke, same: '#9AA5A9' } as const

const fmt = (n: number) => n.toLocaleString('en-US')
const n0 = (v: number | null | undefined) => Math.max(0, v ?? 0)
const votesWord = (n: number) => `${fmt(n)} ${n === 1 ? 'vote' : 'votes'}`
const meetingsWord = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`

export interface LayerOption {
  layer: ReadsLayer
  /** The option's words; a disabled one says why in plain words. */
  label: string
  disabled: boolean
}

/** Votes on the topic's items that passed or failed (the ones the map colours). */
export const decidedVotes = (c: Partial<ReadCounts> | null | undefined): number => n0(c?.votes_passed) + n0(c?.votes_failed)

/**
 * The Compare menu's options for the scope ("No colour without data": an option with nothing to draw there is disabled and
 * says so). Survey is listed only when the topic has a survey measure. While the reads load (`d` null) nothing is disabled,
 * so the reader's choice is not dropped before the answer is in.
 */
export function layerOptions(d: TopicQuestionReadings | null | undefined, o: { place: string; subject: string; survey: boolean }): LayerOption[] {
  const known = Boolean(d)
  const t = d?.totals
  const noVotes = known && decidedVotes(t) <= 0
  const noBoth = known && n0(t?.both_sided_meetings) <= 0
  const out: LayerOption[] = [
    { layer: 'public', label: READS_LAYER_WORDS.public, disabled: false },
    { layer: 'votes', label: noVotes ? `${READS_LAYER_WORDS.votes} (no vote on ${o.subject} read in ${o.place} yet)` : READS_LAYER_WORDS.votes, disabled: noVotes },
    {
      layer: 'divergence',
      label: noBoth ? `${READS_LAYER_WORDS.divergence} (no meeting read in ${o.place} where both took a side)` : READS_LAYER_WORDS.divergence,
      disabled: noBoth,
    },
  ]
  if (o.survey) out.push({ layer: 'survey', label: READS_LAYER_WORDS.survey, disabled: false })
  return out
}

/** The layer drawn: the one asked for when the scope offers it, else Public comments. */
export function resolveReadsLayer(asked: ReadsLayer, options: readonly LayerOption[]): ReadsLayer {
  const o = options.find((x) => x.layer === asked)
  return o && !o.disabled ? asked : 'public'
}

// --- Votes ------------------------------------------------------------------------------------------------------------

export type VoteFill = 'passed' | 'failed' | 'mixed'

export function voteFill(c: Partial<ReadCounts> | null | undefined): VoteFill | null {
  const p = n0(c?.votes_passed)
  const f = n0(c?.votes_failed)
  if (p > 0 && f > 0) return 'mixed'
  if (p > 0) return 'passed'
  if (f > 0) return 'failed'
  return null
}

const VOTE_KEY_WORDS: Record<VoteFill, string> = {
  passed: 'Votes passed',
  failed: 'Votes failed',
  mixed: 'Some passed, some failed',
}

/** "11 votes on data centers passed and none failed" (the plain count, never a side). */
function votesClause(c: Partial<ReadCounts>, subject: string): string {
  const p = n0(c.votes_passed)
  const f = n0(c.votes_failed)
  const what = `on ${subject}`
  if (p > 0 && f > 0) return `${votesWord(p)} ${what} passed and ${fmt(f)} failed`
  if (p > 0) return `${votesWord(p)} ${what} passed and none failed`
  return `${votesWord(f)} ${what} failed and none passed`
}

export function votesHeadline(o: { place: string; subject: string; counts: Partial<ReadCounts> | null | undefined }): string {
  const c = o.counts ?? {}
  if (decidedVotes(c) <= 0) return `We haven't read a vote on ${o.subject} in ${o.place} that passed or failed yet.`
  return `In the meetings we read in ${o.place}, ${votesClause(c, o.subject)}.`
}

/** Votes put off, tabled, withdrawn or unclear in the area's served list (listed in its card, never coloured). */
export const undecidedVotes = (a: Pick<ReadArea, 'votes'> | null | undefined): number =>
  (a?.votes ?? []).filter((v) => v.result !== 'passed' && v.result !== 'failed').length

export function votesAreaLine(a: ReadArea | null | undefined, subject: string): string {
  if (!a || (decidedVotes(a) <= 0 && undecidedVotes(a) <= 0)) return `No vote on ${subject} read here.`
  const open = undecidedVotes(a)
  // The card lists at most 10 votes, decided first, so this names the ones listed, never a total.
  const openWords = open > 0 ? ` Votes put off or not decided are listed in the card, not coloured.` : ''
  if (decidedVotes(a) <= 0) return `No vote on ${subject} here passed or failed.${openWords}`
  return `${votesClause(a, subject).replace(/^./, (ch) => ch.toUpperCase())} here.${openWords}`
}

export function votesBasis(o: { place: string; subject: string; counts: Partial<ReadCounts> | null | undefined }): string {
  const read = n0(o.counts?.meetings_read)
  return [
    `A vote here is a vote on an agenda item our reading filed under ${o.subject}, and what the body did with it: passed or failed.`,
    `Passed is not a side: a moratorium that passes limits ${o.subject}, and an approval that passes allows them. Our reading ties almost no item to a question yet, so votes are coloured by outcome, never for or against, and they are the same whichever question the menu shows.`,
    `A county or state is coloured where at least one vote passed or failed; a vote put off, tabled or withdrawn is listed in its card but not coloured.`,
    `Read so far: ${meetingsWord(read)} on ${o.subject} in ${o.place}. Meetings not read yet are not in the votes.`,
    `Source: our meeting recordings, transcribed by Gemini and read by Claude, which heard the motion and, where it was said, the tally.`,
    `The counts are from one load of the reads, not a trend.`,
  ].join(' ')
}

// --- Officials vs. public ---------------------------------------------------------------------------------------------

export type AgreeFill = 'divergent' | 'same'

export function agreeFill(c: Partial<ReadCounts> | null | undefined): AgreeFill | null {
  if (n0(c?.divergent_meetings) > 0) return 'divergent'
  if (n0(c?.same_side_meetings) > 0) return 'same'
  return null
}

const AGREE_KEY_WORDS: Record<AgreeFill, string> = {
  divergent: 'Officials went against the public',
  same: 'Officials and the public on the same side',
}

const onWhat = (comparable: boolean, subject: string) => (comparable ? 'this question' : `a question on ${subject}`)

export function divergenceHeadline(o: { place: string; subject: string; counts: Partial<ReadCounts> | null | undefined; comparable: boolean }): string {
  const c = o.counts ?? {}
  const both = n0(c.both_sided_meetings)
  const d = n0(c.divergent_meetings)
  const s = n0(c.same_side_meetings)
  if (both <= 0) return `We haven't read a meeting in ${o.place} where officials and the public both took a side on ${onWhat(o.comparable, o.subject)}.`
  const inBoth = `the ${both === 1 ? 'meeting' : `${fmt(both)} meetings`} we read in ${o.place} where officials and the public both took a side`
  if (d <= 0) return `In ${inBoth}, officials never went against the public${s > 0 ? `; they took the same side in ${fmt(s)}` : ''}.`
  return `Officials went against the public in ${fmt(d)} of ${inBoth}.`
}

export function divergenceAreaLine(a: Partial<ReadCounts> | null | undefined): string {
  const both = n0(a?.both_sided_meetings)
  const d = n0(a?.divergent_meetings)
  const s = n0(a?.same_side_meetings)
  if (both <= 0) return 'No meeting read here where officials and the public both took a side.'
  if (d > 0) return `Officials went against the public in ${meetingsWord(d)} we read here.`
  if (s > 0) return `Officials and the public took the same side in ${meetingsWord(s)} we read here.`
  return `Officials and the public both took a side in ${meetingsWord(both)} here, but one of them spoke both ways.`
}

export function divergenceBasis(o: { place: string; subject: string; counts: Partial<ReadCounts> | null | undefined; comparable: boolean; questionLabel?: string | null }): string {
  const read = n0(o.counts?.meetings_read)
  return [
    o.comparable && o.questionLabel
      ? `A meeting counts when officials and members of the public both took a side on the question shown (${o.questionLabel}).`
      : `A meeting counts when officials and members of the public both took a side on a question on ${o.subject} (under All questions, any of them).`,
    `Officials went against the public where the officials took only one side and the public only the other; the same side, where both took only the same one. A meeting where either spoke both ways counts as both taking a side, but as neither.`,
    `The officials' side is what they said in the meeting, not how they voted: our reading ties almost no vote to a question yet.`,
    `A county or state is coloured orange where officials went against the public in at least one meeting, and grey where they only took the same side.`,
    `Read so far: ${meetingsWord(read)} on ${o.subject} in ${o.place}. Meetings not read yet are not counted.`,
    `Source: our meeting recordings, transcribed by Gemini and read by Claude; every side's quote is checked word for word against the transcript.`,
    `The counts are from one load of the reads, not a trend.`,
  ].join(' ')
}

// --- One layer's paint ------------------------------------------------------------------------------------------------

export interface LayerPaint {
  layer: 'votes' | 'divergence' | 'spoke'
  /** Area id (county geoid or state code) -> its colour; an area not here is drawn in the plain base. */
  fills: Map<string, string>
  /** The key: one row per colour drawn, then the plain base where an area is drawn in it. */
  legend: LegendItem[]
  /** An area's hover line (its own counts). */
  line: (a: ReadArea | null | undefined) => string
  /** Plain words for a place (the scope's totals, or a hovered area's counts) and the ⓘ behind them. */
  headline: (place: string, counts: Partial<ReadCounts> | null | undefined) => string
  basis: (place: string, counts: Partial<ReadCounts> | null | undefined) => string
  /** The left column's row for a place (#3179), in this layer's counts and colours. */
  kpi: (place: string, counts: Partial<ReadCounts> | null | undefined) => SidesKpi
}

/**
 * What a votes or divergence layer draws for the reads `d` (a state's counties, or the states). Null for Public comments
 * and Survey (drawn by their own code) and while nothing is loaded. `baseIds` are every area drawn on the map, so the key
 * names the plain base only when an area is drawn in it; `base` is that colour (the county map's light base, or the
 * squares' grey).
 */
export function layerPaint(
  d: TopicQuestionReadings | null | undefined,
  layer: ReadsLayer,
  o: { subject: string; baseIds?: readonly string[]; base?: string },
): LayerPaint | null {
  if (!d || (layer !== 'votes' && layer !== 'divergence')) return null
  const base = o.base ?? LAYER_BASE
  const comparable = d.sides_comparable === true
  const fills = new Map<string, string>()
  const drawn = new Set<string>()
  // The key names a colour only where an area on the map is drawn in it (an area the map can't place draws nothing).
  const onMap = o.baseIds ? new Set(o.baseIds) : null
  for (const a of d.areas ?? []) {
    if (onMap && !onMap.has(a.area_id)) continue
    if (layer === 'votes') {
      const f = voteFill(a)
      if (f) {
        fills.set(a.area_id, VOTE_COLORS[f])
        drawn.add(f)
      }
    } else {
      const f = agreeFill(a)
      if (f) {
        fills.set(a.area_id, AGREE_COLORS[f])
        drawn.add(f)
      }
    }
  }
  const anyBase = (o.baseIds ?? []).some((id) => !fills.has(id))
  if (layer === 'votes') {
    const order: VoteFill[] = ['passed', 'failed', 'mixed']
    return {
      layer,
      fills,
      legend: [
        ...order.filter((f) => drawn.has(f)).map((f): LegendItem => ({ key: `vote-${f}`, label: VOTE_KEY_WORDS[f], color: VOTE_COLORS[f] })),
        ...(anyBase ? [{ key: 'vote-none', label: 'No vote read', color: base, shape: 'box' } as LegendItem] : []),
      ],
      line: (a) => votesAreaLine(a, o.subject),
      headline: (place, counts) => votesHeadline({ place, subject: o.subject, counts }),
      basis: (place, counts) => votesBasis({ place, subject: o.subject, counts }),
      kpi: (place, counts) => votesKpi(place, counts, o.subject),
    }
  }
  const order: AgreeFill[] = ['divergent', 'same']
  return {
    layer,
    fills,
    legend: [
      ...order.filter((f) => drawn.has(f)).map((f): LegendItem => ({ key: `agree-${f}`, label: AGREE_KEY_WORDS[f], color: AGREE_COLORS[f] })),
      ...(anyBase ? [{ key: 'agree-none', label: 'No meeting where both took a side', color: base, shape: 'box' } as LegendItem] : []),
    ],
    line: (a) => divergenceAreaLine(a),
    headline: (place, counts) => divergenceHeadline({ place, subject: o.subject, counts, comparable }),
    basis: (place, counts) => divergenceBasis({ place, subject: o.subject, counts, comparable, questionLabel: d.question_label }),
    kpi: (place, counts) => divergenceKpi(place, counts),
  }
}

/**
 * #3307: the people-who-spoke filter's paint. A place where at least one person spoke on `side` (public_speakers_*) is drawn in
 * that side's full colour, every other place in the plain base. One flat colour: raw speaker counts rank our coverage, so they
 * never shade a place. The left column's row stays the Comments row (same counts, same swatches).
 */
export function spokePaint(
  d: TopicQuestionReadings | null | undefined,
  side: SpokeSide,
  o: { subject: string; restrict: boolean; baseIds?: readonly string[]; base?: string },
): LayerPaint | null {
  if (!d?.available || d.sides_comparable !== true) return null
  const base = o.base ?? LAYER_BASE
  const color = readingColor(side, false, o.restrict)
  const onMap = o.baseIds ? new Set(o.baseIds) : undefined
  const hit = spokeAreas(d, side, onMap)
  const fills = new Map(hit.map((a) => [a.area_id, color] as const))
  const anyBase = (o.baseIds ?? []).some((id) => !fills.has(id))
  return {
    layer: 'spoke',
    fills,
    legend: spokeKey(side, { color, base, anySpoke: fills.size > 0, anyBase }),
    line: (a) => spokeAreaLine(a, side),
    headline: (place) => spokeHeadline({ side, place, level: d.area_level, count: hit.length }),
    basis: () => spokeBasis(side),
    kpi: (place, counts) => sidesKpi({ place, counts, comparable: true, restrict: o.restrict })!,
  }
}

/** #3179's row in votes: passed and failed, each with its swatch; a place with no decided vote read shows "—". */
export function votesKpi(place: string, counts: Partial<ReadCounts> | null | undefined, subject: string): SidesKpi {
  const read = decidedVotes(counts) > 0
  const p = read ? n0(counts?.votes_passed) : null
  const f = read ? n0(counts?.votes_failed) : null
  return {
    place,
    read,
    for: null,
    against: null,
    both: null,
    forColor: VOTE_COLORS.passed,
    againstColor: VOTE_COLORS.failed,
    heading: read ? `Votes on ${subject} we read in ${place}:` : `No vote on ${subject} read in ${place} yet`,
    cells: [
      // No colour without data (AGENTS.md): a swatch only beside a count the map draws.
      { key: 'passed', value: p, label: 'passed', color: (p ?? 0) > 0 ? VOTE_COLORS.passed : null },
      { key: 'failed', value: f, label: 'failed', color: (f ?? 0) > 0 ? VOTE_COLORS.failed : null },
    ],
    words: read ? `In the meetings we read in ${place}, ${votesClause(counts ?? {}, subject)}.` : `We haven't read a vote on ${subject} in ${place} that passed or failed yet.`,
  }
}

/** #3179's row in divergence: meetings where officials went against the public, took the same side, and both took a side. */
export function divergenceKpi(place: string, counts: Partial<ReadCounts> | null | undefined): SidesKpi {
  const both = n0(counts?.both_sided_meetings)
  const read = both > 0
  const v = (x: number | null | undefined) => (read ? n0(x) : null)
  return {
    place,
    read,
    for: null,
    against: null,
    both: null,
    forColor: AGREE_COLORS.same,
    againstColor: AGREE_COLORS.divergent,
    heading: read ? `Meetings in ${place} where officials and the public both took a side:` : `No meeting read in ${place} where both took a side`,
    cells: [
      { key: 'divergent', value: v(counts?.divergent_meetings), label: 'officials against', color: n0(counts?.divergent_meetings) > 0 ? AGREE_COLORS.divergent : null },
      { key: 'same', value: v(counts?.same_side_meetings), label: 'same side', color: n0(counts?.same_side_meetings) > 0 ? AGREE_COLORS.same : null },
      { key: 'both', value: read ? both : null, label: 'in all', color: null },
    ],
    words: read
      ? `In the ${meetingsWord(both)} we read in ${place} where officials and the public both took a side, officials went against the public in ${fmt(n0(counts?.divergent_meetings))} and took the same side in ${fmt(n0(counts?.same_side_meetings))}.`
      : `We haven't read a meeting in ${place} where officials and the public both took a side.`,
  }
}

// --- The hover card's evidence ----------------------------------------------------------------------------------------

/** One vote as the hover card shows it: the item, the outcome and tally, and our meeting page at the vote's second. */
export interface VoteEvidence {
  video_id: string
  item: string
  /** "Passed, 7 to 0" / "Passed (no tally heard)" / "Continued". */
  outcome: string
  movers: string | null
  jurisdiction_name: string | null
  start_seconds: number | null
  meeting_href: string | null
}

const OUTCOME_WORDS: Record<string, string> = {
  passed: 'Passed',
  failed: 'Failed',
  continued: 'Put off to a later meeting',
  tabled: 'Tabled',
  withdrawn: 'Withdrawn',
  no_vote: 'No vote taken',
  unclear: 'Outcome unclear',
}

export function voteEvidence(a: Pick<ReadArea, 'votes'> | null | undefined): VoteEvidence[] {
  return (a?.votes ?? []).map((v) => {
    const word = OUTCOME_WORDS[v.result ?? ''] ?? 'Outcome unclear'
    const tally = v.ayes != null && v.nays != null ? `, ${fmt(v.ayes)} to ${fmt(v.nays)}${v.abstain ? ` (${fmt(v.abstain)} abstaining)` : ''}` : v.result === 'passed' || v.result === 'failed' ? ' (no tally heard)' : ''
    const movers = [v.motion_by ? `moved by ${v.motion_by}` : '', v.second_by ? `seconded by ${v.second_by}` : ''].filter(Boolean).join(', ')
    const id = v.video_id?.trim()
    return {
      video_id: v.video_id,
      item: [v.item_title?.trim() || 'An item', v.citation?.trim() ? `(${v.citation.trim()})` : ''].filter(Boolean).join(' '),
      outcome: `${word}${tally}`,
      movers: movers ? movers.charAt(0).toUpperCase() + movers.slice(1) : null,
      jurisdiction_name: v.jurisdiction_name ?? null,
      start_seconds: v.start_seconds ?? null,
      meeting_href: readMeetingHref(id, v.start_seconds),
    }
  })
}

/** The divergence card's quotes: the public's and the officials' from the area's divergent meetings, with who spoke. */
export const divergenceQuotes = (a: Pick<ReadArea, 'divergence_quotes'> | null | undefined): ReadQuote[] => a?.divergence_quotes ?? []

/**
 * The national map's `stance` prop under a votes or divergence layer: one entry per state with reads, carrying only the
 * layer's hover line (`readingNote`) and no side, so nothing is drawn teal or red; the colours come from `paint.fills`.
 */
export function layerStance(d: TopicQuestionReadings | null | undefined, paint: LayerPaint): StateStance[] | undefined {
  if (!d?.available || d.area_level !== 'state') return undefined
  return (d.areas ?? []).map((a) => ({
    state_code: a.area_id,
    meetings: a.meetings_found ?? 0,
    speakers_for: 0,
    speakers_against: 0,
    speakers_neutral: 0,
    speakers_question: 0,
    silent_meetings: 0,
    disagreement_meetings: 0,
    readingFill: null,
    readingThin: false,
    readingSquares: null,
    readingNote: paint.line(a),
    readingDivergent: false,
    readingNotChecked: false,
  }))
}
