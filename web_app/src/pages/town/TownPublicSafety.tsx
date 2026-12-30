// The Public Safety tab of Your town (#4225, #5009, #5047): two-column layout with public-safety news, matching
// public-safety events, and summary links on the side for fire/EMS and police stations, drilling down via
// ?kind=fire_ems|police into the station list alongside the station map. From the USGS National Structures Dataset.
// Buildings only: the source holds no person, call or incident, so no one is tied to one.
import { Suspense, lazy, type CSSProperties } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Camera, Flame, Shield, ShieldAlert, type LucideIcon } from 'lucide-react'
import type { LocalEvent } from '../../api/localEvents'
import type { PlacePublicSafety, PublicSafetyNewsItem, SafetyStation } from '../../api/placePublicSafety'
import type { StationKind } from '../../api/publicSafetyStations'
import LoadError from '../../components/loading/LoadError'
import PanelSkeleton from '../../components/loading/PanelSkeleton'
import LocalEventList, { LocalEventSource } from '../../components/place/LocalEventList'
import { newsTopicLabel } from '../../components/place/PlaceNewsList'
import TownFollow from '../../components/place/TownFollow'
import { KindTag } from '../../components/place/StoryCard'
import StoryPicture, { PictureCredit } from '../../components/StoryPicture'
import '../../components/place/StoryCard.css'
import type { StreetFocus } from '../../components/stance/pointLayers'
import { usePlaceEvents } from '../../hooks/usePlaceEvents'
import { usePlacePublicSafety, usePlacePublicSafetyNews } from '../../hooks/usePlacePublicSafety'
import { distinctStoryPictures, topicPicture, type StoryPictureName } from '../../utils/storyPictures'
import { townPath } from '../../utils/townPaths'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import { townLabel, useTown } from './TownLayout'

const FireEmsStationMap = lazy(() =>
  import('../../components/stance/StationClusterMap').then((m) => ({ default: m.FireEmsStationMap })),
)
const PoliceStationMap = lazy(() =>
  import('../../components/stance/StationClusterMap').then((m) => ({ default: m.PoliceStationMap })),
)

const count = (n: number, one: string, many: string) => `${n.toLocaleString()} ${n === 1 ? one : many}`

const shortDate = (iso: string) =>
  new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' })

const TOPIC_ICONS: Record<string, LucideIcon> = {
  'violent-crime': ShieldAlert,
  'theft-and-break-ins': ShieldAlert,
  'youth-crime': ShieldAlert,
  'police-staffing': Shield,
  'fire-and-ems': Flame,
  guns: ShieldAlert,
  'license-plate-readers': Camera,
}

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

function stationFocus(rows: readonly SafetyStation[]): StreetFocus | null {
  const pts = rows.filter((s): s is SafetyStation & { lat: number; lon: number } => s.lat != null && s.lon != null)
  if (pts.length === 0) return null
  const lat = pts.reduce((acc, p) => acc + p.lat, 0) / pts.length
  const lon = pts.reduce((acc, p) => acc + p.lon, 0) / pts.length
  return { lat, lon, zoom: pts.length === 1 ? 14 : 11 }
}

function StationRow({ s }: { s: SafetyStation }) {
  const to = directionsHref(s)
  return (
    <li className="px-4 py-3">
      <h3 className="text-sm font-bold text-gray-900">{s.name}</h3>
      <p className="text-xs text-gray-700">{[s.address, [s.city, s.zip].filter(Boolean).join(' ')].filter(Boolean).join(', ')}</p>
      {to && (
        <a href={to} target="_blank" rel="noopener noreferrer" className="mt-1 inline-block text-xs font-semibold text-teal-800 underline">
          Directions
        </a>
      )}
    </li>
  )
}

const GROUPS = [
  { kind: 'fire_ems' as const, label: 'Fire and EMS stations', one: 'fire or EMS station', many: 'fire and EMS stations' },
  { kind: 'police' as const, label: 'Police stations', one: 'police station', many: 'police stations' },
] as const

