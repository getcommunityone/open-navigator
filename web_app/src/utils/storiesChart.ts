/**
 * Pure data helpers for the `/stories` Option B layout: share-of-recorded-meetings trends, threshold gating,
 * neutral takeaway titles, exact method notes (for the ⓘ popover), freshness dates, and canonical counts.
 *
 * Rules enforced here:
 * - Never invent data or numbers: years below the share threshold (20 recorded meetings and 3 topic meetings)
 *   are excluded from share trends and never filled with a synthetic 0%.
 * - Plain, neutral words only: never take a side on legislation, measures, candidates, or topics.
 * - Single source of truth for meeting counts (`topic_meeting_year` via caption-facts / timeline / yoy).
 */
import type { CaptionStateCount, TopicCaptionFacts, TopicSummary } from '../api/topics'
import type { TimelineYear, TopicTimelineResponse } from '../api/topicTimeline'
import type { YoyResponse, YoyTopic } from '../api/topicsYoy'
import { SHARE_MIN_RECORDED, SHARE_MIN_TOPIC } from '../components/home/shapeMeasure'
import { STATE_CODES } from '../lib/usStates'
import { storyScopeLabel, type StoryScope } from './dataStory'
import { DATA_CENTER_TERM_MATCH_NOTE } from './storyCaption'
import type { StoryIndexCard } from './storyIndex'
import { thinYears } from './storyTimeline'

export { SHARE_MIN_RECORDED, SHARE_MIN_TOPIC }

const US_50_STATES = new Set(STATE_CODES.filter((c) => c !== 'DC'))
const fmt = (n: number) => n.toLocaleString('en-US')

export interface ComparableYear {
  year: string
  yearNum: number
  meetings: number
  recorded: number
  /** meetings / recorded (0–1). */
  share: number
  /** True when recording coverage dipped sharply relative to neighbouring years. */
  thin: boolean
}

export interface TopicTrendSummary {
  comparableYears: ComparableYear[]
  /** Contiguous runs of consecutive calendar years; interior gaps are never bridged. */
  runs: ComparableYear[][]
  /** Calendar years between first and last comparable year that did not pass the threshold. */
  excludedInteriorYears: string[]
  hasComparableTrend: boolean
  first: ComparableYear | null
  latest: ComparableYear | null
  prev: ComparableYear | null
  peak: ComparableYear | null
  hasThin: boolean
}

/** True when a timeline year meets both floors for a fair share comparison (CLAUDE.md, Trends Are Shares). */
export function isComparableYear(y: TimelineYear, coverageAvailable: boolean): boolean {
  if (!coverageAvailable) return false
  const rec = y.all_recorded_meetings
  if (rec == null || rec < SHARE_MIN_RECORDED) return false
  if (y.meetings < SHARE_MIN_TOPIC) return false
  if (y.meetings > rec) return false
  return y.share != null && Number.isFinite(y.share) && y.share >= 0
}

/** Extract threshold-passing yearly shares, contiguous runs, and excluded interior gap years. */
export function extractComparableTrend(timeline: TopicTimelineResponse | null | undefined): TopicTrendSummary {
  if (!timeline || !timeline.years?.length) {
    return {
      comparableYears: [],
      runs: [],
      excludedInteriorYears: [],
      hasComparableTrend: false,
      first: null,
      latest: null,
      prev: null,
      peak: null,
      hasThin: false,
    }
  }
  const thinSet = thinYears(timeline.years)
  const comparableYears: ComparableYear[] = timeline.years
    .filter((y) => Number.isFinite(Number(y.year)) && isComparableYear(y, timeline.coverage_available))
    .map((y) => {
      const yearNum = Number(y.year)
      return {
        year: String(y.year),
        yearNum,
        meetings: y.meetings,
        recorded: y.all_recorded_meetings!,
        share: y.share!,
        thin: thinSet.has(yearNum),
      }
    })
    .sort((a, b) => a.yearNum - b.yearNum)

  const runs: ComparableYear[][] = []
  let cur: ComparableYear[] = []
  for (const pt of comparableYears) {
    const last = cur[cur.length - 1]
    if (last && pt.yearNum !== last.yearNum + 1) {
      runs.push(cur)
      cur = []
    }
    cur.push(pt)
  }
  if (cur.length) runs.push(cur)

  const excludedInteriorYears: string[] = []
  if (comparableYears.length >= 2) {
    const have = new Set(comparableYears.map((p) => p.yearNum))
    const lo = comparableYears[0]!.yearNum
    const hi = comparableYears[comparableYears.length - 1]!.yearNum
    for (let y = lo + 1; y < hi; y++) {
      if (!have.has(y)) excludedInteriorYears.push(String(y))
    }
  }

  const first = comparableYears[0] ?? null
  const latest = comparableYears[comparableYears.length - 1] ?? null
  const prev = comparableYears.length >= 2 ? comparableYears[comparableYears.length - 2]! : null
  const peak =
    comparableYears.length > 0
      ? comparableYears.reduce((best, p) => (p.share > best.share ? p : best), comparableYears[0]!)
      : null

  return {
    comparableYears,
    runs,
    excludedInteriorYears,
    hasComparableTrend: comparableYears.length >= 2,
    first,
    latest,
    prev,
    peak,
    hasThin: comparableYears.some((p) => p.thin),
  }
}

