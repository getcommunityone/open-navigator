// #4216 (MAP-5.1): what our records hold within a mile of the device's location, or in a ZIP code. Never a street address
// (owner, #4340). Both go to us in the body of `POST /api/near-home` alone: not the URL, not analytics, not storage. A ZIP
// code also opens a block map, for which the reader's browser asks the Census Bureau and OpenStreetMap (#5965).
import { lazy, Suspense, useState, type FormEvent, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { MapPinIcon } from '@heroicons/react/24/outline'
import { useQuery } from '@tanstack/react-query'
import { fetchEditionList } from '../api/editions'
import AroundYou from '../components/block/AroundYou'
import { HomeWeekly } from '../components/home/HomeYourTown'
import NeighborhoodFollow, { StopFollowing } from '../components/NeighborhoodFollow'
import { useAuth } from '../contexts/AuthContext'
import { withSpan } from '../instrumentation'
import api from '../lib/api'
import { track } from '../lib/analytics'
import { formatDay } from '../lib/governingBodies'
import { useMyNeighborhood } from '../lib/myNeighborhood'
import { askDevicePoint, LOCATION_FAILED, LOCATION_ROUGH, type DevicePoint } from '../utils/devicePoint'
import { directionsUrl, nearGroups, censusLine, noneLine, phoneHref, unavailableLine, whereLabel, withinMiles, type NearHome, type NearItem } from '../utils/nearHome'
import { parseNearBlockState } from '../utils/reels'
import { townPath } from '../utils/townPaths'

// The map and its library load only for a reader who asks by ZIP code.
const BlockPicker = lazy(() => import('../components/block/BlockPicker'))

type State = { kind: 'idle' } | { kind: 'loading' } | { kind: 'done'; data: NearHome; zip?: string; picked?: boolean } | { kind: 'error'; message: string }

export const NEIGHBORHOOD_UNAVAILABLE = 'We can’t show the neighborhood you follow right now. You can still use your location or your ZIP code.'
export const UNMATCHED_POINT = 'We couldn’t tell which city or county you are in. Use your ZIP code instead.'
export const UNMATCHED_ZIP = 'We don’t have that ZIP code. Check it, or use your location.'
export const UNAVAILABLE = 'The lookup is unavailable right now. Please try again in a few minutes.'

const HEADING = { mile: 'Within a mile of you', zip: 'In your ZIP code', neighborhood: 'Your neighborhood' }

const linkStyle = 'inline-flex min-h-[44px] items-center font-semibold text-teal-800 underline underline-offset-4'

function Item({ item, scope }: { item: NearItem; scope: NearHome['scope'] }) {
  const call = phoneHref(item.phone)
  const directions = directionsUrl(item)
  const where = [item.day && formatDay(item.day), whereLabel(item, scope)].filter(Boolean).join(' · ')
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

/** An answer about a block picked on the map is below it: bring the reader there, screen reader included. */
const focusOnArrival = (el: HTMLHeadingElement | null) => el?.focus()

export function NearHomeResult({ data, around, picked = false }: { data: NearHome; /** What our maps hold there (#5864). */ around?: ReactNode; /** The reader chose a block on the map. */ picked?: boolean }) {
  if (!data.matched) {
    return (
      <p className="text-gray-700" role="status" data-unmatched>
        {data.scope === 'zip' ? UNMATCHED_ZIP : UNMATCHED_POINT}
      </p>
    )
  }
  const town = data.governing
  const groups = nearGroups(data)
  const none = noneLine(data)
  const census = censusLine(data.block_geoid)
  const unavailable = unavailableLine(data)
  return (
    <div data-answer>
      <div role="status">
        <h2 ref={picked ? focusOnArrival : undefined} tabIndex={picked ? -1 : undefined} className="text-2xl font-bold text-gray-900">{picked ? 'Within a mile of your block' : HEADING[data.scope ?? 'mile']}</h2>
        {data.scope === 'neighborhood' && (
          <p className="mt-1 text-gray-700">
            What our records hold {withinMiles(data.radius_miles)} of the middle of the neighborhood you follow.
          </p>
        )}
        {census && (
          <p className="mt-2 text-gray-700">
            {census} <span className="text-sm text-gray-600">Full block code: {data.block_geoid}. We don’t save it.</span>
          </p>
        )}
        {data.scope !== 'zip' && (data.block_geoid || data.block_group_geoid) && (
          <p className="mt-2">
            <Link
              to="/reels"
              state={{
                nearBlock: {
                  block: data.block_geoid ?? undefined,
                  blockGroup: data.block_geoid ? undefined : (data.block_group_geoid ?? undefined),
                  place: town?.jurisdiction_id ?? undefined,
                  placeName: town?.name ?? undefined,
                  saved: data.scope === 'neighborhood' || undefined,
                },
              }}
              className={linkStyle}
            >
              {data.block_geoid ? 'Watch Reels near your block' : 'Watch Reels for your neighborhood'}
            </Link>
          </p>
        )}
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
      {around && <div className="mt-6">{around}</div>}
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

/** The maps' part of an answer: the ZIP code the reader typed, else the narrowest area the answer gives. */
function aroundAnswer(data: NearHome, zip?: string) {
  const area = zip ? { zip } : data.block_geoid ? { block: data.block_geoid } : data.block_group_geoid ? { block_group: data.block_group_geoid } : null
  return area && <AroundYou area={{ ...area, place: data.governing?.jurisdiction_id ?? undefined }} town={data.governing?.name} />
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
      {mine.data.near ? <NearHomeResult data={mine.data.near} around={aroundAnswer(mine.data.near)} /> : <p className="text-gray-700">{NEIGHBORHOOD_UNAVAILABLE}</p>}
      <StopFollowing />
    </div>
  )
}

export default function NearHomePage() {
  const [zip, setZip] = useState('')
  const [state, setState] = useState<State>({ kind: 'idle' })
  // The ZIP code the block map is open on. It stays while a picked block is looked up, so another can be tapped.
  const [mapZip, setMapZip] = useState<string | null>(null)
  const { user } = useAuth()
  // Reels hands the reader's area over in the history step, never the address (#5864). The account's own goes at sign-out (#6101).
  const fromReels = parseNearBlockState(useLocation().state, Boolean(user))
  const loading = state.kind === 'loading'
  const ready = zip.length === 5 && !loading

  const ask = async (where: { zip: string } | DevicePoint, picked = false) => {
    try {
      const res = await withSpan('near_home.lookup', () => api.post<NearHome>('/near-home', where))
      setState({ kind: 'done', data: res.data, zip: 'zip' in where ? where.zip : undefined, picked })
    } catch {
      setState({ kind: 'error', message: UNAVAILABLE })
    }
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    if (!ready) return
    setState({ kind: 'loading' })
    setMapZip(zip)
    void ask({ zip })
  }

  const pickBlock = (point: DevicePoint) => {
    setState({ kind: 'loading' })
    void ask(point, true)
  }

  const answerMyLocation = async () => {
    if (loading) return
    setMapZip(null)
    setState({ kind: 'loading' })
    const point = await askDevicePoint()
    if (typeof point === 'string') return setState({ kind: 'error', message: point === 'rough' ? LOCATION_ROUGH : LOCATION_FAILED })
    await ask(point)
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6 px-4 py-6">
      <div>
        <h1 className="text-3xl font-bold text-gray-900">What’s near my home?</h1>
        <p className="mt-1 text-gray-700">Use your location to see the local decisions, food, shelter and health care within a mile of you. Or enter a ZIP code to see what is in that ZIP code and find your block on a map.</p>
      </div>
      <form onSubmit={onSubmit} className="space-y-3">
        <button
          type="button"
          onClick={() => void answerMyLocation()}
          disabled={loading}
          aria-describedby="near-home-privacy"
          className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-[#0f766e] px-6 text-base font-bold text-white hover:bg-[#115e59] disabled:bg-gray-600"
        >
          <MapPinIcon className="h-5 w-5" aria-hidden="true" />
          {loading ? 'Looking…' : 'Use my location'}
        </button>
        <label htmlFor="near-home-zip" className="block font-medium text-gray-900">
          Or enter your ZIP code
        </label>
        <div className="flex gap-3">
          <input
            id="near-home-zip"
            type="text"
            inputMode="numeric"
            autoComplete="postal-code"
            value={zip}
            onChange={(e) => setZip(e.target.value.replace(/\D/g, '').slice(0, 5))}
            aria-describedby="near-home-privacy"
            className="min-h-[44px] w-32 rounded-md border border-gray-500 bg-white px-3 text-base text-gray-900"
          />
          <button
            type="submit"
            disabled={!ready}
            className="min-h-[44px] rounded-xl border-2 border-teal-800 bg-white px-6 text-base font-bold text-teal-800 hover:bg-teal-50 disabled:border-gray-400 disabled:text-gray-600"
          >
            Look up
          </button>
        </div>
        <p id="near-home-privacy" className="text-sm text-gray-700">
          No street address needed. Your location goes to the U.S. Census Bureau for this one answer. We don’t store it. With a
          ZIP code, your browser also asks the Census Bureau and OpenStreetMap for a map of that area.
        </p>
      </form>
      <p className="text-sm text-gray-700">
        Want to know whether your city or your county makes the decisions?{' '}
        <Link to="/who-governs" className="font-semibold text-teal-800 underline">
          Who governs where I live
        </Link>
      </p>
      {state.kind === 'idle' && fromReels && (
        <AroundYou area={{ block: fromReels.block, block_group: fromReels.blockGroup, place: fromReels.place }} town={fromReels.placeName} />
      )}
      {state.kind === 'idle' && !fromReels && <SavedNeighborhood />}
      {mapZip && (
        <Suspense fallback={<p role="status" className="text-gray-700">Opening the map…</p>}>
          {/* A new ZIP code is a new map: the block tapped on the last one goes. */}
          <BlockPicker key={mapZip} zip={mapZip} busy={loading} onPick={pickBlock} />
        </Suspense>
      )}
      {/* Before the long answer, so saving it is the next thing a reader sees (#6103). */}
      {state.kind === 'done' && state.data.matched && state.data.block_group_geoid && (
        <NeighborhoodFollow geoid={state.data.block_group_geoid} />
      )}
      {state.kind === 'done' && <NearHomeResult data={state.data} around={aroundAnswer(state.data, state.zip)} picked={state.picked} />}
      {state.kind === 'error' && (
        <p className="text-gray-700" role="alert">
          {state.message}
        </p>
      )}
    </div>
  )
}