export function PublicSafetyBody({
  data,
  place,
  selectedKind = null,
}: {
  data: PlacePublicSafety
  place: { name: string; jurisdiction_type: string; state_code?: string | null }
  selectedKind?: StationKind | null
}) {
  if (data.stations.length === 0)
    return (
      <p className="rounded-lg border border-gray-200 bg-white p-5 text-sm text-gray-700" data-testid="no-stations">
        We have no fire, EMS or police stations on file for {place.name}.
      </p>
    )
  const fireRows = data.stations.filter((s) => s.kind === 'fire_ems')
  const policeRows = data.stations.filter((s) => s.kind === 'police')
  const activeGroup = selectedKind ? GROUPS.find((g) => g.kind === selectedKind) ?? null : null
  const activeRows = activeGroup ? (activeGroup.kind === 'fire_ems' ? fireRows : policeRows) : []

  const sourceNote = (
    <p className="text-sm text-gray-600" data-testid="stations-source">
      From the U.S. Geological Survey’s National Structures Dataset (
      <a href={data.source_url} target="_blank" rel="noopener noreferrer" className="underline">
        The National Map
      </a>
      , public domain). USGS lists fire and EMS stations under one code, so they aren’t told apart here.
      {(place.jurisdiction_type === 'city' || place.jurisdiction_type === 'town') &&
        ` Listed by where each station stands, so a station just outside ${place.name} that serves it isn’t shown.`}
    </p>
  )

  if (activeGroup) {
    const StationMap = activeGroup.kind === 'fire_ems' ? FireEmsStationMap : PoliceStationMap
    const focus = stationFocus(activeRows)
    return (
      <div className="mt-4" data-testid={`stations-drilldown-${activeGroup.kind}`}>
        <Link to="." className="inline-flex items-center gap-1 text-sm font-semibold text-teal-800 hover:underline">
          ← All public safety
        </Link>
        <h2 className="mt-3 text-2xl font-bold text-gray-900">
          {count(activeRows.length, activeGroup.one, activeGroup.many).replace(/^./, (c) => c.toUpperCase())} in {place.name}
        </h2>
        {activeRows.length === 0 ? (
          <p className="mt-4 rounded-lg border border-gray-200 bg-white p-6 text-gray-700">
            We have no {activeGroup.many} on file for {place.name}.
          </p>
        ) : (
          <div className="mt-4 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] lg:items-start">
            <ul
              className="divide-y divide-gray-100 overflow-hidden rounded-lg border border-gray-200 bg-white"
              data-testid={`stations-${activeGroup.kind}`}
            >
              {activeRows.map((s) => (
                <StationRow key={s.station_id} s={s} />
              ))}
            </ul>
            <div className="min-w-0 lg:sticky lg:top-20" data-testid={`stations-map-${activeGroup.kind}`}>
              <Suspense fallback={<PanelSkeleton what="the station map" minHeight={360} />}>
                <StationMap
                  stateCode={place.state_code ?? null}
                  scopeLabel={place.name}
                  focus={focus}
                  height="420px"
                />
              </Suspense>
            </div>
          </div>
        )}
        <p className="mt-6 text-sm font-semibold text-gray-900">In an emergency, call 911.</p>
        <div className="mt-2">{sourceNote}</div>
      </div>
    )
  }

  return (
    <div className="space-y-4" data-testid="stations-summary-links">
      {GROUPS.map((g) => {
        const rows = g.kind === 'fire_ems' ? fireRows : policeRows
        if (rows.length === 0) return null
        return (
          <Link
            key={g.kind}
            to={`?kind=${g.kind}`}
            data-testid={`stations-link-${g.kind}`}
            className="flex items-center justify-between gap-4 rounded-xl border border-gray-200 bg-white p-5 transition-colors hover:border-teal-600 hover:bg-teal-50/30"
          >
            <div className="min-w-0">
              <h2 className="text-lg font-bold text-gray-900">{g.label}</h2>
              <p className="mt-1 text-sm text-gray-700">{count(rows.length, g.one, g.many)}</p>
            </div>
            <span className="shrink-0 text-sm font-semibold text-teal-800">List and map →</span>
          </Link>
        )
      })}
      <section className="rounded-xl border border-gray-200 bg-white p-5" aria-label="Stations overview">
        <h2 className="text-lg font-bold text-gray-900">At a glance</h2>
        <dl className="mt-3 space-y-2 text-sm text-gray-700">
          <div className="flex items-baseline justify-between gap-2">
            <dt>
              {fireRows.length > 0 ? (
                <Link to="?kind=fire_ems" className="text-teal-800 hover:underline">
                  Fire and EMS stations
                </Link>
              ) : (
                'Fire and EMS stations'
              )}
            </dt>
            <dd className="font-bold text-gray-900">{fireRows.length.toLocaleString()}</dd>
          </div>
          <div className="flex items-baseline justify-between gap-2">
            <dt>
              {policeRows.length > 0 ? (
                <Link to="?kind=police" className="text-teal-800 hover:underline">
                  Police stations
                </Link>
              ) : (
                'Police stations'
              )}
            </dt>
            <dd className="font-bold text-gray-900">{policeRows.length.toLocaleString()}</dd>
          </div>
        </dl>
        <p className="mt-4 border-t border-gray-100 pt-3 text-sm font-semibold text-gray-900">
          In an emergency, call 911.
        </p>
      </section>
      {sourceNote}
    </div>
  )
}