/** Format a share (0–1) cleanly without ever rounding a real small positive share down to "0.0%". */
export function formatSharePct(share: number): string {
  const pct = share * 100
  if (pct >= 10) return `${pct.toFixed(1)}%`
  if (pct >= 0.1 || pct === 0) return `${pct.toFixed(1)}%`
  return `${pct.toFixed(2)}%`
}

/** Format an axis tick value (already in 0–100 percentage units). */
export function formatAxisPct(pct: number): string {
  if (pct === 0) return '0%'
  if (pct >= 10) return `${Math.round(pct)}%`
  if (pct >= 0.5) return `${Number(pct.toFixed(1))}%`
  return `${Number(pct.toFixed(2))}%`
}

/**
 * Count US states separately from D.C. so a national spread never reads "51 states".
 * Returns e.g. "50 states and D.C.", "42 states", or null when no states have meetings.
 */
export function formatJurisdictionSpread(states: readonly CaptionStateCount[] | null | undefined): string | null {
  if (!states?.length) return null
  const withMeetings = states.filter((s) => s.meetings > 0)
  const stateCount = withMeetings.filter((s) => US_50_STATES.has(s.state_code)).length
  const hasDC = withMeetings.some((s) => s.state_code === 'DC')
  if (stateCount === 0 && hasDC) return 'D.C.'
  if (stateCount > 0 && hasDC) return `${stateCount} ${stateCount === 1 ? 'state' : 'states'} and D.C.`
  if (stateCount > 0) return `${stateCount} ${stateCount === 1 ? 'state' : 'states'}`
  return null
}

/** Format an ISO YYYY-MM-DD date in UTC ("Dec 22, 2026") without timezone drift. */
export function formatIsoDate(iso: string | null | undefined): string | null {
  if (!iso) return null
  const d = new Date(`${iso.slice(0, 10)}T12:00:00Z`)
  if (Number.isNaN(d.getTime())) return null
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' })
}

/**
 * Real freshness label from `yoy.year_b_through` or the timeline's latest year; null when neither is loaded.
 */
export function formatFreshnessDate(
  yoy: YoyResponse | null | undefined,
  timeline: TopicTimelineResponse | null | undefined,
): string | null {
  const exact = formatIsoDate(yoy?.year_b_through)
  if (exact) return `Through ${exact}`
  const datedYears = (timeline?.years ?? [])
    .map((y) => Number(y.year))
    .filter((n) => Number.isFinite(n))
    .sort((a, b) => a - b)
  if (datedYears.length > 0) return `Through ${datedYears[datedYears.length - 1]}`
  return null
}

/** True when a caption-facts response matches the active scope. */
export function factsMatchScope(facts: TopicCaptionFacts | null | undefined, scope: StoryScope): facts is TopicCaptionFacts {
  if (!facts?.scope) return false
  const wantState = scope.stateCode ?? null
  if ((facts.scope.state_code ?? null) !== wantState) return false
  return (facts.scope.city ?? '').toLowerCase() === (wantState ? (scope.city ?? '').toLowerCase() : '')
}

/** True when a timeline response matches the active scope. */
export function timelineMatchesScope(
  timeline: TopicTimelineResponse | null | undefined,
  scope: StoryScope,
): timeline is TopicTimelineResponse {
  if (!timeline?.scope) return false
  const wantState = scope.stateCode ?? null
  if ((timeline.scope.state_code ?? null) !== wantState) return false
  if (!wantState) return timeline.scope.level === 'national'
  if (scope.city) return timeline.scope.level === 'city'
  return timeline.scope.level === 'state'
}

/** True when a yoy response matches the active scope. */
export function yoyMatchesScope(yoy: YoyResponse | null | undefined, scope: StoryScope): yoy is YoyResponse {
  if (!yoy?.scope) return false
  const wantState = scope.stateCode ?? null
  if ((yoy.scope.state_code ?? null) !== wantState) return false
  if (!wantState) return yoy.scope.level === 'national'
  if (scope.city) return yoy.scope.level === 'city'
  return yoy.scope.level === 'state'
}

