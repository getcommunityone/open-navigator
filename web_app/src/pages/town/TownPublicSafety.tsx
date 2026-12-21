// The Public Safety tab of Your town (#4225, #5009): the fire and EMS stations and police stations here from the USGS
// National Structures Dataset, plus public-safety news (gated to local government actions, no private names) and
// upcoming public-safety events from the town's own feeds.
import { Link } from 'react-router-dom'
import type { LocalEvent } from '../../api/localEvents'
import type { NewsItem } from '../../api/news'
import type { PlacePublicSafety, SafetyStation } from '../../api/placePublicSafety'
import LoadError from '../../components/loading/LoadError'
import PanelSkeleton from '../../components/loading/PanelSkeleton'
import LocalEventList, { LocalEventSource } from '../../components/place/LocalEventList'
import PlaceNewsList from '../../components/place/PlaceNewsList'
import TownFollow from '../../components/place/TownFollow'
import { usePlaceEvents } from '../../hooks/usePlaceEvents'
import { usePlacePublicSafetyNews } from '../../hooks/usePlaceNews'
import { usePlacePublicSafety } from '../../hooks/usePlacePublicSafety'
import { townPath } from '../../utils/townPaths'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import { townLabel, useTown } from './TownLayout'

const count = (n: number, one: string, many: string) => `${n.toLocaleString()} ${n === 1 ? one : many}`

const PUBLIC_SAFETY_EVENT_RE =
  /\b(police|firefighter|fire department|fire safety|fire station|ems|sheriff|public safety|neighborhood watch|emergency|preparedness|first responder|cpr|smoke alarm|national night out|coffee with a cop|touch[- ]a[- ]truck|rescue|hazmat|active shooter|crime prevention)\b/i

/** Whether an upcoming local event is related to public safety (#5009). */
export function isPublicSafetyEvent(e: Pick<LocalEvent, 'title' | 'host_name' | 'location'>): boolean {
  return PUBLIC_SAFETY_EVENT_RE.test([e.title, e.host_name, e.location].filter(Boolean).join(' '))
}

/** Directions to a station: to its point when we have one, else to its address. Null when we have neither. */
export function directionsHref(s: Pick<SafetyStation, 'lat' | 'lon' | 'address' | 'city' | 'zip'>): string | null {
  if (s.lat != null && s.lon != null) return `https://www.google.com/maps/dir/?api=1&destination=${s.lat},${s.lon}`
  const where = [s.address, s.city, s.zip].filter(Boolean).join(', ')
  return where ? `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(where)}` : null
}

function StationRow({ s }: { s: SafetyStation }) {
  const to = directionsHref(s)
  return (
    <li className="px-4 py-4">
      <h3 className="font-bold text-gray-900">{s.name}</h3>
      <p className="text-sm text-gray-700">{[s.address, [s.city, s.zip].filter(Boolean).join(' ')].filter(Boolean).join(', ')}</p>
      {to && (
        <a href={to} target="_blank" rel="noopener noreferrer" className="mt-1 inline-block py-1 text-sm font-semibold text-teal-800 underline">
          Directions
        </a>
      )}
    </li>
  )
}

const GROUPS = [
  { kind: 'fire_ems', one: 'fire or EMS station', many: 'fire and EMS stations' },
  { kind: 'police', one: 'police station', many: 'police stations' },
] as const

