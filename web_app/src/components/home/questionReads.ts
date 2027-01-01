// The home topic map's Comments layer from the checked Claude meeting reads (#3077), never Jev (#3044). Pure: the API's
// counts in, the shared colour rule's inputs and the plain words out, so the rule and the words are tested without a map.
//
// The colour rule is the one every map uses (readingKey.readingFill, map-colour-rule.md): an area is teal or red only where
// its meetings were read and the public took a side on the question shown; with fewer than POSITION_FLOOR such meetings, and
// all on one side, the colour is lighter; a split stays uncoloured. Every other area is shaded by the map's own count of its
// meetings on the topic (#3176: the card's count, never the reads' meetings_found).

import type { ReadArea, ReadCounts, ReadQuote, TopicQuestionReadings } from '../../api/questionReadings'
import type { TopicCaptionFacts } from '../../api/topics'
import type { StateQuote, StateStance } from './StoryStatesMap'
import type { LegendItem } from '../chart/ChartFrame'
import { sideReasonsView, type ReasonsData, type SideReasonsView } from './sideReasons'
import { DISAGREEMENT_FLOOR, DIVIDED_COLOR, DIVIDED_FLOOR, DIVIDED_LABEL, DIVIDED_MIN_RESIDENTS, POSITION_FLOOR, READING_WORDS, readingColor, disagreementShare, readingDivided, tooFewToCall, readingSquareCounts, readingThin, shownFill, type AreaReading, type SideWords } from './readingKey'
import { areaMeasure, type AreaMeasure } from './shapeMeasure'
import { shareBasis } from './shapeMeasure'
import { readMeetingHref } from '../../lib/meetingHref'