/** Canonical meeting count for a topic in scope, preferring caption-facts (matches Home & Story pages). */
export function canonicalTopicMeetings(
  facts: TopicCaptionFacts | null | undefined,
  timeline: TopicTimelineResponse | null | undefined,
  scope: StoryScope,
): number | null {
  if (factsMatchScope(facts, scope) && typeof facts.meetings === 'number') return facts.meetings
  if (timelineMatchesScope(timeline, scope) && typeof timeline.total_meetings === 'number') return timeline.total_meetings
  return null
}

function scopeAdjective(scope: StoryScope): string {
  if (!scope.stateName) return 'U.S.'
  return storyScopeLabel(scope)
}

function inScopePhrase(scope: StoryScope): string {
  if (!scope.stateName) return 'nationally'
  return `in ${storyScopeLabel(scope)}`
}

export interface FindingCopy {
  /** Concise, neutral takeaway headline for the lead chart or card. */
  headline: string
  /** Optional compact YoY cue beside a sparkline ("↑ from 1.5% in 2025"), or null. */
  deltaCue: string | null
  /** Full arithmetic and threshold explanation, shown only behind the ⓘ button. */
  method: string
}

/**
 * Derive a neutral, data-backed finding headline and ⓘ explanation from the topic's real timeline & counts.
 * Never repeats caveats in the headline; all methodology lives in `method`.
 */
export function buildTopicFinding(params: {
  slug: string
  title: string
  scope: StoryScope
  trend: TopicTrendSummary
  totalMeetings: number | null
}): FindingCopy {
  const { slug, title, scope, trend, totalMeetings } = params
  const lower = title.toLowerCase()
  const placeAdj = scopeAdjective(scope)
  const inPlace = inScopePhrase(scope)
  const dcNote = slug === 'data-centers' ? ` ${DATA_CENTER_TERM_MATCH_NOTE}` : ''

  if (trend.hasComparableTrend && trend.latest && trend.prev && trend.peak) {
    const { latest, prev, peak } = trend
    const latestPct = formatSharePct(latest.share)
    const prevPct = formatSharePct(prev.share)
    const peakPct = formatSharePct(peak.share)
    const consecutive = latest.yearNum === prev.yearNum + 1
    const rel = prev.share > 0 ? (latest.share - prev.share) / prev.share : 0
    const ppDiff = (latest.share - prev.share) * 100

    // Plain words in the headline; the shares and counts are in the ⓘ and on the chart (#2708). A change is named only
    // between two consecutive years that both have steady recording coverage.
    let headline = `${title} in recorded ${placeAdj} meetings, ${trend.first!.year} to ${latest.year}`
    let deltaCue: string | null = null
    if (consecutive && !latest.thin && !prev.thin) {
      if (rel >= 0.15 && Math.abs(ppDiff) >= 0.05) {
        headline = `${title} came up in a larger share of recorded ${placeAdj} meetings in ${latest.year} than in ${prev.year}`
        deltaCue = `up from ${prevPct} in ${prev.year}`
      } else if (rel <= -0.15 && Math.abs(ppDiff) >= 0.05) {
        headline = `${title} came up in a smaller share of recorded ${placeAdj} meetings in ${latest.year} than in ${prev.year}`
        deltaCue = `down from ${prevPct} in ${prev.year}`
      } else {
        deltaCue = `${prevPct} in ${prev.year}`
      }
    }

    const parts: string[] = [
      `In ${latest.year}, ${fmt(latest.meetings)} of ${fmt(latest.recorded)} recorded meetings ${inPlace} discussed ${lower} (${latestPct}).`,
    ]
    if (consecutive) {
      parts.push(`In ${prev.year}: ${fmt(prev.meetings)} of ${fmt(prev.recorded)} recorded meetings (${prevPct}).`)
    }
    if (peak.year !== latest.year && peak.year !== prev.year) {
      parts.push(`Peak year ${peak.year}: ${fmt(peak.meetings)} of ${fmt(peak.recorded)} recorded meetings (${peakPct}).`)
    }
    if (totalMeetings != null && totalMeetings > 0) {
      parts.push(`Across all years on record ${inPlace}: ${fmt(totalMeetings)} ${totalMeetings === 1 ? 'meeting' : 'meetings'}.`)
    }
    parts.push(
      `Trends use the share of recorded meetings rather than raw counts because recording coverage grows over time. Only years with at least ${SHARE_MIN_RECORDED} recorded meetings and ${SHARE_MIN_TOPIC} meetings on the topic are compared.`,
    )
    if (trend.excludedInteriorYears.length > 0) {
      parts.push(`Excluded gap ${trend.excludedInteriorYears.length === 1 ? 'year' : 'years'} below threshold: ${trend.excludedInteriorYears.join(', ')}.`)
    }
    return {
      headline,
      deltaCue,
      method: `${parts.join(' ')}${dcNote}`,
    }
  }

  // Under threshold (or loading): never invent a trend or share.
  // No count means loading or a failed read: a neutral title, never "no meetings".
  if (totalMeetings == null) {
    return {
      headline: `${title} · ${storyScopeLabel(scope)}`,
      deltaCue: null,
      method: `Share trends appear once a topic has at least ${SHARE_MIN_RECORDED} recorded meetings and ${SHARE_MIN_TOPIC} topic meetings in two or more years.${dcNote}`,
    }
  }

  const n = totalMeetings
  const headline =
    n > 0
      ? `${title} came up in ${fmt(n)} recorded ${n === 1 ? 'meeting' : 'meetings'} ${inPlace}`
      : `No recorded meetings on ${lower} ${inPlace} yet`

  const method =
    n > 0
      ? `${fmt(n)} recorded ${n === 1 ? 'meeting' : 'meetings'} ${inPlace} discussed ${lower}, across all years on record. At least ${SHARE_MIN_RECORDED} recorded meetings and ${SHARE_MIN_TOPIC} meetings on the topic in two or more years are required before comparing shares over time.${dcNote}`
      : `No recorded meetings in our archive ${inPlace} have matched ${lower} yet. At least ${SHARE_MIN_RECORDED} recorded meetings and ${SHARE_MIN_TOPIC} meetings on the topic in two or more years are required to compare shares.${dcNote}`

  return { headline, deltaCue: null, method }
}