function PublicSafetyHeroCard({ item, picture: chosen }: { item: PublicSafetyNewsItem; picture?: StoryPictureName }) {
  const label = newsTopicLabel(item.topic_slug)
  const picture = chosen ?? topicPicture({ query_id: item.topic_slug, name: label })
  const meta = [item.publisher, item.story_at ? shortDate(item.story_at) : null].filter(Boolean).join(' • ')
  return (
    <article className="story-card" style={{ '--i': 0 } as CSSProperties} data-testid="public-safety-hero">
      <StoryPicture name={picture} className="story-card__picture" sizes="(min-width: 1024px) 760px, 100vw" />
      <div className="story-card__scrim" aria-hidden="true" />
      <div className="story-card__text">
        <KindTag kind="news" subject={label} />
        <h3 className="story-card__title">
          <a href={item.url} target="_blank" rel="noopener noreferrer">
            {item.title}
          </a>
        </h3>
        {meta && <p className="story-card__meta">{meta}</p>}
      </div>
      <p className="story-card__credit" data-testid="story-picture-credit">
        <PictureCredit />
      </p>
    </article>
  )
}

export function PublicSafetyTile({ item, picture: chosen }: { item: PublicSafetyNewsItem; picture?: StoryPictureName }) {
  const label = newsTopicLabel(item.topic_slug)
  const Icon = TOPIC_ICONS[item.topic_slug] ?? Shield
  const picture = chosen ?? topicPicture({ query_id: item.topic_slug, name: label })
  const meta = [item.publisher, item.story_at ? shortDate(item.story_at) : null].filter(Boolean).join(' • ')
  return (
    <article
      className="flex h-full gap-3 rounded-lg border border-gray-200 bg-white p-3 transition-shadow hover:shadow-md"
      data-testid="public-safety-tile"
    >
      <div className="w-24 shrink-0 sm:w-28">
        <StoryPicture name={picture} sizes="112px" className="w-full rounded-md" />
      </div>
      <div className="min-w-0 flex-1">
        <p className="inline-flex items-center gap-1 text-xs font-semibold text-teal-800" data-testid="news-topic-badge">
          <Icon aria-hidden="true" size={12} strokeWidth={2.25} />
          {label}
        </p>
        <h3 className="mt-1 line-clamp-3 text-sm font-bold leading-snug text-gray-900">
          <a href={item.url} target="_blank" rel="noopener noreferrer" className="hover:text-teal-800 hover:underline">
            {item.title}
          </a>
        </h3>
        {meta && <p className="mt-1.5 text-xs text-gray-600">{meta}</p>}
      </div>
    </article>
  )
}