const fmt = (n: number) => n.toLocaleString('en-US')
const meetingsWord = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`

/** Meetings where the public took a side on the question: for only, against only, or both ways. */
export const sidedMeetings = (c: Partial<Pick<ReadCounts, 'public_for' | 'public_against' | 'public_both'>>): number =>
  Math.max(0, c.public_for ?? 0) + Math.max(0, c.public_against ?? 0) + Math.max(0, c.public_both ?? 0)

/**
 * One area's reads as the shared rule's input. `read` is the meetings read; for / against / split are the meetings where
 * the public took only that side / both. The reads are checked (every quote verbatim in the transcript), so they are
 * publishable; the floors in readingFill still decide full colour, lighter colour or none.
 */
export function readsAreaReading(c: ReadCounts): AreaReading {
  const read = Math.max(0, c.meetings_read ?? 0)
  const f = Math.max(0, c.public_for ?? 0)
  const a = Math.max(0, c.public_against ?? 0)
  const both = Math.max(0, c.public_both ?? 0)
  const people = (v: number | null | undefined) => (typeof v === 'number' ? Math.max(0, v) : null)
  return { read, for: f, against: a, split: both, silent: Math.max(0, read - f - a - both), peopleFor: people(c.public_speakers_for), peopleAgainst: people(c.public_speakers_against), publishable: true, publishReason: null }
}

/** The counts `disagreementShare` reads, from the API's read counts. */
const readsCountsOf = (c: Partial<ReadCounts>) => ({ for: Math.max(0, c.public_for ?? 0), against: Math.max(0, c.public_against ?? 0), split: Math.max(0, c.public_both ?? 0), peopleFor: c.public_speakers_for, peopleAgainst: c.public_speakers_against })

/**
 * The side an area is drawn with, or null (shaded by its meetings). Only one question at a time can colour a side.
 * #3346: 'neutral' is Divided here: the public took both sides in the area (see `readingDivided`), drawn in `DIVIDED_COLOR`.
 */
export function readsFill(c: ReadCounts, comparable: boolean): 'for' | 'against' | 'neutral' | null {
  if (!comparable) return null
  const r = readsAreaReading(c)
  if (r.read > 0 && readingDivided(r)) return 'neutral'
  const f = shownFill(r)
  return f === 'for' || f === 'against' ? f : null
}

/** A county's measure for the shared county fill: its side, or Divided (#3346) whole and never split into squares. */
export function readsMeasure(r: AreaReading): AreaMeasure {
  const m = areaMeasure(r, 'exclude')
  if (!(r.read > 0 && readingDivided(r))) return m
  return { ...m, fill: 'neutral', thin: false, squares: null, divided: true, sided: r.for + r.against + r.split }
}

/** The two sides of the question shown in plain words (#3346), or null where the reading has none (All questions, an old response). */
/**
 * #3481: a side's words after a count of people, as a phrase: "5 want the project", "13 against the project" (the seed's
 * labels are written for a key: "Wants the project"). Lower-cases the first letter and makes a leading "Wants" or
 * "Supports" agree with a plural; other words ("Approve the permit", "Keep the limit") already read as a plural.
 */
export function peopleSideLabel(label: string): string {
  const t = label.trim()
  if (!t) return t
  const lower = t.charAt(0).toLowerCase() + t.slice(1)
  return lower.replace(/^(want|support|oppose|favor)s\b/, '$1')
}

export function sideWordsOf(d: TopicQuestionReadings | null | undefined, question: string | null | undefined): SideWords | null {
  if (!d?.sides_comparable || !question) return null
  const q = (d.questions ?? []).find((x) => x.slug === question)
  const f = q?.for_label?.trim()
  const a = q?.against_label?.trim()
  return f && a ? { for: f, against: a } : null
}

/** The drilled state's counties that carry a reading of their own (county geoid -> reading). Empty under All questions. */
export function readsCountyReadings(d: TopicQuestionReadings | null | undefined): Map<string, AreaReading> {
  const out = new Map<string, AreaReading>()
  if (!d?.available || !d.sides_comparable || d.area_level !== 'county') return out
  for (const a of d.areas ?? []) if ((a.meetings_read ?? 0) > 0) out.set(a.area_id, readsAreaReading(a))
  return out
}

/**
 * The national map's `stance` prop from the reads by state (the shape `topicStanceForMap` gives a v4 reading): undefined while
 * none is loaded and where no state is coloured (All questions, or no state's public took a side), so the map shades states by
 * their meetings; one entry per read state otherwise.
 */
export function readsStance(d: TopicQuestionReadings | null | undefined, subject: string): StateStance[] | undefined {
  if (!d) return undefined
  if (!d.available || !d.sides_comparable || d.area_level !== 'state') return undefined
  // #3077 ("One thing at a time"): with no state coloured, the national map shades every state by its meetings instead.
  if (!(d.areas ?? []).some((a) => readsFill(a, true) != null)) return undefined
  const out: StateStance[] = []
  for (const a of d.areas ?? []) {
    const r = readsAreaReading(a)
    if (r.read <= 0) continue
    const divided = readingDivided(r)
    const fill = divided ? ('neutral' as const) : shownFill(r)
    const sided = fill != null
    out.push({
      state_code: a.area_id,
      meetings: a.meetings_found ?? 0,
      speakers_for: sided ? r.for : 0,
      speakers_against: sided ? r.against : 0,
      speakers_neutral: sided ? r.split : 0,
      speakers_question: 0,
      silent_meetings: r.silent,
      disagreement_meetings: 0,
      readingFill: fill,
      readingThin: divided ? false : readingThin(r),
      readingSquares: divided ? null : readingSquareCounts(r, 'exclude'),
      readingNote: readsAreaLine(a, true, subject),
      readingDivergent: false,
      readingNotChecked: false,
    })
  }
  return out
}

/**
 * #3408: the drilled state's own row of the states' stance, from the state's read alone (its `totals`), so a drilled map
 * picks counties, the state as one shape, or the towns without waiting for the national read. The same colour rule as
 * `readsStance`; null when the read is not this state's, not comparable, found no meeting read, or found no side.
 */
export function drilledStateStance(d: TopicQuestionReadings | null | undefined, stateCode: string | null): StateStance | null {
  if (!d || !stateCode || d.state_code !== stateCode) return null
  if (!d.available || !d.sides_comparable || d.area_level !== 'county') return null
  const r = readsAreaReading(d.totals)
  if (r.read <= 0) return null
  const divided = readingDivided(r)
  const fill = divided ? ('neutral' as const) : shownFill(r)
  // Like `readsStance`, a state with no side is no row: the map then shades it by its meetings, as before.
  if (fill == null) return null
  const sided = true
  return {
    state_code: stateCode,
    meetings: d.totals.meetings_found ?? 0,
    speakers_for: sided ? r.for : 0,
    speakers_against: sided ? r.against : 0,
    speakers_neutral: sided ? r.split : 0,
    speakers_question: 0,
    silent_meetings: r.silent,
    disagreement_meetings: 0,
    readingFill: fill,
    readingThin: divided ? false : readingThin(r),
    readingSquares: divided ? null : readingSquareCounts(r, 'exclude'),
    readingNote: null,
    readingDivergent: false,
    readingNotChecked: false,
  }
}

/**
 * #3408: the drilled map's states: the national rows (other states' colours, once the national read is in) with the
 * drilled state's row taken from its own read. The national row's hover words are kept; its colour never decides the
 * drilled state's. With no national rows yet, the drilled state's own row alone.
 */
export function withDrilledState(national: StateStance[] | undefined, own: StateStance | null, stateCode: string | null): StateStance[] | undefined {
  if (!stateCode || !own) return national
  const prior = (national ?? []).find((s) => s.state_code === stateCode)
  const row: StateStance = { ...own, readingNote: prior?.readingNote ?? own.readingNote }
  return [...(national ?? []).filter((s) => s.state_code !== stateCode), row]
}

/**
 * #3179 (owner, 11 Dec 2026: "some kind of kpi for the counts that are green and red on the left based on what is selected
 * national or state"): the left column's sides row. The meetings where the public took a side on the question shown, for
 * only, against only, or both ways, for one place: the national reads' totals, a hovered state's row, the drilled state's
 * totals or a hovered county's row. They are the same counts the plain-words line over the map prints (`readsHeadline`,
 * `readsAreaLine`), coloured with the map's own swatches (`readingColor`: on a restrict question "for" is red).
 */
export interface SidesKpi {
  /** The place the counts are for ("Alabama", "Jefferson County"). */
  place: string
  /** True when at least one meeting there was read; false: the counts are unknown ("—"), never 0. */
  read: boolean
  for: number | null
  against: number | null
  both: number | null
  /** #3286: people who spoke (per meeting, so one who spoke at two meetings counts twice); null where unread or not given: "—". */
  speakersFor?: number | null
  speakersAgainst?: number | null
  /** #3286: the ⓘ's text for the people-who-spoke row (meeting counts, the double count, what the colours use). */
  basis?: string
  /** #3346: the question's two sides in plain words ("Wants it here", "Not here"); absent, the row says "spoke for" and "spoke against". */
  forLabel?: string
  againstLabel?: string
  /** The map's colour for "for" and for "against" on this question. */
  forColor: string
  againstColor: string
  /** The row as one sentence, for its title and screen readers. */
  words: string
  /** #3400: meetings were read here and no resident took a side on this question: the row is one plain line, never zeros. */
  noSide?: boolean
  /** #3195: another Compare layer's row (votes, divergence): its own heading and cells in place of for / against / both. */
  heading?: string
  cells?: { key: string; value: number | null; label: string; color: string | null }[]
  /** #3307: the toggle on the two speaker counts and the quotes behind the filter (absent: no toggle). */
  spokeControl?: SpokeControl
  /** #3497: the question shown, in plain words (the reads' `question_label`), so "5 want it here" says what "it" is. */
  question?: string
  /** #3566: "Why people were against / for" for the same place, or null when nothing was tagged there. */
  reasons?: SideReasonsView | null
  /** #4566: the meetings read in this place, the base the row's counts come from (null where none was read). */
  meetingsRead?: number | null
}

/** #3307: what the sides row needs to make "spoke for" / "spoke against" buttons and list the quotes of the one pressed. */
export interface SpokeControl {
  spoke: SpokeSide | null
  onSpoke: (next: SpokeSide | null) => void
  /** The checked public quotes of both sides in the row's scope (the list keeps the pressed side's). */
  quotes: ReadQuote[]
}

/**
 * #3497: the row with the question it counts, read as a question ("Approve the proposed location …?"; the reads' label is
 * a lower-case phrase); none on the votes or divergence rows, which have their own heading.
 */
export function withQuestion(kpi: SidesKpi | null, label: string | null | undefined): SidesKpi | null {
  const t = label?.trim()
  if (!kpi || !t || kpi.cells) return kpi
  const q = `${t.charAt(0).toUpperCase()}${t.slice(1)}${/[?.!]$/.test(t) ? '' : '?'}`
  return { ...kpi, question: q }
}

/** The row with its spoke toggle; none where the row isn't the people-who-spoke row (votes, divergence, All questions). */
export function withSpokeControl(kpi: SidesKpi | null, ctl: SpokeControl | null | undefined): SidesKpi | null {
  return kpi && ctl && !kpi.cells ? { ...kpi, spokeControl: ctl } : kpi
}

/** #3933: the ⓘ's credit where some of the counts come from Open Publica's summaries (the API's `includes_openpublica`). */
export const OPENPUBLICA_NOTE =
  'Some of these come from Open Publica (openpublica.com): AI read its summaries of what residents said, not the recordings, and may have some wrong. Each comment there counts as one person, even where it sums up many speakers.'

/** #3400: the one line that replaces a row of zeros. */
export const NO_SIDE_LINE = 'Residents took no side on this topic in the meetings we read here.'

/**
 * #3400: the topic's questions where residents took a side in the current scope, from the API's `sided_by_question`.
 * Absent (an older API): every question, as before. An asked question that has no side stays listed (its link stays valid),
 * but only while some other question has one: with none, the menu is gone.
 */
export function sidedQuestions<Q extends { slug: string }>(questions: readonly Q[], sidedBy: Record<string, number> | null | undefined, asked?: string | null): Q[] {
  if (!sidedBy) return [...questions]
  if (!Object.values(sidedBy).some((n) => n > 0)) return []
  return questions.filter((q) => (sidedBy[q.slug] ?? 0) > 0 || q.slug === asked)
}

/**
 * The sides row for one place, or null where there is nothing to show: under All questions (the questions point different
 * ways, so the map draws no side either) and while the reads are not in. A place with no meeting read gets "—", not 0.
 */
export function sidesKpi(o: { place: string; counts: Partial<ReadCounts> | null | undefined; comparable: boolean; restrict: boolean; sideWords?: SideWords | null; reasons?: ReasonsData | null; problem?: string | null; questionKind?: 'general' | 'decision' | null }): SidesKpi | null {
  if (!o.comparable) return null
  const c = o.counts
  const read = (c?.meetings_read ?? 0) > 0
  const n = (v: number | null | undefined) => (read ? Math.max(0, v ?? 0) : null)
  const k = { for: n(c?.public_for), against: n(c?.public_against), both: n(c?.public_both) }
  const ns = (v: number | null | undefined) => (read && typeof v === 'number' ? Math.max(0, v) : null)
  const speakersFor = ns(c?.public_speakers_for)
  const speakersAgainst = ns(c?.public_speakers_against)
  const basis = read
    ? `${speakersAgainst == null || speakersFor == null ? 'We have not counted the residents who took a side here yet. ' : `${fmt(speakersAgainst)} residents spoke against it and ${fmt(speakersFor)} spoke for it, in the meetings we read in ${o.place}. `}Residents count each person once per meeting, so a person who spoke at two meetings counts twice. A meeting counts as for, against or both by the sides its residents took: for it in ${meetingsWord(k.for!)}, against it in ${meetingsWord(k.against!)} and both ways in ${meetingsWord(k.both!)}. The map says Divided from the number of residents: the smaller side is ${Math.round(DIVIDED_FLOOR * 100)}% or more of at least ${DIVIDED_MIN_RESIDENTS} residents who took a side. Otherwise its colour is the side most of those meetings took, or most residents where the meetings don't settle it.${c?.includes_openpublica ? ` ${OPENPUBLICA_NOTE}` : ''}`
    : ''
  const words = read
    ? `In the meetings we read in ${o.place}, the public spoke for it in ${fmt(k.for!)}, against it in ${fmt(k.against!)} and both ways in ${fmt(k.both!)}.`
    : `We haven't read any meetings in ${o.place} yet.`
  const noSide = read && (k.for ?? 0) + (k.against ?? 0) + (k.both ?? 0) === 0 && (speakersFor ?? 0) + (speakersAgainst ?? 0) === 0
  return {
    place: o.place,
    read,
    meetingsRead: read ? Math.max(0, c?.meetings_read ?? 0) : null,
    ...(noSide ? { noSide: true } : {}),
    ...k,
    speakersFor,
    speakersAgainst,
    basis,
    ...(o.sideWords ? { forLabel: o.sideWords.for, againstLabel: o.sideWords.against } : {}),
    forColor: readingColor('for', false, o.restrict),
    againstColor: readingColor('against', false, o.restrict),
    words,
    // #3566: the reasons for the same place, in the same colours as the counts.
    reasons: read
      ? sideReasonsView({ data: o.reasons, comparable: o.comparable, forColor: readingColor('for', false, o.restrict), againstColor: readingColor('against', false, o.restrict), sideWords: o.sideWords, speakersFor, speakersAgainst, problem: o.problem, questionKind: o.questionKind ?? null })
      : null,
  }
}

