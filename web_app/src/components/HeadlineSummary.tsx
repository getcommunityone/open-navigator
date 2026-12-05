import type { ReactNode } from 'react'

/**
 * AI meeting headlines (#1846). The API adds nullable `headline_*` fields to meeting
 * cards, the meeting detail and topic meetings. A headline is written by an AI from
 * part of the transcript, so it is always labelled, and it only fills a gap: a
 * meeting that already has a full analysis summary or title shows that, unchanged.
 * No headline means nothing is rendered (never fabricated, CLAUDE.md).
 */

export type HeadlineOutcome = 'approved' | 'denied' | 'tabled' | 'continued' | 'discussed' | 'unclear'

export interface HeadlineDecision {
  headline: string | null
  outcome: string | null
}

export interface HeadlineFields {
  headline_title?: string | null
  headline_summary?: string | null
  headline_decisions?: HeadlineDecision[] | null
  headline_source?: 'ai_headline' | null
}

export const AI_SUMMARY_LABEL = 'AI summary'
export const AI_SUMMARY_TOOLTIP =
  'Written by an AI from part of the meeting transcript; may miss items.'

const OUTCOME_LABELS: Record<HeadlineOutcome, string> = {
  approved: 'Approved',
  denied: 'Denied',
  tabled: 'Tabled',
  continued: 'Continued',
  discussed: 'Discussed',
  unclear: 'Unclear',
}

/** Display label for an outcome; an unknown value reads "Unclear" (never guessed). */
export function outcomeLabel(outcome?: string | null): string {
  const key = (outcome ?? '').trim().toLowerCase() as HeadlineOutcome
  return OUTCOME_LABELS[key] ?? OUTCOME_LABELS.unclear
}

const clean = (s?: string | null) => (s ?? '').trim()

/** Max decisions listed on a card. */
export const MAX_HEADLINE_DECISIONS = 3

/** The decisions worth listing: have text, capped. */
export function headlineDecisions(h: HeadlineFields, max = MAX_HEADLINE_DECISIONS): HeadlineDecision[] {
  return (h.headline_decisions ?? []).filter((d) => clean(d.headline)).slice(0, max)
}

export interface HeadlineChoice {
  title: string
  summary: string
  decisions: HeadlineDecision[]
}

/**
 * Precedence: an existing analysis summary/title always wins (returns null); else a
 * headline with both title and summary; else null (today's blank/empty state).
 */
export function pickHeadline(hasAnalysis: boolean, h: HeadlineFields): HeadlineChoice | null {
  if (hasAnalysis) return null
  const title = clean(h.headline_title)
  const summary = clean(h.headline_summary)
  if (!title || !summary) return null
  return { title, summary, decisions: headlineDecisions(h) }
}

export function AiSummaryLabel() {
  return (
    <span
      title={AI_SUMMARY_TOOLTIP}
      className="inline-flex cursor-help items-center rounded-full bg-slate-100 px-2 py-0.5 text-[10.5px] font-semibold uppercase tracking-wide text-slate-600"
    >
      {AI_SUMMARY_LABEL}
    </span>
  )
}

/** Neutral chip: the same slate colour for every outcome, so none reads as good or bad. */
export function OutcomeChip({ outcome }: { outcome?: string | null }) {
  return (
    <span
      data-outcome={clean(outcome).toLowerCase() || 'unclear'}
      className="inline-flex shrink-0 items-center rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-semibold text-slate-700"
    >
      {outcomeLabel(outcome)}
    </span>
  )
}

/** Up to 3 decisions as "<headline> · <Outcome>". */
export function HeadlineDecisionList({ decisions }: { decisions: HeadlineDecision[] }) {
  if (decisions.length === 0) return null
  return (
    <ul className="mt-2 space-y-1" aria-label="Decisions (AI summary)">
      {decisions.map((d, i) => (
        <li key={i} className="flex items-start gap-1.5 text-[12.5px] leading-snug text-gray-700">
          <span className="min-w-0">{clean(d.headline)}</span>
          <span aria-hidden>·</span>
          <OutcomeChip outcome={d.outcome} />
        </li>
      ))}
    </ul>
  )
}

/**
 * The summary body of a headline: label, clamped summary, decisions. The host card
 * renders the title as its own line (see pickHeadline) unless `showTitle` is set.
 * Renders nothing unless the meeting has no analysis and a headline exists.
 */
export default function HeadlineSummary({
  hasAnalysis,
  headline,
  showTitle = false,
  clamp = true,
  children,
}: {
  hasAnalysis: boolean
  headline: HeadlineFields
  showTitle?: boolean
  clamp?: boolean
  children?: ReactNode
}) {
  const pick = pickHeadline(hasAnalysis, headline)
  if (!pick) return null
  return (
    <div data-testid="headline-summary" className="mt-2">
      <div className="mb-1 flex items-center gap-2">
        <AiSummaryLabel />
      </div>
      {showTitle && <p className="text-sm font-semibold text-gray-900">{pick.title}</p>}
      <p className={`text-[13.5px] leading-snug text-[#56635e] ${clamp ? 'line-clamp-3' : ''}`}>{pick.summary}</p>
      <HeadlineDecisionList decisions={pick.decisions} />
      {children}
    </div>
  )
}
