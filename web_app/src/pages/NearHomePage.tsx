// #4216 (MAP-5.1): type a home address or ZIP, see what our records hold within a mile. The address goes in the body of
// `POST /api/near-home` and nowhere else: not the URL, not analytics, not storage.
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchEditionList } from '../api/editions'
import { HomeWeekly } from '../components/home/HomeYourTown'
import NeighborhoodFollow, { StopFollowing } from '../components/NeighborhoodFollow'
import { useAuth } from '../contexts/AuthContext'
import { withSpan } from '../instrumentation'
import api from '../lib/api'
import { track } from '../lib/analytics'
import { formatDay } from '../lib/governingBodies'
import { useMyNeighborhood } from '../lib/myNeighborhood'
import { directionsUrl, distanceLabel, nearGroups, noneLine, phoneHref, unavailableLine, withinMiles, type NearHome, type NearItem } from '../utils/nearHome'
import { townPath } from '../utils/townPaths'

type State = { kind: 'idle' } | { kind: 'loading' } | { kind: 'done'; data: NearHome } | { kind: 'error'; message: string }

export const UNMATCHED_ADDRESS = 'We couldn’t match that address. Check the street number, the city and the ZIP code.'
export const UNMATCHED_ZIP = 'We don’t have that ZIP code. Check it, or enter your street address.'
export const NEIGHBORHOOD_UNAVAILABLE = 'We can’t show the neighborhood you follow right now. You can still enter your address.'
export const UNAVAILABLE = 'The address lookup is unavailable right now. Please try again in a few minutes.'

const HEADING = { mile: 'Within a mile of your home', zip: 'In your ZIP code', neighborhood: 'Your neighborhood' }

const linkStyle = 'inline-flex min-h-[44px] items-center font-semibold text-teal-800 underline underline-offset-4'

function Item({ item, scope }: { item: NearItem; scope: NearHome['scope'] }) {
  const call = phoneHref(item.phone)
  const directions = directionsUrl(item)
  const where = [item.day && formatDay(item.day), distanceLabel(item.distance_miles, scope)].filter(Boolean).join(' · ')
  return (
    <li className="border-t border-gray-200 py-3">
      <h3 className="text-base font-semibold text-gray-900">
        {item.kind === 'decision' ? (
          <Link to={`/decisions/${encodeURIComponent(item.id)}`} className="hover:underline">
            {item.name}
          </Link>
        ) : (
          item.name
        )}
      </h3>
      {item.detail && <p className="text-gray-700">{item.detail}</p>}
      {where && <p className="text-sm text-gray-600">{where}</p>}
      {(call || directions || item.source_url) && (
        <p className="flex flex-wrap gap-x-5">
          {call && (
            <a
              href={call}
              className={linkStyle}
              aria-label={`Call ${item.name}`}
              onClick={() => {
                if (item.kind === 'shelter') track('contact_shelter', { method: 'tel' })
                if (item.kind === 'health') track('call_health_center', { method: 'tel' })
              }}
            >
              Call {item.phone}
            </a>
          )}
          {directions && (
            <a href={directions} target="_blank" rel="noopener noreferrer" className={linkStyle} aria-label={`Directions to ${item.name}`}>
              Directions
            </a>
          )}
          {item.source_url && (
            <a href={item.source_url} target="_blank" rel="noopener noreferrer" className={linkStyle} aria-label={`Website for ${item.name}`}>
              Website
            </a>
          )}
        </p>
      )}
    </li>
  )
}

export function NearHomeResult({ data }: { data: NearHome }) {
  if (!data.matched) {
    return (
      <p className="text-gray-700" role="status" data-unmatched>
        {data.scope === 'zip' ? UNMATCHED_ZIP : UNMATCHED_ADDRESS}
      </p>
    )
  }
  const town = data.governing
  const groups = nearGroups(data)
  const none = noneLine(data)
  const unavailable = unavailableLine(data)
  return (
    <div data-answer>
      <div role="status">
        <h2 className="text-2xl font-bold text-gray-900">{HEADING[data.scope ?? 'mile']}</h2>
        {data.scope === 'neighborhood' && (
          <p className="mt-1 text-gray-700">
            What our records hold {withinMiles(data.radius_miles)} of the middle of the neighborhood you follow.
          </p>
        )}
        {data.matched_address && <p className="mt-1 text-sm text-gray-600">Matched as: {data.matched_address}</p>}
        {town && (
          <p className="mt-2 text-gray-700">
            {town.name} makes the local decisions here.{' '}
            {town.jurisdiction_id && (
              <Link to={townPath(town.jurisdiction_id)} className="font-semibold text-teal-800 underline">
                See what {town.name} is deciding
              </Link>
            )}
          </p>
        )}
      </div>
      {unavailable && <p className="mt-3 text-gray-700">{unavailable}</p>}
      {groups.map((g) => (
        <section key={g.kind} className="mt-8" aria-labelledby={`near-${g.kind}`}>
          <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4">
            <h2 id={`near-${g.kind}`} className="text-xl font-bold text-gray-900">
              {g.title}
            </h2>
            {g.shown && <p className="text-sm text-gray-600">{g.shown}</p>}
          </div>
          <ul>
            {g.items.map((i) => (
              <Item key={i.id} item={i} scope={data.scope} />
            ))}
          </ul>
        </section>
      ))}
      {none && <p className="mt-6 text-gray-700">{none}</p>}
      {data.left_out && <p className="mt-3 text-sm text-gray-600">{data.left_out}</p>}
      {town?.jurisdiction_id && (
        <p className="mt-6">
          <Link to={townPath(town.jurisdiction_id, 'government')} className={linkStyle}>
            Contact your {town.name} officials
          </Link>
        </p>
      )}
      {town?.jurisdiction_id && <Weekly id={town.jurisdiction_id} name={town.name} />}
    </div>
  )
}