/** The national map's sides row: the reads' totals, or the hovered state's own row (none read there: "—"). */
export function nationalSidesKpi(d: TopicQuestionReadings | null | undefined, hoverCode: string | null, hoverName: string | null, restrict: boolean, sideWords: SideWords | null = null): SidesKpi | null {
  if (!d?.available || d.area_level !== 'state') return null
  const comparable = d.sides_comparable === true
  if (!hoverCode) return sidesKpi({ place: readsNationalPlace(d), counts: d.totals, comparable, restrict, sideWords, reasons: d, problem: d.problem_statement, questionKind: d.question_kind ?? null })
  const area = (d.areas ?? []).find((a) => a.area_id === hoverCode)
  return sidesKpi({ place: area?.name ?? hoverName ?? hoverCode, counts: area ?? null, comparable, restrict, sideWords, reasons: area ?? null, problem: d.problem_statement, questionKind: d.question_kind ?? null })
}

/** "the public spoke for it in 1, against it in 2 and both ways in 2" (only the parts that are there). */
function sidesWords(c: ReadCounts): string {
  const parts = [
    (c.public_for ?? 0) > 0 ? `for it in ${fmt(c.public_for!)}` : '',
    (c.public_against ?? 0) > 0 ? `against it in ${fmt(c.public_against!)}` : '',
    (c.public_both ?? 0) > 0 ? `both ways in ${fmt(c.public_both!)}` : '',
  ].filter(Boolean)
  if (parts.length <= 1) return parts.join('')
  return `${parts.slice(0, -1).join(', ')} and ${parts[parts.length - 1]}`
}

