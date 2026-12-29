// On a decision's page: the way to the whole meeting, and the other decisions made there (#5569).
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import api from '../../lib/api'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import MeetingDecisions, { type ListedDecision } from './MeetingDecisions'

export default function AlsoDecided({ meetingId, decisionId, meeting }: { meetingId: number; decisionId: string; meeting: string }) {
  // The same request, under the same key, as the meeting's own page: the two lists can't disagree, and opening it is quick.
  const { data, isPending, isError, refetch } = useQuery<{ decisions?: ListedDecision[] }>({
    queryKey: ['meeting', String(meetingId)],
    queryFn: async () => (await api.get(`/meeting/${meetingId}`)).data,
    staleTime: 5 * 60 * 1000,
  })
  const others = data?.decisions?.filter((d) => d.event_decision_id !== decisionId)
  return (
    <section aria-labelledby="also-decided" className="mb-6 rounded-2xl border border-stone-200 bg-white px-4 py-5 sm:px-6" data-testid="also-decided">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3">
        <div className="min-w-0">
          <h2 id="also-decided" className="m-0 font-display text-xl font-bold text-stone-900">
            {others?.length ? `${others.length} other ${others.length === 1 ? 'decision' : 'decisions'} from this meeting` : 'The meeting'}
          </h2>
          <p className="m-0 mt-0.5 text-sm text-stone-700">
            {meeting}
            {others?.length === 0 && '. This is its only decision on record.'}
          </p>
        </div>
        <Link
          to={`/meetings/${meetingId}`}
          className="inline-flex min-h-[44px] items-center rounded-full border border-[#0f766e] bg-white px-4 text-sm font-semibold text-[#0f766e] hover:bg-teal-50"
        >
          Open the whole meeting
        </Link>
      </div>
      {isPending && <PanelSkeleton what="the meeting’s other decisions" minHeight={160} className="mt-2" />}
      {isError && !data && <LoadError what="the meeting’s other decisions" onRetry={() => refetch()} className="mt-2" />}
      {others && others.length > 0 && <div className="mt-2"><MeetingDecisions decisions={others} first={3} /></div>}
    </section>
  )
}
