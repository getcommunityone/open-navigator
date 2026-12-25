import { useQueries } from '@tanstack/react-query'
import api from '../../lib/api'
import { isProcedural, outcomeTone } from '../../utils/decisionOutcome'
import ChartFrame from '../chart/ChartFrame'
import HowCalculated from '../stance/HowCalculated'

export interface BreakdownDecision {
  event_decision_id: string
  headline?: string | null
  primary_theme?: string | null
  outcome?: string | null
}

interface DecisionVoteLite {
  vote_tally?: { yes?: number | null; no?: number | null } | null
}

const BAR = '#0f766e'
const OUTCOMES = [
  { key: 'approved', label: 'approved', color: '#15803d' },
  { key: 'denied', label: 'denied', color: '#b91c1c' },
  { key: 'held', label: 'on hold', color: '#b45309' },
  { key: 'other', label: 'other', color: '#57534e' },
] as const
const METHOD =
  "Counts only this meeting's recorded decisions, each under its main topic. Votes on the agenda and minutes are left out."

/** One meeting's decisions by topic and outcome (#5280): never a mix of meetings. */
export function meetingBreakdown(decisions: readonly BreakdownDecision[]) {
  const kept = decisions.filter((d) => !isProcedural(d.headline))
  const counts = new Map<string, number>()
  const outcomes = { approved: 0, denied: 0, held: 0, other: 0 }
  for (const d of kept) {
    const theme = (d.primary_theme || 'Other').trim()
    counts.set(theme, (counts.get(theme) ?? 0) + 1)
    const tone = outcomeTone(d.outcome)
    outcomes[tone === 'neutral' ? 'other' : tone] += 1
  }
  const total = kept.length
  const topics = Array.from(counts.entries())
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([label, count]) => ({ label, count, pct: Math.round((count / total) * 100) }))
  return { topics, total, skipped: decisions.length - total, ids: kept.map((d) => d.event_decision_id), ...outcomes }
}

/** A recorded count: a whole number, or a string of one. Anything else is not on record, never zero. */
function voteCount(v: unknown): number | null {
  return /^\d+$/.test(String(v ?? '')) ? Number(v) : null
}

/** Adds only the tallies that record both sides, and says how many decisions that covers. */
export function voteTotals(tallies: readonly (DecisionVoteLite['vote_tally'] | undefined)[]) {
  const sum = { yes: 0, no: 0, counted: 0 }
  for (const t of tallies) {
    const yes = voteCount(t?.yes)
    const no = voteCount(t?.no)
    if (yes === null || no === null) continue
    sum.yes += yes
    sum.no += no
    sum.counted += 1
  }
  return sum
}

export function breakdownTitle({ topics, total }: ReturnType<typeof meetingBreakdown>): string {
  const [first, second] = topics
  // "Other" is the decisions with no topic on record, so it never leads.
  if (first && first.label !== 'Other' && first.count > (second?.count ?? 0)) return `${first.label} came up most: ${first.count} of ${total} decisions at this meeting`
  return 'What this meeting decided, by topic'
}

export default function DiscussionBreakdown({ decisions }: { decisions: readonly BreakdownDecision[] }) {
  const data = meetingBreakdown(decisions)
  const show = data.total >= 2
  const votes = useQueries({
    queries: (show ? data.ids : []).map((id) => ({
      queryKey: ['decision-votes', id],
      staleTime: 30 * 60_000,
      retry: 0,
      queryFn: async () => (await api.get<DecisionVoteLite>(`/decision/${encodeURIComponent(id)}`)).data,
    })),
  })

  if (!show) return null

  // No total until every request has answered: a partial one would read as the whole.
  const votesRead = votes.every((v) => v.isSuccess)
  const { yes, no, counted } = voteTotals(votesRead ? votes.map((v) => v.data?.vote_tally) : [])

  return (
    <ChartFrame
      titleAs="h2"
      title={breakdownTitle(data)}
      titleClassName="text-lg font-bold text-gray-900"
      className="bg-white rounded-lg shadow-sm p-6 mb-6"
      caption={`Share of this meeting's decisions${data.skipped > 0 ? '. Votes on the agenda and minutes are left out' : ''}`}
      legend={[{ key: 'share', label: 'Decisions on the topic', color: BAR }]}
      controls={<HowCalculated caption={{ basis: null, method: METHOD }} />}
      rootProps={{ 'data-testid': 'discussion-breakdown' }}
    >
      <p className="mb-3 flex flex-wrap gap-x-3 text-sm font-semibold" data-testid="outcomes-summary-strip">
        {OUTCOMES.filter((o) => data[o.key] > 0).map((o) => (
          <span key={o.key} style={{ color: o.color }}>
            {data[o.key]} {o.label}
          </span>
        ))}
      </p>
      <ul className="space-y-2.5">
        {data.topics.map((row) => (
          <li key={row.label} className="grid grid-cols-[minmax(140px,1fr)_1fr] items-center gap-3 sm:grid-cols-[minmax(200px,280px)_1fr]">
            <span className="text-sm text-stone-800">{row.label}</span>
            <div className="flex items-center gap-2.5">
              {/* 0–100% of the width left after the number, so a bar's length is its share. */}
              <div aria-hidden="true" className="h-4 rounded-r" style={{ width: `${row.pct * 0.78}%`, background: BAR }} />
              <span className="shrink-0 text-sm font-semibold tabular-nums text-stone-900">{row.pct}%</span>
            </div>
          </li>
        ))}
      </ul>
      {counted > 0 && (
        <p className="mt-4 border-t border-stone-200 pt-3 text-sm text-stone-700">
          Votes recorded on {counted} of {data.total} decisions: {yes.toLocaleString()} yes · {no.toLocaleString()} no
        </p>
      )}
    </ChartFrame>
  )
}