/** An area's hover line, from its own reads: what was read and what sides the public took. Never a guess. */
export function readsAreaLine(c: ReadCounts, comparable: boolean, subject: string): string {
  // The meetings read count every read at these governments, whatever it was about (each read answers every question),
  // so the plain words give the sides only; the ⓘ gives how many were read (#3077), next to the map's own count (#3176).
  if ((c.meetings_read ?? 0) <= 0) return "We haven't read any meetings here yet."
  const sided = sidedMeetings(c)
  if (sided <= 0) return comparable ? 'The public took no side on this question in the meetings we read here.' : `The public took no side on any question on ${subject} in the meetings we read here.`
  if (!comparable) return `The public took a side on a question on ${subject} in ${meetingsWord(sided)} we read here.`
  return `In the meetings we read here, the public spoke ${sidesWords(c)}.`
}

/**
 * The plain-words headline over the map (AGENTS.md "Plain words up front"): what the reads show for the place. It claims a
 * lean only where the shared rule would colour the place in full (at least POSITION_FLOOR meetings where the public took a
 * side, and more than half on one side); below that it says the plain count and that it is too few to say.
 */
export function readsHeadline(o: { place: string; subject: string; counts: ReadCounts | null | undefined; comparable: boolean; questionLabel?: string | null; sideWords?: SideWords | null }): string {
  const text = headlineText(o)
  return text.charAt(0).toUpperCase() + text.slice(1)
}

/** #3346: the 20% line, shared with the map's Divided colour (`readingKey`). */
export { DISAGREEMENT_FLOOR }

/**
 * The smaller side's share of the residents who took a side (#3747), or null where nobody did. Without counted residents it
 * is the share of the sided meetings, a meeting where both sides spoke counting on both: 5 against, 1 for, 3 both: 4 of 9.
 */
export function minoritySide(c: Partial<Pick<ReadCounts, 'public_for' | 'public_against' | 'public_both' | 'public_speakers_for' | 'public_speakers_against'>>): { share: number; smaller: number; sided: number; basis: 'residents' | 'meetings' } | null {
  // #3747: the share is `disagreementShare`'s (residents who took a side, else the sided meetings), the one the map draws.
  return disagreementShare({
    for: Math.max(0, c.public_for ?? 0),
    against: Math.max(0, c.public_against ?? 0),
    split: Math.max(0, c.public_both ?? 0),
    peopleFor: c.public_speakers_for,
    peopleAgainst: c.public_speakers_against,
  })
}

/** "5 meetings Not here, 1 Wants it here, 3 both": the sides' own words, the larger first, only the parts that are there. */
export function sideCountsWords(c: Partial<Pick<ReadCounts, 'public_for' | 'public_against' | 'public_both'>>, w?: SideWords | null): string {
  const f = Math.max(0, c.public_for ?? 0)
  const a = Math.max(0, c.public_against ?? 0)
  const b = Math.max(0, c.public_both ?? 0)
  const parts = [
    // #3519: the seed's key labels ("Against the project") read lower case and plural after a count.
    { n: a, text: w?.against ? peopleSideLabel(w.against) : 'against it' },
    { n: f, text: w?.for ? peopleSideLabel(w.for) : 'for it' },
    { n: b, text: 'both' },
  ]
    .filter((p) => p.n > 0)
    .sort((x, y) => y.n - x.n)
  return parts.map((p, i) => `${fmt(p.n)}${i === 0 ? ` ${p.n === 1 ? 'meeting' : 'meetings'}` : ''} ${p.text}`).join(', ')
}

const lowerFirst = (t: string) => (/^[A-Z][a-z]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t)

