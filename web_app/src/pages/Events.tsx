import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchEvents } from '../api/localEvents'
import LoadError from '../components/loading/LoadError'
import PanelSkeleton from '../components/loading/PanelSkeleton'
import LocalEventList, { LocalEventSource } from '../components/place/LocalEventList'
import { useTopicStories } from '../hooks/useTopicStories'
import { STATE_CODES } from '../lib/usStates'
import { outcomeCardHref } from '../utils/homeOutcomes'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'

/**
 * `/events` (#4143, #4223): the upcoming events we hold for `?state=&city=`, or everywhere, then each live topic's Coming up
 * screen (real upcoming meetings and hearings) and Places. Events come only from their hosts' own calendars; with none for
 * the scope, the page says so and shows no example (CLAUDE.md, No Fabricated Data).
 */
export default function Events() {
  const [params] = useSearchParams()
  const rawState = (params.get('state') ?? '').trim().toUpperCase()
  const stateCode = STATE_CODES.includes(rawState) ? rawState : null
  const city = stateCode ? (params.get('city') ?? '').trim() || null : null
  const place = !stateCode ? null : city ? `${city}, ${stateCode}` : (STATE_CODE_TO_NAME[stateCode] ?? stateCode)
  const { live, pending, failed } = useTopicStories()
  const events = useQuery({
    queryKey: ['events', stateCode, city],
    queryFn: () => fetchEvents({ state: stateCode, city }),
    staleTime: 30 * 60_000,
    retry: 1,
  })

  const places = new URLSearchParams()
  if (stateCode) places.set('state', stateCode)
  if (city) places.set('city', city)
  const placesQuery = places.toString()

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
      <h1 className="text-3xl font-bold text-gray-900">Events{place ? ` · ${place}` : ''}</h1>
      {events.isPending && <PanelSkeleton what="events" minHeight={240} />}
      {events.isError && <LoadError what="events" onRetry={() => void events.refetch()} />}
      {events.data && events.data.events.length === 0 && (
        <p className="mt-2 text-gray-700" data-testid="no-events">
          We have no upcoming events{place ? ` for ${place}` : ''} yet. We read only a few calendars so far.{' '}
          {place && (
            <Link to="/events" className="font-semibold text-teal-800 underline">
              See events everywhere
            </Link>
          )}
        </p>
      )}
      {events.data && events.data.events.length > 0 && (
        <div className="mt-2">
          <p className="text-gray-700">
            {events.data.total.toLocaleString()} upcoming {events.data.total === 1 ? 'event' : 'events'}
            {place ? '' : ' in the places we read calendars for'}
            {events.data.total > events.data.events.length ? `. The next ${events.data.events.length} are below.` : '.'}
          </p>
          <LocalEventList events={events.data.events} showPlace={!city} filters />
          <LocalEventSource events={events.data.events} />
        </div>
      )}

      <section className="mt-6 rounded-lg border border-gray-200 bg-white p-5" aria-labelledby="events-topics">
        <h2 id="events-topics" className="text-xl font-bold text-gray-900">
          Public meetings coming up, by topic
        </h2>
        {pending ? (
          <p className="mt-2 text-sm text-gray-600">Loading topics…</p>
        ) : failed ? (
          <p className="mt-2 text-sm text-gray-600" role="alert">
            We couldn't load the topics. Please try again.
          </p>
        ) : (
          <ul className="mt-3 flex flex-wrap gap-2">
            {live.map((s) => (
              <li key={s.id}>
                <Link
                  to={outcomeCardHref(s.id, { stateCode, city }, 'upcoming') ?? `/stories/${s.id}`}
                  className="inline-block rounded-full border border-gray-300 px-4 py-2 text-sm font-medium text-gray-900 hover:bg-gray-50"
                >
                  {s.title}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <Link
        to={placesQuery ? `/jurisdictions?${placesQuery}` : '/jurisdictions'}
        className="mt-6 inline-block rounded-lg bg-primary-600 px-6 py-3 font-semibold text-white hover:bg-primary-700"
      >
        Find a place's meetings
      </Link>
    </div>
  )
}
