// What a town's latest meetings decided, in one bar (#5595): how many decisions were approved, denied or put off, in the newest
// meetings we have read. It counts those meetings only, and says so.
import { useQuery } from '@tanstack/react-query'
import { fetchMeetings } from '../../api/meetings'
import api from '../../lib/api'
import { isProcedural, outcomeTone } from '../../utils/decisionOutcome'
import ChartFrame from '../chart/ChartFrame'
import PhoneFold from '../PhoneFold'

/** How many of the newest meetings are looked at. */
const LATEST = 6

export interface MeetingDecisionLite {
  headline?: string | null
  outcome?: string | null
  vote_yes?: number | null
  vote_no?: number | null
}

const RESULTS = [
  { key: 'approved', label: 'Approved', color: '#15803d' },
  { key: 'denied', label: 'Denied', color: '#b91c1c' },
  { key: 'held', label: 'On hold', color: '#b45309' },
  { key: 'neutral', label: 'Other', color: '#78716c' },
] as const

/** The decisions of the meetings read, by result, and the votes of those whose record gives both sides. */
// eslint-disable-next-line react-refresh/only-export-components
export function latestResults(meetings: readonly (readonly MeetingDecisionLite[])[]) {
  const kept = meetings.flat().filter((d) => !isProcedural(d.headline)) // agenda and minutes votes (#5093)
  const by = { approved: 0, denied: 0, held: 0, neutral: 0 }
  const votes = { yes: 0, no: 0, decisions: 0 }
  for (const d of kept) {
    by[outcomeTone(d.outcome)] += 1
    if (d.vote_yes == null || d.vote_no == null) continue
    votes.yes += d.vote_yes
    votes.no += d.vote_no
    votes.decisions += 1
  }
  return { total: kept.length, meetings: meetings.length, by, votes }
}

type Results = ReturnType<typeof latestResults>

const s = (n: number, word: string) => `${n.toLocaleString('en-US')} ${word}${n === 1 ? '' : 's'}`

/** The drawing, apart from its request, so it is tested without one. */
export function LatestResultsView({ data, placeName }: { data: Results | undefined; placeName: string }) {
  if (!data || data.total === 0) return null
  const shown = RESULTS.filter((r) => data.by[r.key] > 0)
  return (
    <PhoneFold title="Results of the latest meetings" testId="latest-results">
      <ChartFrame
        className="mt-3 rounded-xl border border-gray-200 bg-white p-4 sm:p-5"
        titleAs="h3"
        titleClassName="!text-lg !font-bold"
        title={`${data.by.approved.toLocaleString('en-US')} of ${s(data.total, 'decision')} approved in ${placeName}’s latest ${data.meetings === 1 ? 'meeting' : `${data.meetings} meetings`}`}
        legend={shown.map((r) => ({ key: r.key, label: `${r.label}: ${data.by[r.key].toLocaleString('en-US')}`, color: r.color }))}
        titleSupport={`Counts the decisions of the ${data.meetings === 1 ? 'newest meeting' : `${data.meetings} newest meetings`} we have read, by the result on the record. Votes on the agenda and minutes are left out. Other is a result that is none of the three, such as a briefing or an item introduced for a later vote.`}
      >
        <div className="mt-3 flex h-4 w-full gap-0.5 overflow-hidden rounded" aria-hidden="true">
          {shown.map((r) => <span key={r.key} data-result={r.key} style={{ flexGrow: data.by[r.key], flexBasis: 0, backgroundColor: r.color }} />)}
        </div>
        <p className="m-0 mt-3 text-[15px] text-gray-700" data-testid="latest-results-votes">
          {data.votes.decisions > 0
            ? `Votes recorded on ${data.votes.decisions} of them: ${data.votes.yes.toLocaleString('en-US')} yes, ${data.votes.no.toLocaleString('en-US')} no.`
            : 'No vote counts on record for these decisions.'}
        </p>
      </ChartFrame>
    </PhoneFold>
  )
}

export default function LatestResults({ jurisdictionId, placeName }: { jurisdictionId: string; placeName: string }) {
  const { data } = useQuery({
    queryKey: ['town', 'latest-results', jurisdictionId],
    staleTime: 30 * 60_000,
    retry: 0,
    queryFn: async () => {
      const { items } = await fetchMeetings({ jurisdictionId, sort: 'recent', limit: LATEST })
      // A listed meeting we haven't read has no record of its own to ask for (#5628).
      const read = items.filter((m) => m.meeting_id != null)
      const records = await Promise.all(read.map((m) => api.get<{ decisions?: MeetingDecisionLite[] }>(`/meeting/${m.meeting_id}`).then((r) => r.data, () => null)))
      return latestResults(records.flatMap((r) => (r ? [r.decisions ?? []] : [])))
    },
  })
  return <LatestResultsView data={data} placeName={placeName} />
}