/** The place the national map's reads speak for: the states read, by name (up to three), never "the United States". */
export function readsNationalPlace(d: TopicQuestionReadings | null | undefined): string {
  const names = (d?.areas ?? []).filter((a) => (a.meetings_read ?? 0) > 0).map((a) => a.name ?? a.area_id)
  if (names.length === 0) return 'the United States'
  if (names.length <= 3) return names.length === 1 ? names[0]! : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`
  // #4566: "in the 120 meetings we read in 5 states", never "in the meetings we read in the 5 states we read".
  return `${names.length} states`
}

function headlineText(o: { place: string; subject: string; counts: ReadCounts | null | undefined; comparable: boolean; questionLabel?: string | null; sideWords?: SideWords | null }): string {
  const c = o.counts
  const read = c?.meetings_read ?? 0
  if (!c || read <= 0) return `We haven't read any meetings on ${o.subject} in ${o.place} yet.`
  const sided = sidedMeetings(c)
  const inRead = `in the ${meetingsWord(read)} we read in ${o.place}`
  if (!o.comparable) {
    return sided > 0
      ? `${inRead}, the public took a side on a question on ${o.subject} in ${fmt(sided)}. Pick a question to see which way.`
      : `${inRead}, the public took no side on any question on ${o.subject}.`
  }
  if (sided <= 0) return `${inRead}, the public took no side on this question.`
  const spoke = `the public spoke ${sidesWords(c)}`
  if (sided < POSITION_FLOOR || tooFewToCall(readsCountsOf(c))) return `${inRead}, ${spoke}. Too few to say which way most residents who spoke went.`
  // #3346 (owner: "I need the map to show disagreement"): a one-sided question is not a debate, so the headline says so
  // instead of "Most were for it: 15 of 15"; with real disagreement it names both sides in the question's own words.
  // Question labels are verb phrases ("allow a data center at …"), so they read as "whether to …".
  const q = o.questionLabel?.trim() ? `whether to ${lowerFirst(o.questionLabel.trim())}` : 'this question'
  const minority = minoritySide(c)
  // #4029: an Open Publica comment counts once however many people it sums up (one covers "over 30 speakers" for fluoride),
  // so the counts can't prove that hardly anyone, or only a few, disagreed: give them and say what they are.
  if (minority && minority.share < DIVIDED_FLOOR && minority.basis === 'residents' && c.includes_openpublica) {
    const [f, a] = [c.public_speakers_for ?? 0, c.public_speakers_against ?? 0]
    const sides = f > a ? `${fmt(f)} for and ${fmt(a)} against` : `${fmt(a)} against and ${fmt(f)} for`
    return `on ${q}, we counted ${sides} ${inRead}. Some of these sum up many speakers, so they don't show how many people were on each side.`
  }
  if (minority && minority.share < DISAGREEMENT_FLOOR) {
    // #3747: the counts say which way they agreed (33 for and 211 against reads as agreement only once the sides are named).
    const [f, a] = [c.public_speakers_for ?? 0, c.public_speakers_against ?? 0]
    const which = minority.basis === 'residents' ? `: ${f > a ? `${fmt(f)} for and ${fmt(a)} against` : `${fmt(a)} against and ${fmt(f)} for`}` : ''
    return `hardly anyone disagreed about ${q} ${inRead}${which}.`
  }
  // #3747 (owner, 2026-12-15): from 20% up to 30% the place is not Divided, but someone did disagree: name the larger side.
  if (minority && minority.share < DIVIDED_FLOOR) {
    const larger = minority.basis === 'residents' ? ((c.public_speakers_for ?? 0) > (c.public_speakers_against ?? 0) ? 'for' : 'against') : ((c.public_for ?? 0) > (c.public_against ?? 0) ? 'for' : 'against')
    const [big, small] = larger === 'for' ? ['for', 'against'] : ['against', 'for']
    const bigN = minority.basis === 'residents' ? Math.max(c.public_speakers_for ?? 0, c.public_speakers_against ?? 0) : Math.max(c.public_for ?? 0, c.public_against ?? 0) + (c.public_both ?? 0)
    const most = minority.basis === 'residents' ? `most residents spoke ${big} it` : `most meetings had people ${big} it`
    return `on ${q}, ${most} ${inRead}: ${fmt(bigN)} ${big} and ${fmt(minority.smaller)} ${small}.`
  }
  // #4566 (#4493: no verdict for a whole place): the residents who spoke were divided, in the meetings we read.
  return `${inRead}, residents who spoke were divided on ${q}: ${sideCountsWords(c, o.sideWords)}.`
}

/**
 * What the ⓘ says, one plain sentence per bullet (#3194): how many meetings we listened to, what a colour means, how the
 * rest are shaded, and that quotes are checked.
 *
 * #3176: the screen has one count of meetings on the topic, the card's, which the map draws too (its meetings KPI, county
 * hover line and shading, all `topic_meeting_year`). The ⓘ never prints a second total (the reads' `meetings_found`), and it
 * never says "read R of N": a meeting read can be outside that count (Pass 2 found the topic where the transcript count
 * didn't, or the data-centers count left the meeting out), so R is stated on its own. `mapMeetings` is the map's count for
 * the same place (the drilled state, the hovered county); null leaves that sentence out (the national ⓘ, or still loading).
 */
