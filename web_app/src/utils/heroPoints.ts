// The home Data stories hero's numbered points (#1122): titles fixed, every figure from the API (CLAUDE.md, No Fabricated
// Data). A point whose figure is missing or 0 is left out; nothing stands in for it. Titles name where something
// happened in the meetings read, never what a place wants (#4419).
import type { DataCenterPositionsResponse } from '../api/dataCenters'
import { handCountSentence } from './clauses'
import { STORIES, speakerStateCount } from './dataStory'
import { LEAN_MIN_MEETINGS, type Who } from './storyCaption'

/** National totals of Jev's meeting readings (`positions.lean_totals`); AI readings of transcripts, not counted speakers. */
export interface HeroLeanTotals {
  public_against_meetings?: number | null
  /** #4566: meetings where the public mostly spoke for; null when the set has no such count (the clause is left out). */
  public_for_meetings?: number | null
  public_against_states?: number | null
  stopped_meetings?: number | null
  disagreement_meetings?: number | null
  disagreement_states?: number | null
}

/** National counted-speaker sums (`positions.totals`). */
export interface HeroSpeakerTotals {
  speakers_for?: number | null
  speakers_against?: number | null
  speakers_question?: number | null
  speakers_neutral?: number | null
}

export type HeroPointIcon = 'quote' | 'stop' | 'scale'

export interface HeroPoint {
  /** 1-based number shown beside the point, in the order shown (a left-out point doesn't leave a gap). */
  n: number
  icon: HeroPointIcon
  title: string
  line: string
  /** True when the figure is the country's, used because the place has none of its own (#1708). */
  national?: boolean
}

const num = (v: number | null | undefined): number => (typeof v === 'number' && Number.isFinite(v) && v > 0 ? v : 0)
/** A place's own figure counts only from LEAN_MIN_MEETINGS meetings (#4419); below it the point uses the national line. */
const own = (v: number | null | undefined): number => {
  const n = num(v)
  return n >= LEAN_MIN_MEETINGS ? n : 0
}

/** "1 meeting", "1,234 meetings". */
export function plural(n: number, one: string, many = `${one}s`): string {
  return `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`
}

/** "in 12 meetings across 5 states"; the states part is dropped when the state count is 0. */
function meetingsAcross(meetings: number, states: number): string {
  return `in ${plural(meetings, 'meeting')}${states > 0 ? ` across ${plural(states, 'state')}` : ''}`
}

/** A place's own figures for the points (#1134): its scoped lean totals and speaker sums, and how its name reads. */
export interface HeroPlace {
  label: string
  lean?: HeroLeanTotals | null
  speakers?: HeroSpeakerTotals | null
}

export interface HeroPointsOptions {
  /** States with any hand-counted speaker (from positions `by_state`), so the hand count names its scope (#1134). */
  speakerStates?: number | null
  /**
   * The page's place (#1134): each point uses the place's own figure where it is above 0, otherwise the national figure
   * prefixed "Nationally:" so it isn't read as the place's.
   */
  place?: HeroPlace | null
  /** #2077: which set the "stopped" count is from, said in its own sentence when the other points read the topic's readings. */
  stoppedSource?: string
  /** #2103: whose readings the public-against counts are (Compare side); "the public" unless the readings combine or are the officials'. */
  who?: Who
}

/** The hero's speakers in the shared hand-count formatter's shape (`handCountSentence`, utils/clauses). */
const handCount = (s: HeroSpeakerTotals | null | undefined, where: string): string | null =>
  handCountSentence({ for: s?.speakers_for, against: s?.speakers_against, question: s?.speakers_question, neutral: s?.speakers_neutral }, where)

/** Who opposed in point 1, named for the group whose counts are printed (#2103). */
const OPPOSERS: Record<Who, string> = { public: 'the public spoke against', all: 'the public or officials spoke against', council: 'voting officials voted against' }
/** #4566: who spoke for, in the same group's words, so point 1 shows the other side or says we have none on record. */
const SUPPORTERS: Record<Who, string> = { public: 'the public spoke for', all: 'the public or officials spoke for', council: 'voting officials voted for' }
/**
 * Point 1's title, for the group whose counts are printed (#4419: it says where they spoke, never what a place wants). #4566:
 * it covers both sides, as the line does (AGENTS.md: a listing shows the other side, or says we have none on record).
 */
