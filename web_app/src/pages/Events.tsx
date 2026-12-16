import { Link, useSearchParams } from 'react-router-dom'
import { useTopicStories } from '../hooks/useTopicStories'
import { STATE_CODES } from '../lib/usStates'
import { outcomeCardHref } from '../utils/homeOutcomes'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'

/**
 * `/events` (#4143): we have no events calendar, and the page says so. It shows no example events (CLAUDE.md, No Fabricated
 * Data). It links to what we do hold: each live topic's Coming up screen (real upcoming meetings and hearings) and Places,
 * where a place opens its meetings. The place in `?state=&city=` is named and carried into every link.
 */
export default function Events() {
  const [params] = useSearchParams()
  const rawState = (params.get('state') ?? '').trim().toUpperCase()
  const stateCode = STATE_CODES.includes(rawState) ? rawState : null
  const city = stateCode ? (params.get('city') ?? '').trim() || null : null
  const place = !stateCode ? null : city ? `${city}, ${stateCode}` : (STATE_CODE_TO_NAME[stateCode] ?? stateCode)
  const { live, pending, failed } = useTopicStories()

  const places = new URLSearchParams()
  if (stateCode) places.set('state', stateCode)
  if (city) places.set('city', city)
  const placesQuery = places.toString()

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
      <h1 className="text-3xl font-bold text-gray-900">Events{place ? ` · ${place}` : ''}</h1>
      <p className="mt-2 text-gray-700" data-testid="no-calendar">
        We don't have an events calendar yet. You can see which meetings are coming up on a topic, or find a place
        and open the meetings we have on record for it.
      </p>

      <section className="mt-6 rounded-lg border border-gray-200 bg-white p-5" aria-labelledby="events-topics">
        <h2 id="events-topics" className="text-xl font-bold text-gray-900">
          Coming up, by topic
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