export function readsBasis(o: {
  place: string
  subject: string
  counts: Partial<Pick<ReadCounts, 'meetings_read' | 'public_for' | 'public_against' | 'public_both' | 'public_speakers_for' | 'public_speakers_against' | 'includes_openpublica'>> | null | undefined
  /** #3346: the question's sides in plain words, for the counts behind the headline. */
  sideWords?: SideWords | null
  mapMeetings?: number | null
  comparable: boolean
  questionLabel?: string | null
  /** #3202: the place's own counts behind its share (meetings on the topic, recorded meetings); null leaves them out. */
  share?: { topic: number; recorded: number | null } | null
  /** #3202: true when the map fell back to the raw count (no recorded-meeting totals served): the ⓘ says so. */
  counted?: boolean
}): string {
  const read = Math.max(0, o.counts?.meetings_read ?? 0)
  // #3194 (owner, 2026-12-11: "too much and complicated for regular people"): four plain sentences, everyday words. The
  // map's own meeting count (`mapMeetings`) is on the map already; the ⓘ doesn't explain how the two counts differ.
  const lines = [
    read > 0
      ? // #3933: where Open Publica's summaries are part of the counts, not every meeting was listened to.
        o.counts?.includes_openpublica
        ? `We've been through ${meetingsWord(read)} about ${o.subject} in ${o.place} so far. ${OPENPUBLICA_NOTE}`
        : `We've listened to ${meetingsWord(read)} about ${o.subject} in ${o.place} so far.`
      : `We haven't listened to any meetings about ${o.subject} in ${o.place} yet.`,
    o.comparable && o.questionLabel
      ? `A place is coloured by which way the public leaned at its meetings on: ${o.questionLabel} (a lighter colour means fewer than ${POSITION_FLOOR} meetings).`
      : `Pick a question to see where the public was for or against it.`,
    // #3346: the counts behind the headline, and the 20% line it uses to say nobody disagreed.
    o.comparable ? disagreementBasis(o.counts, o.sideWords) : '',
    // #3202: the shading is the share of recorded meetings, never the raw count (the measure, years, floor and counts).
    shareBasis(o.subject, { place: o.place, topic: o.share?.topic ?? null, recorded: o.share?.recorded ?? null, counted: o.counted }),
    `Every quote is checked word for word against the meeting recording.`,
  ]
  return lines.filter(Boolean).join(' ')
}

/** #3346: the meetings where the public took a side, by side, and why the headline calls the question one-sided or divided. */
function disagreementBasis(c: Partial<Pick<ReadCounts, 'public_for' | 'public_against' | 'public_both' | 'public_speakers_for' | 'public_speakers_against' | 'includes_openpublica'>> | null | undefined, w?: SideWords | null): string {
  const m = c ? minoritySide(c) : null
  if (!c || !m) return ''
  const pct = Math.round(DISAGREEMENT_FLOOR * 100)
  // #3747: the line is on the residents who took a side where we counted them; the meetings are the fallback.
  if (m.basis === 'residents' && c.includes_openpublica) return `We counted ${fmt(Math.max(c.public_speakers_for ?? 0, 0))} for and ${fmt(Math.max(c.public_speakers_against ?? 0, 0))} against.`
  if (m.basis === 'residents') return `${fmt(m.sided)} residents took a side: ${fmt(Math.max(c.public_speakers_for ?? 0, 0))} for and ${fmt(Math.max(c.public_speakers_against ?? 0, 0))} against. We say hardly anyone disagreed when the smaller side is under ${pct}% of the residents who took a side, and divided when it is ${Math.round(DIVIDED_FLOOR * 100)}% or more.`
  return `Of the ${meetingsWord(m.sided)} where the public took a side: ${sideCountsWords(c, w)}. We say hardly anyone disagreed when the smaller side, counting a meeting where people spoke both ways on each side, is under ${pct}% of them, and divided when it is ${Math.round(DIVIDED_FLOOR * 100)}% or more.`
}

/** A county's quotes as the hover card's passages: verbatim, with the second they start at and our meeting page there. */
export interface ReadPassage {
  video_id: string
  youtube_id: string | null
  video_url: string | null
  start_seconds: number | null
  excerpt: string
  side: 'for' | 'against'
  speaker_display_name: string | null
  /** Who spoke: `public` or `official` (#3195: the divergence card names which). */
  speaker_group: string | null
  jurisdiction_name: string | null
  /** Our meeting page at the quoted second (#3069); null when the quote has no video_id (#3161). */
  meeting_href: string | null
}

const YOUTUBE_ID = /^[A-Za-z0-9_-]{11}$/

export function readsPassages(area: Pick<ReadArea, 'quotes'> | null | undefined): ReadPassage[] {
  return (area?.quotes ?? []).map((q: ReadQuote) => ({
    video_id: q.video_id,
    youtube_id: YOUTUBE_ID.test(q.video_id) ? q.video_id : null,
    video_url: q.video_url ?? null,
    start_seconds: q.start_seconds ?? null,
    excerpt: q.quote,
    side: q.side,
    speaker_display_name: q.speaker_display ?? null,
    speaker_group: q.speaker_group ?? null,
    jurisdiction_name: q.jurisdiction_name ?? null,
    meeting_href: readMeetingHref(q.video_id, q.start_seconds),
  }))
}

/**
 * #3077 (CLAUDE.md, ChartFrame rule: the legend names only the colours drawn): the county key's side rows kept only where a
 * county is drawn in that colour. The "Lighter" row becomes one row per lighter colour drawn, naming its side.
 */