const SIDES_TITLE: Record<Who, string> = {
  public: 'Where residents took a side on data centers',
  all: 'Where residents or officials took a side on data centers',
  council: 'How officials voted on data centers',
}

/** A count that may be unknown: null when the set doesn't carry it (never a stand-in 0), else the count, 0 or more. */
const known = (v: number | null | undefined): number | null => (typeof v === 'number' && Number.isFinite(v) ? Math.max(0, v) : null)

/** Hand-counted speakers in a place: for, against, asking a question and taking no side. */
const handTotal = (s: HeroSpeakerTotals | null | undefined): number =>
  num(s?.speakers_for) + num(s?.speakers_against) + num(s?.speakers_question) + num(s?.speakers_neutral)

export function heroPoints(
  lean: HeroLeanTotals | null | undefined,
  speakers: HeroSpeakerTotals | null | undefined,
  opts: HeroPointsOptions = {},
): HeroPoint[] {
  const out: Omit<HeroPoint, 'n'>[] = []
  const place = opts.place ?? null
  const inPlace = place ? ` in ${place.label}` : ''
  const nat = (line: string) => (place ? `Nationally: ${line}` : line)
  const opposers = OPPOSERS[opts.who ?? 'public']
  const supporters = SUPPORTERS[opts.who ?? 'public']
  // #4566: the for side, from the same scope and set as the against figure; left out when that set has no for count.
  const forClause = (v: number | null | undefined): string => {
    const n = known(v)
    if (n == null) return ''
    return n > 0 ? `, and ${plural(n, 'meeting')} where ${supporters} them` : `, and none on record where ${supporters} them`
  }
  const stoppedNote = opts.stoppedSource ? ` (${opts.stoppedSource})` : ''

  // 1. Short, so it doesn't repeat the basis line under the title word for word (#1134).
  const pAgainst = own(place?.lean?.public_against_meetings)
  const against = num(lean?.public_against_meetings)
  const states = num(lean?.public_against_states)
  // #4566: a place's hand count leads only from the story's speaker basis (10); below it point 1 is the national line.
  const minSpeakers = STORIES['data-centers']?.speakerBasis?.minSpeakers ?? 0
  const pHand = place && handTotal(place.speakers) >= minSpeakers ? handCount(place.speakers, inPlace) : null
  const nHand = handCount(speakers, num(opts.speakerStates) > 0 ? ` in ${plural(num(opts.speakerStates), 'state')}` : '')
  let line1: string | null = null
  let line1Nat = false
  if (pAgainst > 0) line1 = `${plural(pAgainst, 'meeting')}${inPlace} where ${opposers} data centers${forClause(place?.lean?.public_for_meetings)}.`
  else if (pHand) line1 = pHand
  else if (against > 0) {
    line1 = nat(`${plural(against, 'meeting')}${states > 0 ? ` across ${plural(states, 'state')}` : ''} where ${opposers} data centers${forClause(lean?.public_for_meetings)}.`)
    line1Nat = Boolean(place)
  } else if (nHand) {
    line1 = nat(nHand)
    line1Nat = Boolean(place)
  }
  if (line1) out.push({ icon: 'quote', title: SIDES_TITLE[opts.who ?? 'public'], line: line1, national: line1Nat || undefined })

  const pStopped = own(place?.lean?.stopped_meetings)
  const stopped = num(lean?.stopped_meetings)
  if (pStopped > 0 || stopped > 0) {
    out.push({
      icon: 'stop',
      title: 'Where a data center was tabled, denied or paused',
      line:
        pStopped > 0
          ? `${plural(pStopped, 'meeting')}${inPlace} tabled, denied or paused a data center${stoppedNote}.`
          : nat(`${plural(stopped, 'meeting')} tabled, denied or paused a data center${stoppedNote}.`),
      national: (pStopped > 0 ? false : Boolean(place)) || undefined,
    })
  }

  const pDisagree = own(place?.lean?.disagreement_meetings)
  const disagree = num(lean?.disagreement_meetings)
  if (pDisagree > 0 || disagree > 0) {
    out.push({
      icon: 'scale',
      title: 'Where officials and speakers differed',
      line:
        pDisagree > 0
          ? `In ${plural(pDisagree, 'meeting')}${inPlace}, officials were mostly for data centers and most public speakers against.`
          : nat(`${meetingsAcross(disagree, num(lean?.disagreement_states)).replace(/^in /, 'In ')}, officials were mostly for data centers and most public speakers against.`),
      national: (pDisagree > 0 ? false : Boolean(place)) || undefined,
    })
  }

  return out.map((p, i) => ({ ...p, n: i + 1 }))
}

