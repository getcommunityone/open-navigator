// The words at the top of a decision's and a meeting's page (#5569): dates, results and votes, only as the record gives them.
import { formatDateOnly } from '../../lib/dates'
import { outcomeTone, type OutcomeTone } from '../../utils/decisionOutcome'
import { voteTally } from '../../utils/reels'

/** The result colours the cards and Reels use (components/place/StoryCard.css). The word is always beside the colour. */
export const TONE_CLASS: Record<OutcomeTone, string> = {
  approved: 'bg-[#bbf7d0] text-[#14532d]',
  held: 'bg-[#fde68a] text-[#451a03]',
  denied: 'bg-[#fecaca] text-[#7f1d1d]',
  neutral: 'bg-[#e7e5e4] text-[#1c1917]',
}

/** "December 14, 2026", or null when the record gives no date. */
export function recordDate(date: string | null | undefined): string | null {
  return date ? formatDateOnly(date, { month: 'long', day: 'numeric', year: 'numeric' }) : null
}

/** Whether a body's name already gives this day ("City Council December 14, 2026", "Board 12/14/26"). A year alone doesn't. */
function givesDay(name: string, date: string, day: string): boolean {
  const [m, d] = [Number(date.slice(5, 7)), Number(date.slice(8, 10))]
  return new RegExp(`\\b(${day.slice(0, 3)}[a-z]*\\.? 0?${d}\\b|0?${m}[/.-]0?${d}[/.-])`, 'i').test(name)
}

const MONTH = '(jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec)[a-z]*'
const A_DAY = new RegExp(`\\b(\\d{1,4}[/.-]\\d{1,2}[/.-]\\d{1,4}|${MONTH}\\.? \\d{1,2}(st|nd|rd|th)?|\\d{1,2}(st|nd|rd|th)? ${MONTH})\\b`, 'i')

/** The day of a recording whose title gives none; null when the title already does ("Council 12/28/2026", "12 October"). */
export function dayBeside(title: string, date: string | null | undefined): string | null {
  return A_DAY.test(title) ? null : recordDate(date)
}

/** "City Council, December 14, 2026". A body whose own name already gives the day keeps it as it is. */
export function meetingName(body: string | null | undefined, date: string | null | undefined): string {
  const name = body?.trim() || 'Public meeting'
  const day = recordDate(date)
  return !date || !day || givesDay(name, date, day) ? name : `${name}, ${day}`
}

/**
 * "4–0 vote", only when the record counts at least one vote: a 0–0 count is a count nobody took. When it counts one side
 * only, it gives that side ("8 yes votes recorded"): the other is unknown, never 0.
 */
export function voteLabel(yes: number | null | undefined, no: number | null | undefined): string | null {
  if (!((yes ?? 0) + (no ?? 0) > 0)) return null
  const tally = voteTally(yes ?? null, no ?? null)
  if (tally) return `${tally} vote`
  const [count, side] = yes ? [yes, 'yes'] : [no, 'no']
  return `${count} ${side} ${count === 1 ? 'vote' : 'votes'} recorded`
}

/** The vote beside a result. A decision with no count says so; one that was only discussed says nothing. */
export function voteWords(outcome: string | null | undefined, yes?: number | null, no?: number | null): string | null {
  return voteLabel(yes, no) ?? (outcomeTone(outcome) === 'neutral' ? null : 'No vote count recorded')
}

export interface ResultCount {
  tone: OutcomeTone
  count: number
  word: string
}

const ORDER: { tone: OutcomeTone; word: string }[] = [
  { tone: 'approved', word: 'approved' },
  { tone: 'denied', word: 'denied' },
  { tone: 'held', word: 'on hold' },
  { tone: 'neutral', word: 'other' },
]

/** A meeting's decisions by result, every one listed on its page counted once. */
export function resultCounts(decisions: readonly { outcome?: string | null }[]): ResultCount[] {
  return ORDER.map(({ tone, word }) => ({ tone, word, count: decisions.filter((d) => outcomeTone(d.outcome) === tone).length })).filter((r) => r.count > 0)
}

/** The topic of a meeting, only when more than half of its decisions are on it. */
export function mainTopic(decisions: readonly { primary_theme?: string | null }[]): string | null {
  const counts = new Map<string, number>()
  for (const d of decisions) {
    const t = d.primary_theme?.trim()
    if (t && t.toLowerCase() !== 'other') counts.set(t, (counts.get(t) ?? 0) + 1)
  }
  const [top] = [...counts].sort((a, b) => b[1] - a[1])
  return top && top[1] * 2 > decisions.length ? top[0] : null
}
