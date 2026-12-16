import { useState, type FormEvent } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchNearbyHealthCenters, NEARBY_HEALTH_LIMIT, streetOnly, type HelpResource, type HelpResources } from '../../api/homelessResources'
import { bookHealthState, milesLabel, parseZip, type BookHealthState } from '../../utils/bookHealth'
import { telHref } from '../../utils/officialScripts'
import HelpActions from './HelpActions'

function Center({ r }: { r: HelpResource }) {
  const miles = milesLabel(r.distance_miles)
  const address = r.location_withheld ? r.city : [streetOnly(r.address, r.where_inside), r.city, r.state_code].filter(Boolean).join(', ')
  const tel = telHref(r.phone)
  return (
    <li className="np-item" data-book-health-row={r.resource_id}>
      <p className="np-name">{r.name}</p>
      <p className="up-meta">{[miles ? `${miles} away` : null, address || null].filter(Boolean).join(' · ')}</p>
      {!r.location_withheld && r.where_inside && <p className="up-meta">Inside: {r.where_inside}</p>}
      {tel && (
        <p className="up-meta">
          <a href={tel}>{r.phone}</a>
        </p>
      )}
      <HelpActions resource={r} tag="health_care" />
    </li>
  )
}

export interface BookHealthViewProps {
  state: BookHealthState
  data: HelpResources | undefined
  zipInput: string
  invalid: boolean
  onZipInput: (v: string) => void
  onSubmit: () => void
}

/** The section without its data fetching: the ZIP form and what came back for it. */
export function BookHealthView({ state, data, zipInput, invalid, onZipInput, onSubmit }: BookHealthViewProps) {
  const submit = (e: FormEvent) => {
    e.preventDefault()
    onSubmit()
  }
  const items = data?.items.slice(0, NEARBY_HEALTH_LIMIT) ?? []
  return (
    <div data-book-health="" data-book-health-state={state}>
      <p className="la-sub">Book a health appointment</p>
      <form className="ma-row" onSubmit={submit} role="search" aria-label="Health centers near a ZIP code">
        <label>
          <span className="sc-note">Your ZIP code </span>
          <input
            type="text"
            inputMode="numeric"
            autoComplete="postal-code"
            maxLength={10}
            value={zipInput}
            onChange={(e) => onZipInput(e.target.value)}
            aria-invalid={invalid || undefined}
            aria-describedby="book-health-privacy"
            className="rounded border border-gray-300 px-2 py-1 text-sm"
          />
        </label>
        <button type="submit" className="ma-btn">
          Find the nearest
        </button>
      </form>
      <p className="sc-note" id="book-health-privacy">
        Used for this search only. We don&apos;t keep your ZIP code.
      </p>
      {invalid && (
        <p className="sc-note" role="alert">
          Enter a 5-digit ZIP code.
        </p>
      )}
      {state === 'loading' && (
        <p className="sc-note" role="status">
          Finding health centers near you…
        </p>
      )}
      {state === 'error' && <p className="sc-note">Health centers could not be loaded right now. Call 211 for help finding care.</p>}
      {state === 'unavailable' && <p className="sc-note">Searching by ZIP code isn&apos;t available yet. Call 211 for help finding care.</p>}
      {state === 'none' && <p className="sc-note">{data?.note ?? 'No health centers found near that ZIP code. Call 211 for help finding care.'}</p>}
      {state === 'list' && (
        <>
          <ul className="np-list">
            {items.map((r) => (
              <Center key={r.resource_id} r={r} />
            ))}
          </ul>
          <p className="sc-note">Community health centers from HRSA. Call to confirm hours and new patients; we never book for you.</p>
        </>
      )}
    </div>
  )
}

/**
 * "Book a health appointment" (#2375) where a health story ends: the reader's ZIP gives the 3 nearest health centers, each
 * with the call script and Send to someone (`HelpActions`). The ZIP lives in this component's state only: never in the
 * address bar, storage or analytics (AGENTS.md, "Our users' data").
 */
export default function BookHealthAppointment() {
  const [zipInput, setZipInput] = useState('')
  const [zip, setZip] = useState<string | null>(null)
  const [invalid, setInvalid] = useState(false)
  const q = useQuery({
    queryKey: ['health-centers', 'nearby', zip],
    queryFn: () => fetchNearbyHealthCenters(zip as string),
    enabled: zip != null,
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const onSubmit = () => {
    const z = parseZip(zipInput)
    setInvalid(z == null)
    if (z) setZip(z)
  }
  return (
    <BookHealthView
      state={bookHealthState(zip, q, q.data)}
      data={q.data}
      zipInput={zipInput}
      invalid={invalid}
      onZipInput={setZipInput}
      onSubmit={onSubmit}
    />
  )
}