export function PublicSafetyNewsSection({
  items,
  place,
}: {
  items: PublicSafetyNewsItem[]
  place: { jurisdiction_id: string }
}) {
  if (items.length === 0) return null
  const [lead, ...rest] = items
  const pics = distinctStoryPictures(
    items.map((item) => topicPicture({ query_id: item.topic_slug, name: newsTopicLabel(item.topic_slug) })),
  )
  return (
    <section aria-labelledby="public-safety-news" data-testid="public-safety-news">
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-gray-200 pb-2">
        <h2 id="public-safety-news" className="text-2xl font-bold text-gray-900" style={{ fontFamily: 'Merriweather, Georgia, serif' }}>
          Public safety in the news
        </h2>
        <Link to={townPath(place.jurisdiction_id, 'news')} className="text-sm font-semibold text-teal-800 underline">
          See all local news
        </Link>
      </div>
      <p className="mt-2 text-sm text-gray-600">
        Crime, fire, EMS and police-policy coverage for this place. Headlines naming private people are withheld.
      </p>
      <div className="mt-4">
        <PublicSafetyHeroCard item={lead} picture={pics[0]} />
      </div>
      {rest.length > 0 && (
        <ul className="mt-4 grid gap-3 sm:grid-cols-2" data-testid="public-safety-tiles">
          {rest.map((item, idx) => (
            <li key={`${item.news_item_id}-${item.topic_slug}`}>
              <PublicSafetyTile item={item} picture={pics[idx + 1]} />
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export function PublicSafetyEventsSection({ events, place }: { events: LocalEvent[]; place: { jurisdiction_id: string } }) {
  const safetyEvents = events.filter(isPublicSafetyEvent)
  if (safetyEvents.length === 0) return null
  return (
    <section className="mt-10" aria-labelledby="public-safety-events" data-testid="public-safety-events">
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-gray-200 pb-2">
        <h2 id="public-safety-events" className="text-2xl font-bold text-gray-900" style={{ fontFamily: 'Merriweather, Georgia, serif' }}>
          Public safety events
        </h2>
        <Link to={townPath(place.jurisdiction_id, 'events')} className="text-sm font-semibold text-teal-800 underline">
          See all events
        </Link>
      </div>
      <div className="mt-4">
        <LocalEventList events={safetyEvents} heading="h3" />
        <LocalEventSource events={safetyEvents} />
      </div>
    </section>
  )
}

export default function TownPublicSafety() {
  const place = useTown()
  const [searchParams] = useSearchParams()
  const rawKind = searchParams.get('kind')
  const selectedKind: StationKind | null = rawKind === 'fire_ems' || rawKind === 'police' ? rawKind : null
  const { data, isPending, isError, refetch } = usePlacePublicSafety(place.jurisdiction_id)
  const news = usePlacePublicSafetyNews(place.jurisdiction_id)
  const events = usePlaceEvents(place.jurisdiction_id)
  useDocumentTitle(`Public safety: ${townLabel(place)}`)
  return (
    <div data-testid="town-public-safety">
      <header className="border-b border-gray-200 pb-4">
        <h1 className="text-3xl font-bold text-gray-900" style={{ fontFamily: 'Merriweather, Georgia, serif' }}>
          Public safety in {place.name}
        </h1>
        <p className="mt-1 text-sm text-gray-600">
          Crime, fire and emergency-services news, upcoming safety events, and local fire, EMS and police stations.
        </p>
      </header>

      {selectedKind ? (
        <div className="mt-4">
          {isPending && <PanelSkeleton what="stations" minHeight={320} />}
          {isError && <LoadError what="stations" onRetry={() => void refetch()} />}
          {data && <PublicSafetyBody data={data} place={place} selectedKind={selectedKind} />}
        </div>
      ) : (
        <div className="mt-6 grid gap-8 lg:grid-cols-12">
          <div className="min-w-0 lg:col-span-8">
            {news.isPending && <PanelSkeleton what="public safety news" minHeight={260} />}
            {news.data && news.data.items.length > 0 && (
              <PublicSafetyNewsSection items={news.data.items} place={place} />
            )}
            {news.data && news.data.items.length === 0 && (
              <p className="rounded-lg border border-gray-200 bg-white p-6 text-gray-700" data-testid="no-public-safety-news">
                We have no public-safety news stories without private names on file for {place.name} yet.
              </p>
            )}
            {events.data && <PublicSafetyEventsSection events={events.data.events} place={place} />}
          </div>

          <aside className="min-w-0 lg:col-span-4" aria-label="Local stations">
            {isPending && <PanelSkeleton what="stations" minHeight={320} />}
            {isError && <LoadError what="stations" onRetry={() => void refetch()} />}
            {data && <PublicSafetyBody data={data} place={place} />}
          </aside>
        </div>
      )}

      <TownFollow place={place} kind="follow" />
    </div>
  )
}