export function PublicSafetyBody({ data, place }: { data: PlacePublicSafety; place: { name: string; jurisdiction_type: string } }) {
  if (data.stations.length === 0)
    return (
      <p className="mt-4 rounded-lg border border-gray-200 bg-white p-6 text-gray-700" data-testid="no-stations">
        We have no fire, EMS or police stations on file for {place.name}.
      </p>
    )
  return (
    <>
      {GROUPS.map((g) => {
        const rows = data.stations.filter((s) => s.kind === g.kind)
        if (rows.length === 0) return null
        return (
          <section key={g.kind} className="mt-8" aria-labelledby={`stations-${g.kind}`} data-testid={`stations-${g.kind}`}>
            <h2 id={`stations-${g.kind}`} className="text-2xl font-bold text-gray-900">
              {count(rows.length, g.one, g.many).replace(/^./, (c) => c.toUpperCase())}
            </h2>
            <ul className="mt-3 divide-y divide-gray-100 overflow-hidden rounded-lg border border-gray-200 bg-white sm:grid sm:grid-cols-2 sm:divide-y-0">
              {rows.map((s) => (
                <StationRow key={s.station_id} s={s} />
              ))}
            </ul>
          </section>
        )
      })}
      <p className="mt-4 text-sm text-gray-600" data-testid="stations-source">
        From the U.S. Geological Survey’s National Structures Dataset (
        <a href={data.source_url} target="_blank" rel="noopener noreferrer" className="underline">
          The National Map
        </a>
        , public domain). USGS lists fire and EMS stations under one code, so they aren’t told apart here.
        {(place.jurisdiction_type === 'city' || place.jurisdiction_type === 'town') &&
          ` Listed by where each station stands, so a station just outside ${place.name} that serves it isn’t shown.`}{' '}
        In an emergency, call 911.
      </p>
    </>
  )
}

export function PublicSafetyNewsSection({ items, place }: { items: NewsItem[]; place: { jurisdiction_id: string } }) {
  if (items.length === 0) return null
  return (
    <section className="mt-10" aria-labelledby="public-safety-news" data-testid="public-safety-news">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="public-safety-news" className="text-2xl font-bold text-gray-900">
          Public safety in the news
        </h2>
        <Link to={townPath(place.jurisdiction_id, 'news')} className="text-sm font-semibold text-teal-800 underline">
          See all local news
        </Link>
      </div>
      <p className="mt-1 text-sm text-gray-600">
        Headlines about local government actions on police, fire, EMS and crime policy. Individual incident reports and
        headlines naming private people are withheld.
      </p>
      <div className="mt-3">
        <PlaceNewsList items={items} heading="h3" showTopic showPicture />
      </div>
    </section>
  )
}

export function PublicSafetyEventsSection({ events, place }: { events: LocalEvent[]; place: { jurisdiction_id: string } }) {
  const safetyEvents = events.filter(isPublicSafetyEvent)
  if (safetyEvents.length === 0) return null
  return (
    <section className="mt-10" aria-labelledby="public-safety-events" data-testid="public-safety-events">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="public-safety-events" className="text-2xl font-bold text-gray-900">
          Public safety events
        </h2>
        <Link to={townPath(place.jurisdiction_id, 'events')} className="text-sm font-semibold text-teal-800 underline">
          See all events
        </Link>
      </div>
      <div className="mt-3">
        <LocalEventList events={safetyEvents} heading="h3" />
        <LocalEventSource events={safetyEvents} />
      </div>
    </section>
  )
}

export default function TownPublicSafety() {
  const place = useTown()
  const { data, isPending, isError, refetch } = usePlacePublicSafety(place.jurisdiction_id)
  const news = usePlacePublicSafetyNews(place.jurisdiction_id)
  const events = usePlaceEvents(place.jurisdiction_id)
  useDocumentTitle(`Public safety: ${townLabel(place)}`)
  return (
    <div data-testid="town-public-safety">
      <h1 className="text-3xl font-bold text-gray-900">Public safety in {place.name}</h1>
      {isPending && <PanelSkeleton what="stations" minHeight={320} />}
      {isError && <LoadError what="stations" onRetry={() => void refetch()} />}
      {data && <PublicSafetyBody data={data} place={place} />}
      {news.data && <PublicSafetyNewsSection items={news.data.items} place={place} />}
      {events.data && <PublicSafetyEventsSection events={events.data.events} place={place} />}
      <TownFollow place={place} kind="follow" />
    </div>
  )
}
