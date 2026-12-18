import { lazy, Suspense, useCallback, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import api from '../../lib/api'
import { withSpan } from '../../instrumentation'
import { districtAt, districtsTitle, type CouncilDistrict, type CouncilDistricts } from '../../lib/councilDistricts'
import { telHref } from '../../utils/officialScripts'
import ChartFrame from '../chart/ChartFrame'
import type { PickedPoint } from './CouncilDistrictMap'
import { DISTRICT_COLORS } from './councilDistrictColors'
import LegislativeDistrictFinder from './LegislativeDistrictFinder'

const CouncilDistrictMap = lazy(() => import('./CouncilDistrictMap'))

const readOn = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' }) : null

const isMail = (s: string | null | undefined): s is string => Boolean(s && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(s))
const isWeb = (s: string | null | undefined): s is string => Boolean(s && /^https?:\/\//i.test(s))

/** What the reader learns once a spot is picked: the district, its member and how to reach them, where to vote. */
export function DistrictAnswer({ district, placeName }: { district: CouncilDistrict | null; placeName: string }) {
  if (!district) {
    return (
      <p className="text-base text-gray-900" data-testid="council-district-answer">
        That spot is outside {placeName}’s council districts. Tap a spot inside the city.
      </p>
    )
  }
  const tel = telHref(district.contact_phone)
  return (
    <div className="space-y-2 text-base text-gray-900" data-testid="council-district-answer">
      <p className="text-lg">
        You’re in <strong>{district.district_label}</strong>.{' '}
        {district.is_vacant ? (
          <>The seat is vacant right now.</>
        ) : (
          <>
            Your council member is{' '}
            {district.person_id ? (
              <Link to={`/person/${encodeURIComponent(district.person_id)}`} className="font-semibold text-teal-800 underline">
                {district.member_name}
              </Link>
            ) : (
              <strong>{district.member_name}</strong>
            )}
            .
          </>
        )}
      </p>
      {(tel || isMail(district.contact_email)) && (
        <p className="flex flex-wrap gap-2">
          {district.is_vacant && <span className="w-full text-sm text-gray-700">The city lists this contact for the district:</span>}
          {tel && (
            <a href={tel} className="inline-flex min-h-[44px] items-center rounded-md bg-teal-700 px-4 font-semibold text-white hover:bg-teal-800">
              Call {district.contact_phone}
            </a>
          )}
          {isMail(district.contact_email) && (
            <a href={`mailto:${district.contact_email}`} className="inline-flex min-h-[44px] items-center rounded-md border border-teal-700 px-4 font-semibold text-teal-800 hover:bg-teal-50">
              Email
            </a>
          )}
          {isWeb(district.district_url) && (
            <a href={district.district_url} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-[44px] items-center px-2 font-semibold text-teal-800 underline">
              The city’s page for {district.district_label} ↗
            </a>
          )}
        </p>
      )}
      {district.polling_place && (
        <p className="text-sm text-gray-700">
          Council elections in this district vote at {district.polling_place}.
          {district.polling_note && <> The city’s map says: “{district.polling_note}”.</>}
        </p>
      )}
    </div>
  )
}

/**
 * Which council district am I in? (#4218) The city's own district map: tap a spot, or use the device's location, and the
 * page names the district and its member. The point is tested in the browser and never sent or stored. A place whose map
 * we don't hold says so in one line.
 */
export default function CouncilDistrictFinder({ jurisdictionId }: { jurisdictionId: string }) {
  const { data } = useQuery<CouncilDistricts>({
    queryKey: ['council-districts', jurisdictionId],
    queryFn: () =>
      withSpan(
        'council_districts.load',
        async () => (await api.get<CouncilDistricts>(`/jurisdictions/${encodeURIComponent(jurisdictionId)}/council-districts`)).data,
        { 'jurisdiction.id': jurisdictionId },
      ),
    enabled: Boolean(jurisdictionId),
    staleTime: 1000 * 60 * 60,
  })
  const [point, setPoint] = useState<PickedPoint | null>(null)
  const [locating, setLocating] = useState(false)
  const [locateFailed, setLocateFailed] = useState(false)
  const onPick = useCallback((p: PickedPoint) => {
    setLocateFailed(false)
    setPoint(p)
  }, [])

  if (!data) return null
  if (!data.available) {
    return (
      <section className="mb-6" data-testid="council-district-none">
        <p className="text-sm text-gray-600">
          We don’t have {data.jurisdiction_name}’s council district map yet. Some places elect their whole council
          citywide and have no districts.
        </p>
        <LegislativeDistrictFinder />
      </section>
    )
  }

  const picked = point ? districtAt(data.districts, point.lat, point.lon) : null
  const useLocation = () => {
    if (!('geolocation' in navigator)) {
      setLocateFailed(true)
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false)
        onPick({ lat: pos.coords.latitude, lon: pos.coords.longitude })
      },
      () => {
        setLocating(false)
        setLocateFailed(true)
      },
      { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 },
    )
  }
  const read = readOn(data.read_at)

  return (
    <section className="mb-8" aria-labelledby="council-district-heading" data-testid="council-district-finder">
      <h2 id="council-district-heading" className="mb-1 font-serif text-xl font-bold text-gray-900">
        Which council district am I in?
      </h2>
      <ChartFrame
        title={districtsTitle(data)}
        titleAs="p"
        caption="Tap a spot on the map, or use your location, to see its district and its council member. Your device finds the council district: the spot is sent nowhere unless you then ask for your state and U.S. House districts."
        legend={[
          { key: 'district', label: 'Council district (its number on it)', color: DISTRICT_COLORS.district },
          { key: 'picked', label: 'The district you picked', color: DISTRICT_COLORS.picked },
          { key: 'point', label: 'The spot you picked', color: DISTRICT_COLORS.point, shape: 'dot' },
        ]}
        source={
          <>
            From {data.jurisdiction_name}’s own council district map
            {isWeb(data.source_map_url) && (
              <>
                {' '}
                (
                <a href={data.source_map_url} target="_blank" rel="noopener noreferrer" className="underline">
                  the city’s map ↗
                </a>
                )
              </>
            )}
            {read && <>, read {read}</>}.
          </>
        }
        controls={
          <button
            type="button"
            onClick={useLocation}
            disabled={locating}
            className="inline-flex min-h-[44px] items-center rounded-md border border-teal-700 px-3 text-sm font-semibold text-teal-800 hover:bg-teal-50 disabled:opacity-60"
          >
            {locating ? 'Finding you…' : 'Use my location'}
          </button>
        }
      >
        <Suspense fallback={<div style={{ height: 'min(60vh, 460px)' }} className="rounded bg-gray-50" aria-hidden="true" />}>
          <CouncilDistrictMap
            districts={data.districts}
            pickedId={picked?.council_district_id ?? null}
            point={point}
            onPick={onPick}
            placeName={data.jurisdiction_name}
          />
        </Suspense>
      </ChartFrame>
      <div className="mt-3" aria-live="polite">
        {locateFailed && <p className="text-sm text-gray-700">We couldn’t get your location. Tap your spot on the map instead.</p>}
        {point && <DistrictAnswer district={picked} placeName={data.jurisdiction_name} />}
        {/* A new spot starts a new lookup: the old answer was for the old spot (#4404). */}
        {point && <LegislativeDistrictFinder key={`${point.lat},${point.lon}`} point={point} />}
      </div>
    </section>
  )
}
