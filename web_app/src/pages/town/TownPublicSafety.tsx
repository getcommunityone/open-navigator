// The Public Safety tab of Your town (#4225, #5047): summary links on the left for fire/EMS and police stations,
// drilling down via ?kind=fire_ems|police into the station list alongside the station map. From the USGS National
// Structures Dataset. Buildings only: the source holds no person, call or incident, so no one is tied to one.
import { Suspense, lazy } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import type { PlacePublicSafety, SafetyStation } from '../../api/placePublicSafety'
import type { StationKind } from '../../api/publicSafetyStations'
import LoadError from '../../components/loading/LoadError'
import PanelSkeleton from '../../components/loading/PanelSkeleton'
import TownFollow from '../../components/place/TownFollow'
import type { StreetFocus } from '../../components/stance/pointLayers'
import { usePlacePublicSafety } from '../../hooks/usePlacePublicSafety'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import { townLabel, useTown } from './TownLayout'

const FireEmsStationMap = lazy(() =>
  import('../../components/stance/StationClusterMap').then((m) => ({ default: m.FireEmsStationMap })),
)
const PoliceStationMap = lazy(() =>
  import('../../components/stance/StationClusterMap').then((m) => ({ default: m.PoliceStationMap })),
)

const count = (n: number, one: string, many: string) => `${n.toLocaleString()} ${n === 1 ? one : many}`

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
      <p className="mt-4 rounded-lg border border-gray-200 bg-white p-6 text-gray-700" data-testid="no-stations">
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
    <div className="mt-6 grid gap-8 lg:grid-cols-[2fr_1fr] lg:items-start">
      <div className="min-w-0 space-y-4" data-testid="stations-summary-links">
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
                <h2 className="text-xl font-bold text-gray-900">{g.label}</h2>
                <p className="mt-1 text-sm text-gray-700">{count(rows.length, g.one, g.many)}</p>
              </div>
              <span className="shrink-0 text-sm font-semibold text-teal-800">List and map →</span>
            </Link>
          )
        })}
      </div>
      <aside className="min-w-0 space-y-4">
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
      </aside>
    </div>
  )
}

export default function TownPublicSafety() {
  const place = useTown()
  const [searchParams] = useSearchParams()
  const rawKind = searchParams.get('kind')
  const selectedKind: StationKind | null = rawKind === 'fire_ems' || rawKind === 'police' ? rawKind : null
  const { data, isPending, isError, refetch } = usePlacePublicSafety(place.jurisdiction_id)
  useDocumentTitle(`Public safety: ${townLabel(place)}`)
  return (
    <div data-testid="town-public-safety">
      <h1 className="text-3xl font-bold text-gray-900">Public safety in {place.name}</h1>
      {isPending && <PanelSkeleton what="stations" minHeight={320} />}
      {isError && <LoadError what="stations" onRetry={() => void refetch()} />}
      {data && <PublicSafetyBody data={data} place={place} selectedKind={selectedKind} />}
      <TownFollow place={place} kind="follow" />
    </div>
  )
}