export function readsDrawnKey(items: readonly LegendItem[], drawn: ReadonlySet<string>, restrict: boolean): LegendItem[] {
  const lightFor = readingColor('for', true, restrict)
  const lightAgainst = readingColor('against', true, restrict)
  const out = items.flatMap((it): LegendItem[] => {
    if (it.key === 'for' || it.key === 'against') return drawn.has(readingColor(it.key, false, restrict)) ? [it] : []
    if (it.key === 'lighter') {
      // One row per lighter colour drawn, saying which side it is (for a restrict question for is drawn red).
      return [
        ...(drawn.has(lightFor) ? [{ ...it, key: 'lighter-for', label: READING_WORDS.leanFor, color: lightFor }] : []),
        ...(drawn.has(lightAgainst) ? [{ ...it, key: 'lighter-against', label: READING_WORDS.leanAgainst, color: lightAgainst }] : []),
      ]
    }
    return [it]
  })
  // #3346: Divided is drawn where the public took both sides; the key names it in the same colour constant.
  if (!drawn.has(DIVIDED_COLOR)) return out
  const at = out.findIndex((it) => it.key === 'unknown' || it.key === 'meetings')
  const row: LegendItem = { key: 'divided', label: DIVIDED_LABEL, color: DIVIDED_COLOR }
  return at < 0 ? [...out, row] : [...out.slice(0, at), row, ...out.slice(at)]
}

/**
 * The caption facts with every Jev transcript reading taken out (#3077, #3044): the public's lean, presence and silence,
 * the officials' positions, the disagreement counts, the wider scopes' readings and the classifier's speaker sides. What
 * is left are counts from our own records (meetings, counted speakers, recorded votes, public comments), so the home
 * card's caption never claims a side from a reading the owner retired. Used as the caption query's `select`, so the
 * shared cache entry is untouched.
 */
export function withoutJevReadings<T extends TopicCaptionFacts | null | undefined>(facts: T): T {
  if (!facts) return facts
  return {
    ...facts,
    lean_meetings: null,
    public_against_meetings: null,
    public_against_states: null,
    public_for_meetings: null,
    public_split_meetings: null,
    public_silent_meetings: null,
    disagreement_meetings: null,
    disagreement_states: null,
    official_against_meetings: null,
    official_for_meetings: null,
    official_divided_meetings: null,
    position_meetings: null,
    both_position_meetings: null,
    classifier_speakers: null,
    wider: null,
  }
}

// --- #3307: click "spoke for" / "spoke against" to filter the map to where people spoke that way ------------------------

/** The URL parameter of the people-who-spoke filter: `for` | `against`; absent means no filter. */
export const SPOKE_PARAM = 'spoke'
export type SpokeSide = 'for' | 'against'

export function parseSpoke(sp: Pick<URLSearchParams, 'get'>): SpokeSide | null {
  const v = sp.get(SPOKE_PARAM)
  return v === 'for' || v === 'against' ? v : null
}

/** The params with the filter set, or cleared (null): the URL is the one place it lives, so a refresh, back and a drill keep it. */
export function writeSpoke(params: URLSearchParams, next: SpokeSide | null): URLSearchParams {
  const n = new URLSearchParams(params)
  if (next) n.set(SPOKE_PARAM, next)
  else n.delete(SPOKE_PARAM)
  return n
}

/**
 * The filter that is in force: only on the Comments layer with one question shown. Under All questions (the questions point
 * different ways) and on the votes and divergence layers the parameter is ignored, never cleared, so it returns with the layer.
 */
export function activeSpoke(asked: SpokeSide | null, o: { comparable: boolean; layer: string }): SpokeSide | null {
  return asked && o.comparable && o.layer === 'public' ? asked : null
}

/** Where at least one person spoke on `side` (the API's public_speakers_*). A count of coverage, so it only says yes or no. */
export function spokeHere(a: Partial<ReadCounts> | null | undefined, side: SpokeSide): boolean {
  return (side === 'for' ? a?.public_speakers_for : a?.public_speakers_against) != null && ((side === 'for' ? a?.public_speakers_for : a?.public_speakers_against) ?? 0) > 0
}

/** The areas (of `onMap`, when given) where someone spoke on `side`. */
export function spokeAreas(d: TopicQuestionReadings | null | undefined, side: SpokeSide, onMap?: ReadonlySet<string>): ReadArea[] {
  return (d?.areas ?? []).filter((a) => (!onMap || onMap.has(a.area_id)) && spokeHere(a, side))
}

/**
 * #3530: the side asked for, unless nobody in `d`'s areas spoke on it. A filter carried from another topic or place (the URL
 * keeps it) never blanks the map: where it matches no one, the map draws everyone and the summary says why. Not loaded yet: as
 * asked.
 */
export function spokeWithin(asked: SpokeSide | null, d: TopicQuestionReadings | null | undefined): SpokeSide | null {
  if (!asked || !d) return asked
  return spokeAreas(d, asked).length ? asked : null
}

/** The side's checked quotes from members of the public in these areas, in the order the API served them. */
export function spokeQuotes(areas: readonly Pick<ReadArea, 'quotes'>[], side: SpokeSide): ReadQuote[] {
  return areas.flatMap((a) => (a.quotes ?? []).filter((q) => q.side === side && q.speaker_group === 'public'))
}

/** The hover card's passages for one area under the filter: only that side's public quotes. */
export function spokePassages(area: Pick<ReadArea, 'quotes'> | null | undefined, side: SpokeSide): ReadPassage[] {
  return readsPassages({ quotes: spokeQuotes(area ? [area] : [], side) })
}

/** The national map's hover cards under the filter: each state's own side-matching public quotes, from the reads. */
export function spokeStateQuotes(d: TopicQuestionReadings | null | undefined, side: SpokeSide): Map<string, StateQuote[]> {
  const out = new Map<string, StateQuote[]>()
  if (!d?.available || d.area_level !== 'state') return out
  for (const a of d.areas ?? []) {
    const qs = spokeQuotes([a], side)
    if (qs.length === 0) continue
    out.set(
      a.area_id,
      qs.map((q) => ({
        place: q.jurisdiction_name ?? a.name ?? a.area_id,
        side: q.side,
        speakerName: q.speaker_display ?? null,
        text: q.quote,
        date: null,
        meeting: null,
        url: q.video_url ?? null,
        videoId: q.video_id,
        startSeconds: q.start_seconds ?? null,
      })),
    )
  }
  return out
}

