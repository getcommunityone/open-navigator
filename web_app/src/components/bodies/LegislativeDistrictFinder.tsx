import { useState } from 'react'
import { Link } from 'react-router-dom'
import api from '../../lib/api'
import { withSpan } from '../../instrumentation'
import { districtLines, type LegislativeDistricts } from '../../lib/legislativeDistricts'

export interface Point {
  lat: number
  lon: number
}

/** The three districts and who holds each seat, one line each; a seat we don't hold says so, never a guess. */
export function LegislativeDistrictAnswer({ data }: { data: LegislativeDistricts }) {
  const lines = districtLines(data)
  if (!lines.length) {
    return (
      <p className="text-sm text-gray-700" data-testid="legislative-district-answer">
        That spot isn’t in a U.S. state’s districts.
      </p>
    )
  }
  return (
    <ul className="space-y-1 text-base text-gray-900" data-testid="legislative-district-answer">
      {lines.map(({ chamber, district }) => (
        <li key={district.layer}>
          {chamber}: <strong>{district.district_label}</strong>.{' '}
          {district.members.length ? (
            <>
              Held by{' '}
              {district.members.map((m, i) => (
                <span key={m.name}>
                  {i > 0 && (i === district.members.length - 1 ? ' and ' : ', ')}
                  {m.person_id ? (
                    <Link to={`/person/${encodeURIComponent(m.person_id)}`} className="font-semibold text-teal-800 underline">
                      {m.name}
                    </Link>
                  ) : (
                    <span className="font-semibold">{m.name}</span>
                  )}
                </span>
              ))}
              .
            </>
          ) : (
            <span className="text-gray-700">We don’t have who holds this seat yet.</span>
          )}
        </li>
      ))}
    </ul>
  )
}

/**
 * Which state senate, state house and U.S. House district am I in? (#4404) Every state has these, so this works where
 * we hold no council map. Only when the reader presses the button is the spot (the one they picked, or the device's
 * location) sent once to the Census Bureau's lookup through our API; it is never stored.
 */
export default function LegislativeDistrictFinder({ point }: { point?: Point | null }) {
  const [data, setData] = useState<LegislativeDistricts | null>(null)
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState<string | null>(null)

  const ask = async (p: Point) => {
    setBusy(true)
    setFailed(null)
    try {
      const res = await withSpan('legislative_districts.lookup', () =>
        api.post<LegislativeDistricts>('/governing-body/districts', { latitude: p.lat, longitude: p.lon }),
      )
      setData(res.data)
    } catch {
      setFailed('The district lookup isn’t answering right now. Try again in a minute.')
    } finally {
      setBusy(false)
    }
  }

  const onClick = () => {
    if (point) {
      void ask(point)
      return
    }
    if (!('geolocation' in navigator)) {
      setFailed('We couldn’t get your location.')
      return
    }
    setBusy(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => void ask({ lat: pos.coords.latitude, lon: pos.coords.longitude }),
      () => {
        setBusy(false)
        setFailed('We couldn’t get your location.')
      },
      { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 },
    )
  }

  return (
    <div className="mt-4 space-y-2" data-testid="legislative-district-finder">
      <button
        type="button"
        onClick={onClick}
        disabled={busy}
        className="inline-flex min-h-[44px] items-center rounded-md border border-teal-700 px-3 text-sm font-semibold text-teal-800 hover:bg-teal-50 disabled:opacity-60"
      >
        {busy ? 'Looking up…' : point ? 'Find my state and U.S. House districts here' : 'Find my state and U.S. House districts'}
      </button>
      <p className="text-xs text-gray-600">
        {point ? 'The spot you picked' : 'Your location'} is sent once to the U.S. Census Bureau’s lookup to find the
        districts. We don’t keep it.
      </p>
      <div aria-live="polite">
        {failed && <p className="text-sm text-gray-700">{failed}</p>}
        {data && (
          <>
            <LegislativeDistrictAnswer data={data} />
            <p className="mt-1 text-xs text-gray-600">
              Districts: {data.source}. Who holds each state seat: Open States.
            </p>
          </>
        )}
      </div>
    </div>
  )
}
