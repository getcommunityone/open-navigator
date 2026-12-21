// The Public Safety tab of Your town (#4225): the fire and EMS stations and police stations here, from the USGS National
// Structures Dataset. Buildings only: the source holds no person, call or incident, so no one is tied to one.
import type { PlacePublicSafety, SafetyStation } from '../../api/placePublicSafety'
import LoadError from '../../components/loading/LoadError'
import PanelSkeleton from '../../components/loading/PanelSkeleton'
import TownFollow from '../../components/place/TownFollow'
import { usePlacePublicSafety } from '../../hooks/usePlacePublicSafety'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import { townLabel, useTown } from './TownLayout'
import SectionHero from './SectionHero'

const count = (n: number, one: string, many: string) => `${n.toLocaleString()} ${n === 1 ? one : many}`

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
  const fireRows = data.stations.filter((s) => s.kind === 'fire_ems')
  const policeRows = data.stations.filter((s) => s.kind === 'police')
  const lead = fireRows[0] ?? policeRows[0]
  const leadAddr = [lead.address, [lead.city, lead.zip].filter(Boolean).join(' ')].filter(Boolean).join(', ')
  const leadHref = directionsHref(lead)

  return (
    <div className="mt-6 grid gap-8 lg:grid-cols-[2fr_1fr] lg:items-start">
      <div className="min-w-0">
        <SectionHero
          picture={lead.kind === 'police' ? 'public-safety' : 'fire-and-ambulance'}
          kicker={lead.kind === 'police' ? 'Police station' : 'Fire & EMS station'}
          title={lead.name}
          meta={leadAddr || null}
          externalHref={leadHref}
          actionLabel={leadHref ? 'Directions' : undefined}
          testId="public-safety-hero"
        />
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
      </div>
      <aside className="min-w-0 space-y-4">
        <section className="rounded-xl border border-gray-200 bg-white p-5" aria-label="Stations overview">
          <h2 className="text-lg font-bold text-gray-900">At a glance</h2>
          <dl className="mt-3 space-y-2 text-sm text-gray-700">
            <div className="flex items-baseline justify-between gap-2">
              <dt>Fire and EMS stations</dt>
              <dd className="font-bold text-gray-900">{fireRows.length.toLocaleString()}</dd>
            </div>
            <div className="flex items-baseline justify-between gap-2">
              <dt>Police stations</dt>
              <dd className="font-bold text-gray-900">{policeRows.length.toLocaleString()}</dd>
            </div>
          </dl>
          <p className="mt-4 border-t border-gray-100 pt-3 text-sm font-semibold text-gray-900">
            In an emergency, call 911.
          </p>
        </section>
        <p className="text-sm text-gray-600" data-testid="stations-source">
          From the U.S. Geological Survey’s National Structures Dataset (
          <a href={data.source_url} target="_blank" rel="noopener noreferrer" className="underline">
            The National Map
          </a>
          , public domain). USGS lists fire and EMS stations under one code, so they aren’t told apart here.
          {(place.jurisdiction_type === 'city' || place.jurisdiction_type === 'town') &&
            ` Listed by where each station stands, so a station just outside ${place.name} that serves it isn’t shown.`}
        </p>
      </aside>
    </div>
  )
}

export default function TownPublicSafety() {
  const place = useTown()
  const { data, isPending, isError, refetch } = usePlacePublicSafety(place.jurisdiction_id)
  useDocumentTitle(`Public safety: ${townLabel(place)}`)
  return (
    <div data-testid="town-public-safety">
      <h1 className="text-3xl font-bold text-gray-900">Public safety in {place.name}</h1>
      {isPending && <PanelSkeleton what="stations" minHeight={320} />}
      {isError && <LoadError what="stations" onRetry={() => void refetch()} />}
      {data && <PublicSafetyBody data={data} place={place} />}
      <TownFollow place={place} kind="follow" />
    </div>
  )
}