/** The town's weekly email, after the reader has their answer, and only for a town that has one. */
function Weekly({ id, name }: { id: string; name: string }) {
  const list = useQuery({ queryKey: ['editions', 'list', id], queryFn: () => fetchEditionList({ jurisdictionId: id }), retry: 0 })
  return (list.data?.editions.length ?? 0) > 0 ? <HomeWeekly place={{ jurisdiction_id: id, name }} /> : null
}

/** The neighborhood a signed-in reader follows, with no address typed. Nothing is shown to a reader who follows none. */
function SavedNeighborhood() {
  const { user } = useAuth()
  const mine = useMyNeighborhood(user?.id)
  if (user && mine.isLoading) return <p role="status" className="text-gray-700">Loading your neighborhood…</p>
  if (user && mine.isError) {
    return (
      <p role="alert" className="text-gray-700">
        {NEIGHBORHOOD_UNAVAILABLE}
      </p>
    )
  }
  if (!user || !mine.data?.following) return null
  return (
    <div className="space-y-4">
      {mine.data.near ? <NearHomeResult data={mine.data.near} /> : <p className="text-gray-700">{NEIGHBORHOOD_UNAVAILABLE}</p>}
      <StopFollowing />
    </div>
  )
}

export default function NearHomePage() {
  const [address, setAddress] = useState('')
  const [state, setState] = useState<State>({ kind: 'idle' })
  const ready = address.trim().length >= 5

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!ready || state.kind === 'loading') return
    setState({ kind: 'loading' })
    try {
      const res = await withSpan('near_home.lookup', () => api.post<NearHome>('/near-home', { address: address.trim() }))
      setState({ kind: 'done', data: res.data })
    } catch {
      setState({ kind: 'error', message: UNAVAILABLE })
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6 px-4 py-6">
      <div>
        <h1 className="text-3xl font-bold text-gray-900">What’s near my home?</h1>
        <p className="mt-1 text-gray-700">See the local decisions, food, shelter and health care within a mile of your address.</p>
      </div>
      <form onSubmit={onSubmit} className="space-y-2">
        <label htmlFor="near-home-address" className="block font-medium text-gray-900">
          Street address or ZIP code
        </label>
        <div className="flex flex-col gap-3 sm:flex-row">
          <input
            id="near-home-address"
            type="text"
            autoComplete="street-address"
            value={address}
            onChange={(e) => setAddress(e.target.value)}
            placeholder="Street, city, state and ZIP"
            aria-describedby="near-home-privacy"
            maxLength={200}
            className="min-h-[44px] w-full flex-1 rounded-md border border-gray-400 px-3 text-base text-gray-900"
          />
          <button
            type="submit"
            disabled={!ready || state.kind === 'loading'}
            className="min-h-[44px] rounded-xl bg-[#0f766e] px-6 text-base font-bold text-white hover:bg-[#115e59] disabled:bg-gray-600"
          >
            {state.kind === 'loading' ? 'Looking…' : 'Show what’s near'}
          </button>
        </div>
        <p id="near-home-privacy" className="text-sm text-gray-600">
          We send your address to the U.S. Census Bureau to find it on the map, use it for this one answer and don’t keep it.
        </p>
      </form>
      {state.kind === 'idle' && <SavedNeighborhood />}
      {state.kind === 'done' && <NearHomeResult data={state.data} />}
      {state.kind === 'done' && state.data.matched && state.data.block_group_geoid && (
        <NeighborhoodFollow geoid={state.data.block_group_geoid} />
      )}
      {state.kind === 'error' && (
        <p className="text-gray-700" role="alert">
          {state.message}
        </p>
      )}
    </div>
  )
}
