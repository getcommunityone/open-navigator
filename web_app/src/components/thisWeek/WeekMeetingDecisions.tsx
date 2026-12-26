// "Decisions made" for a week whose edition lists none itself (#5386, #5402): the decisions on each of the week's meeting
// records. The number in the heading is the number of rows listed. The card shows only when each meeting's rows also
// equal the count on its line below (#5103); while any meeting is loading, fails or disagrees there is no card.
import { useQueries } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import type { EditionLine } from '../../api/editions'
import api from '../../lib/api'
import { isProcedural, outcomeLabel } from '../../utils/decisionOutcome'

interface MeetingDecision {
  event_decision_id: string
  headline?: string | null
  outcome?: string | null
}

const SHOWN_FIRST = 5

async function fetchDecisions(videoId: string): Promise<MeetingDecision[]> {
  const byVideo = await api.get<{ event_meeting_id?: number | null }>(`/meeting/by-video/${encodeURIComponent(videoId)}`)
  const id = byVideo.data?.event_meeting_id
  if (!id) return []
  const detail = await api.get<{ decisions?: MeetingDecision[] }>(`/meeting/${id}`)
  return detail.data?.decisions ?? []
}

export default function WeekMeetingDecisions({ meetings }: { meetings: EditionLine[] }) {
  const read = meetings.filter((m) => (m.decision_count ?? 0) > 0 && m.source_id)
  const queries = useQueries({
    queries: read.map((m) => ({
      queryKey: ['this-week', 'meeting-decisions', m.source_id],
      queryFn: () => fetchDecisions(m.source_id as string),
      staleTime: 15 * 60_000,
      retry: 1,
    })),
  })
  const agrees = (m: EditionLine, i: number) =>
    queries[i]!.data?.filter((d) => d.headline?.trim()).length === m.decision_count
  if (read.length === 0 || !read.every(agrees)) return null

  const rows = read.flatMap((m, i) =>
    queries[i]!.data!.filter((d) => d.headline?.trim()).map((d) => ({ ...d, meeting: m.title ?? m.body_name ?? 'Meeting' })),
  )
  if (rows.length === 0) return null
  // Votes that only run the meeting (its agenda, minutes, adjournment) go last.
  const sorted = [...rows].sort((a, b) => Number(isProcedural(a.headline)) - Number(isProcedural(b.headline)))

  const row = (d: (typeof rows)[number]) => {
    const outcome = outcomeLabel(d.outcome)
    return (
      <li key={d.event_decision_id} className="py-2.5">
        <Link to={`/decisions/${encodeURIComponent(d.event_decision_id)}`} className="otw-serif block text-[15px] font-bold leading-snug text-gray-900 hover:underline">
          {d.headline}
        </Link>
        <p className="mt-1 text-xs font-medium text-stone-600">{[d.meeting, outcome].filter(Boolean).join(' · ')}</p>
      </li>
    )
  }

  return (
    <section className="otw-section" data-testid="week-meeting-decisions">
      <div className="otw-section__head">
        <h2 className="otw-section__title">Decisions made</h2>
        <span className="otw-section__kicker" data-testid="week-meeting-decisions-count">
          {rows.length.toLocaleString('en-US')} {rows.length === 1 ? 'decision' : 'decisions'}
        </span>
      </div>
      <ul className="divide-y divide-stone-200/80">{sorted.slice(0, SHOWN_FIRST).map(row)}</ul>
      {sorted.length > SHOWN_FIRST && (
        <details className="mt-1">
          <summary className="cursor-pointer py-2 text-sm font-semibold text-[#1d6b5f]">
            Show the other {(sorted.length - SHOWN_FIRST).toLocaleString('en-US')}
          </summary>
          <ul className="divide-y divide-stone-200/80">{sorted.slice(SHOWN_FIRST).map(row)}</ul>
        </details>
      )}
    </section>
  )
}