/**
 * A state's list holds only the state's numbers (#1708): a point that fell back to the country is set apart, under "Across the
 * U.S.", with its "Nationally:" lead dropped (the heading says it). Each group is numbered from 1. At national scope no point
 * is marked, so everything stays in `own`.
 */
export function splitHeroPoints(points: HeroPoint[]): { own: HeroPoint[]; across: HeroPoint[] } {
  const renumber = (list: HeroPoint[]) => list.map((p, i) => ({ ...p, n: i + 1 }))
  return {
    own: renumber(points.filter((p) => !p.national)),
    across: renumber(points.filter((p) => p.national).map((p) => ({ ...p, line: p.line.replace(/^Nationally: /, '') }))),
  }
}

/**
 * The points for a page (#1134), shared by the home hero and the story header: national figures from the national
 * positions response, and, on a place's page, the place's own from its scoped response (`scope_lean_totals`, `totals`).
 */
export function storyHeroPoints(
  national: DataCenterPositionsResponse | null | undefined,
  scoped: DataCenterPositionsResponse | null | undefined,
  placeLabel: string | null,
  read?: HeroRead | null,
): HeroPoint[] {
  if (!national?.available) return []
  // #2077: with the topic's readings at hand, the public-against and officials-against counts are those readings' (the meetings
  // the map and the headline count); `stopped_meetings` has no reading and stays the data-center decisions' own count.
  // Without the readings, the older lean's `public_for_meetings` is Jev's audit-only "mostly supported" set (hand checks found
  // it unreliable), so it is dropped and point 1 leaves the for clause out rather than claim it (#4566).
  const lean = read ? { ...national.lean_totals, ...readFields(read.national) } : { ...national.lean_totals, public_for_meetings: null }
  const placeLean = scoped?.available ? scoped.scope_lean_totals : null
  const place = placeLabel
    ? {
        label: placeLabel,
        lean: read ? { ...placeLean, ...readFields(read.place) } : placeLean ? { ...placeLean, public_for_meetings: null } : placeLean,
        speakers: scoped?.available ? scoped.totals : null,
      }
    : null
  return heroPoints(lean, national.totals, {
    speakerStates: speakerStateCount(national),
    place,
    ...(read?.who ? { who: read.who } : {}),
    ...(read ? { stoppedSource: 'counted from recorded decisions, a different set from the map’s' } : {}),
  })
}

/** The counts of the topic's readings (caption facts, #2077) that replace the older lean counts in the points. */
export interface HeroReadCounts {
  public_against_meetings?: number | null
  public_for_meetings?: number | null
  public_against_states?: number | null
  disagreement_meetings?: number | null
  disagreement_states?: number | null
}
export interface HeroRead {
  /** Whose readings the counts are (#2103); absent means the public's. */
  who?: Who
  national: HeroReadCounts | null
  place: HeroReadCounts | null
}

/** A missing reading count is 0 here (the point is left out), never the older set's figure. */
const readFields = (r: HeroReadCounts | null): HeroLeanTotals => ({
  public_against_meetings: num(r?.public_against_meetings),
  // #4566: unknown stays null (the for clause is left out), never 0 ("none on record") and never the older set's figure.
  public_for_meetings: known(r?.public_for_meetings),
  public_against_states: num(r?.public_against_states),
  disagreement_meetings: num(r?.disagreement_meetings),
  disagreement_states: num(r?.disagreement_states),
})
