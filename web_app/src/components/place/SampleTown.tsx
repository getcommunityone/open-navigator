// What My Town looks like, for a reader who hasn't chosen a town (#5542, from the prototype of 2026-12-28): one real town's
// newest decisions and what is coming up there, under words that say whose they are. The API picks the town (#5489).
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchEditionSample } from '../../api/editions'
import { fetchMeetings } from '../../api/meetings'
import { usePlaceEvents } from '../../hooks/usePlaceEvents'
import { useTownComingUp } from '../../hooks/useTownComingUp'
import { justDecided, localIsoDate, nextUp } from '../../utils/townFront'
import { townPath } from '../../utils/townPaths'
import JustDecided from './JustDecided'
import NextUp from './NextUp'

export default function SampleTown() {
  const today = localIsoDate(new Date())
  const sample = useQuery({ queryKey: ['editions', 'sample'], queryFn: fetchEditionSample, staleTime: 60 * 60_000, retry: 1 })
  const id = sample.data?.jurisdiction_id ?? undefined
  const label = sample.data?.display_name ?? ''
  const meetings = useQuery({
    queryKey: ['town', 'latest-meetings', id],
    queryFn: () => fetchMeetings({ jurisdictionId: id!, sort: 'recent', limit: 20 }).then((r) => r.items),
    enabled: Boolean(id),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const events = usePlaceEvents(id)
  const comingUp = useTownComingUp({ id, rollup: false, newest: null, today, ready: Boolean(id) })
  const shown = justDecided(meetings.data)
  // An example is an extra: while it loads, or when there is none to show, the page is simply the box that asks for a town.
  if (!id || !label || shown.length === 0) return null
  const place = { jurisdiction_id: id, name: label.split(',')[0]! }
  // One list of two kinds: with either one missing it would read as if the town had none, so it waits for both.
  const both = !comingUp.isPending && !comingUp.isError && events.isSuccess
  const items = both ? nextUp(comingUp.items, events.data.events, today) : []
  return (
    <section aria-labelledby="sample-town" className="mt-10" data-testid="sample-town">
      <div className="mb-5 flex flex-wrap items-center gap-x-4 gap-y-1 rounded-md border border-teal-200 bg-[#ecfdf5] px-4 py-3">
        <h2 id="sample-town" className="m-0 basis-full text-[15px] font-bold leading-snug text-gray-900 sm:flex-1 sm:basis-0">
          An example: this is {label}. Yours has its own.
        </h2>
        <Link to={townPath(id)} className="inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline">
          Open {place.name}’s page
        </Link>
      </div>
      <div className={`grid gap-8 ${items.length > 0 ? 'lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)] lg:gap-10' : ''}`}>
        <div className="min-w-0">
          <JustDecided meetings={shown} decided today={today} of={place.name} />
        </div>
        {items.length > 0 && (
          <div className="min-w-0">
            <NextUp items={items} place={place} today={today} meetings={comingUp.total} events={events.data?.total ?? 0} />
          </div>
        )}
      </div>
    </section>
  )
}
