import { useQuery } from '@tanstack/react-query'
import { fetchMeetingPlaces, type MeetingPlacesStatus } from '../../api/batchJobs'
import { formatUsd } from './spendLogic'

// #5463: what the nightly meeting-places job has read and what it cost.

export function MeetingPlacesView({ data }: { data: MeetingPlacesStatus }) {
  const count = (n: number) => n.toLocaleString('en-US')
  const rows: [string, string][] = [
    ['Meetings read', `${count(data.meetings_read)} (${count(data.meetings_read_24h)} in the last 24 hours)`],
    ['Places found', count(data.places)],
    ['Places with a census tract', count(data.places_with_tract)],
    ['Private homes (tract only)', count(data.private_homes)],
    ['Model cost', `${formatUsd(data.cost_usd)} (${formatUsd(data.cost_24h_usd)} in the last 24 hours)`],
    ['Batches waiting', count(data.batches_waiting)],
  ]
  return (
    <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm" aria-label="Meeting places">
      <div className="border-b border-slate-100 px-4 py-2 text-[10px] font-semibold text-slate-400">Meeting places</div>
      <dl className="divide-y divide-slate-100 text-sm">
        {rows.map(([label, value]) => (
          <div key={label} className="flex justify-between gap-4 px-4 py-1.5">
            <dt className="text-slate-500">{label}</dt>
            <dd className="text-right tabular-nums text-slate-800">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

export default function MeetingPlacesPanel() {
  const { data, isPending, isError } = useQuery({
    queryKey: ['batch-meeting-places'],
    queryFn: fetchMeetingPlaces,
    staleTime: 60_000,
    retry: 1,
  })
  if (isPending) return null
  if (isError || !data) {
    return (
      <section className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500 shadow-sm">
        Meeting places status is unavailable.
      </section>
    )
  }
  return <MeetingPlacesView data={data} />
}