/**
 * #3524: the national map's hover quotes when the reads have residents' sides: each read state's public side quotes for
 * the question shown (against and for in turn), then its caption passages; a state with no read side keeps its passages.
 */
export function sidesFirstQuotes(
  d: TopicQuestionReadings | null | undefined,
  base: Map<string, StateQuote[]> | null | undefined,
): Map<string, StateQuote[]> | undefined {
  if (!d?.available || !d.sides_comparable || d.area_level !== 'state') return base ?? undefined
  const against = spokeStateQuotes(d, 'against')
  const pro = spokeStateQuotes(d, 'for')
  const out = new Map<string, StateQuote[]>(base ?? [])
  for (const code of new Set([...against.keys(), ...pro.keys()])) {
    const a = against.get(code) ?? []
    const f = pro.get(code) ?? []
    const sided: StateQuote[] = []
    for (let i = 0; i < Math.max(a.length, f.length); i++) {
      if (a[i]) sided.push(a[i]!)
      if (f[i]) sided.push(f[i]!)
    }
    out.set(code, [...sided, ...(base?.get(code) ?? [])])
  }
  return out
}

const sideWord = (side: SpokeSide) => (side === 'for' ? 'for' : 'against')

/** The plain words over the map for the filter: how many places had someone speak that way. `level` names what they are. */
export function spokeHeadline(o: { side: SpokeSide; place: string; level: 'state' | 'county' | string | null | undefined; count: number }): string {
  const w = sideWord(o.side)
  if (o.count <= 0) return `No one spoke ${w} it in the meetings we read in ${o.place}.`
  const county = o.level === 'county'
  const noun = county ? (o.count === 1 ? 'county' : 'counties') : o.count === 1 ? 'state' : 'states'
  return `People spoke ${w} it in ${fmt(o.count)} ${county ? `${o.place} ` : ''}${noun}.`
}

/** The ⓘ behind it: one flat colour, never a count, and the quotes are checked. */
export function spokeBasis(side: SpokeSide): string {
  return `A place is coloured when at least one person spoke ${sideWord(side)} it in the meetings we read there. Every coloured place has the same colour: it doesn't say how many people spoke, because those counts follow which meetings we have read, not how strongly people feel. Every quote is checked word for word against the meeting recording.`
}

/** An area's hover line under the filter. */
export function spokeAreaLine(a: Partial<ReadCounts> | null | undefined, side: SpokeSide): string {
  if ((a?.meetings_read ?? 0) <= 0) return "We haven't read any meetings here yet."
  return spokeHere(a, side) ? `People spoke ${sideWord(side)} it here, in the meetings we read.` : `No one spoke ${sideWord(side)} it in the meetings we read here.`
}

/** The key's two rows under the filter: the one colour drawn, and the plain base where a place is drawn in it. */
export function spokeKey(side: SpokeSide, o: { color: string; base: string; anySpoke: boolean; anyBase: boolean }): LegendItem[] {
  return [
    ...(o.anySpoke ? [{ key: `spoke-${side}`, label: side === 'against' ? 'People spoke against it here' : 'People spoke for it here', color: o.color } as LegendItem] : []),
    ...(o.anyBase ? [{ key: 'spoke-none', label: side === 'against' ? 'No one spoke against it' : 'No one spoke for it', color: o.base, shape: 'box' } as LegendItem] : []),
  ]
}

/** m:ss (h:mm:ss over an hour) for a quoted second. */
export function clockOf(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const ss = String(s % 60).padStart(2, '0')
  return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`
}

export const SPOKE_LIST_LIMIT = 5

export interface SpokeListItem {
  quote: string
  speaker: string | null
  place: string | null
  /** Our meeting page at the quoted second; null when the quote has no video_id (#3161). */
  href: string | null
  /** "Open the meeting at 4:12 →" (without a second: "Open the meeting →"). */
  linkText: string
}

export interface SpokeList {
  heading: string
  items: SpokeListItem[]
  /** "5 of the 23 quotes we checked · 48 people spoke against": never implies the list is everyone. */
  line: string
}

/**
 * The drill-down under the sides row: up to five of the side's checked public quotes in scope (ReadQuote carries no date, so
 * the API's order is kept), and the honest count line. `people` is the row's own speaker count for the side (null: left out).
 * Null when no quote is held for the scope.
 */
export function spokeList(quotes: readonly ReadQuote[], side: SpokeSide, people: number | null | undefined): SpokeList | null {
  const total = quotes.length
  const items = quotes.slice(0, SPOKE_LIST_LIMIT).map((q): SpokeListItem => {
    const href = readMeetingHref(q.video_id, q.start_seconds)
    return {
      quote: q.quote,
      speaker: q.speaker_display ?? null,
      place: q.jurisdiction_name ?? null,
      href,
      linkText: q.start_seconds != null ? `Open the meeting at ${clockOf(q.start_seconds)} →` : 'Open the meeting →',
    }
  })
  const heading = `What people who spoke ${sideWord(side)} said`
  const quoteWord = `${items.length < total ? `${fmt(items.length)} of the ${fmt(total)}` : fmt(total)} ${total === 1 ? 'quote' : 'quotes'} we checked`
  const peopleWord = people != null ? ` \u00b7 ${fmt(people)} ${people === 1 ? 'person' : 'people'} spoke ${sideWord(side)}` : ''
  if (total === 0) return people != null && people > 0 ? { heading, items, line: `No quotes checked here yet${peopleWord}` } : null
  return { heading, items, line: `${quoteWord}${peopleWord}` }
}