/**
 * Pick the default lead topic: the most-discussed live topic in the active scope, reading scope-matched
 * caption-facts first, then YoY counts for the scope, then national catalog meeting counts.
 */
export function pickDefaultLeadSlug(params: {
  liveCards: readonly StoryIndexCard[]
  topics: readonly TopicSummary[] | null | undefined
  factsBySlug: ReadonlyMap<string, TopicCaptionFacts | undefined>
  yoy: YoyResponse | null | undefined
  scope: StoryScope
}): string | null {
  const { liveCards, topics, factsBySlug, yoy, scope } = params
  if (!liveCards.length) return null

  const yoyBySlug = new Map<string, YoyTopic>()
  if (yoyMatchesScope(yoy, scope)) {
    for (const t of yoy.topics) yoyBySlug.set(t.slug, t)
  }
  const catalogBySlug = new Map<string, TopicSummary>()
  for (const t of topics ?? []) {
    if (t.query_id) catalogBySlug.set(t.query_id, t)
  }

  const scoreOf = (card: StoryIndexCard): number => {
    const slug = card.story ?? ''
    const f = factsBySlug.get(slug)
    if (factsMatchScope(f, scope) && typeof f.meetings === 'number') return f.meetings
    const y = yoyBySlug.get(slug)
    if (y) return (y.meetings_a ?? 0) + (y.meetings_b ?? 0)
    if (!scope.stateCode) {
      const cat = catalogBySlug.get(slug)
      if (cat?.meeting_count != null) return cat.meeting_count
    }
    return -1
  }

  let bestCard = liveCards[0]!
  let bestScore = scoreOf(bestCard)
  for (let i = 1; i < liveCards.length; i++) {
    const card = liveCards[i]!
    const s = scoreOf(card)
    if (s > bestScore) {
      bestScore = s
      bestCard = card
    }
  }
  return bestCard.story ?? null
}

export interface LinePoint {
  x: number
  y: number
}

/**
 * How high a label sits so it clears a line, for a label between `left` and `right` (#5552). `y` grows downwards, so this is
 * the line's highest place there, less `gap`. Null when the line doesn't pass there. `line` runs left to right.
 */
export function clearLabelY(line: readonly LinePoint[], left: number, right: number, gap: number): number | null {
  const under = line.filter((p) => p.x >= left && p.x <= right).map((p) => p.y)
  for (let i = 1; i < line.length; i++) {
    const a = line[i - 1]!
    const b = line[i]!
    // Where the line crosses each edge of the label, between two points.
    for (const x of [left, right]) {
      if (a.x < x && x < b.x) under.push(a.y + ((b.y - a.y) * (x - a.x)) / (b.x - a.x))
    }
  }
  return under.length > 0 ? Math.min(...under) - gap : null
}
