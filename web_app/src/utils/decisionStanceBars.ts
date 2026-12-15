// #854: a decision's public comment as one diverging bar. Against stacks left and For right, outward from the centre;
// Asked a question sits on the left next to the centre and Spoke, no side on the right next to the centre, so the two
// neutral-ish groups touch the axis and never pass for a side. Every value is the API's own count
// (`GET /api/decision-stance`, from `decision_public_stance`); nothing is estimated. Questions take the map's question
// tint (`QUESTION_COLOR`), so they read apart from no side.
import type { BarRow, BarSegment } from '../components/matrix/DivergingBars'
import { BOX_COLORS, QUESTION_COLOR, STANCE_LABEL } from '../components/home/storyColors'

export interface DecisionStanceItem {
  event_decision_id: string
  headline?: string | null
  jurisdiction_name?: string | null
  state_code?: string | null
  meeting_date?: string | null
  speakers_for: number
  speakers_against: number
  speakers_question: number
  speakers_neutral: number
  speakers_total: number
  net_support: number
}

/** Said in place of a bar when a decision has no public-comment row (the mart has no row for it). */
export const NO_PUBLIC_COMMENT = 'No public comment recorded'

/** The legend for these bars: every colour drawn, named, from the same palette constants the bars use. */
export const STANCE_BAR_LEGEND: { key: 'against' | 'question' | 'neutral' | 'for'; label: string; color: string }[] = [
  { key: 'against', label: STANCE_LABEL.against, color: BOX_COLORS.against },
  { key: 'question', label: STANCE_LABEL.question, color: QUESTION_COLOR },
  { key: 'neutral', label: STANCE_LABEL.neutral, color: BOX_COLORS.neutral },
  { key: 'for', label: STANCE_LABEL.for, color: BOX_COLORS.for },
]

const fmt = (n: number) => n.toLocaleString('en-US')
const plural = (n: number, one: string) => `${fmt(n)} ${n === 1 ? one : `${one}s`}`

/** Net support first (the issue's default order), then more speakers, then a stable id. */
export function sortByNetSupport<T extends DecisionStanceItem>(items: T[]): T[] {
  return [...items].sort(
    (a, b) => b.net_support - a.net_support || b.speakers_total - a.speakers_total || a.event_decision_id.localeCompare(b.event_decision_id),
  )
}

/** One bar for a decision, or `null` when no speaker is on record (show `NO_PUBLIC_COMMENT` instead of an empty bar). */
export function stanceBarRow(d: DecisionStanceItem): BarRow | null {
  if (!d.speakers_total || d.speakers_total <= 0) return null
  // Order within a side is outward from the centre axis.
  const all: BarSegment[] = [
    { key: 'question', value: d.speakers_question, side: 'left', color: QUESTION_COLOR },
    { key: 'against', value: d.speakers_against, side: 'left', color: BOX_COLORS.against },
    { key: 'neutral', value: d.speakers_neutral, side: 'right', color: BOX_COLORS.neutral },
    { key: 'for', value: d.speakers_for, side: 'right', color: BOX_COLORS.for },
  ]
  const segments = all.filter((s) => s.value > 0)
  const left = d.speakers_question + d.speakers_against
  const right = d.speakers_neutral + d.speakers_for
  const label = d.headline || 'Decision'
  const where = [d.jurisdiction_name, d.state_code].filter(Boolean).join(', ')
  const counts = [
    `${fmt(d.speakers_against)} against`,
    `${fmt(d.speakers_for)} for`,
    `${fmt(d.speakers_question)} asked a question`,
    `${fmt(d.speakers_neutral)} no side`,
  ].join(', ')
  return {
    id: d.event_decision_id,
    label,
    segments,
    endLeft: left > 0 ? fmt(left) : undefined,
    endRight: right > 0 ? fmt(right) : undefined,
    info: { cat: label, val: `${plural(d.speakers_total, 'public speaker')}: ${counts}`, sub: [where, d.meeting_date].filter(Boolean).join(' · ') || undefined },
    ariaLabel: `${label}${where ? `, ${where}` : ''}: ${plural(d.speakers_total, 'public speaker')}, ${counts}`,
  }
}

/** Bars for a list, in net-support order, and the largest side total (DivergingBars' scale). */
export function stanceBars(items: DecisionStanceItem[]): { rows: BarRow[]; maxSide: number } {
  const rows = sortByNetSupport(items)
    .map(stanceBarRow)
    .filter((r): r is BarRow => r != null)
  const maxSide = rows.reduce((m, r) => {
    const side = (s: 'left' | 'right') => r.segments.filter((g) => g.side === s).reduce((n, g) => n + g.value, 0)
    return Math.max(m, side('left'), side('right'))
  }, 0)
  return { rows, maxSide }
}
