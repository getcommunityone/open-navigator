import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchPlace } from '../../api/places'
import LoadError from '../../components/loading/LoadError'
import PageSkeleton from '../../components/loading/PageSkeleton'
import { useLocation as usePlaceLocation } from '../../contexts/LocationContext'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import { townPath } from '../../utils/townPaths'
import { useDocumentTitle } from '../../utils/useDocumentTitle'

/** The place to open: the address's `?state=&city=`, else the reader's saved place. A saved county opens the county. */
// eslint-disable-next-line react-refresh/only-export-components
export function yourTownTarget(
  params: URLSearchParams,
  saved: { state?: string; city?: string; county?: string } | null,
): { state: string; city: string } | null {
  const state = (params.get('state') ?? '').trim().toUpperCase()
  const city = (params.get('city') ?? '').trim()
  if (state.length === 2 && city) return { state, city }
  const savedState = (saved?.state ?? '').trim().toUpperCase()
  // A state alone (a story's state view) still opens the reader's town when it is in that state; another state asks.
  if (state.length === 2 && state !== savedState) return null
  const name = (saved?.city ?? '').trim() || (saved?.county ?? '').trim()
  return savedState.length === 2 && name ? { state: savedState, city: name } : null
}

function Ask({ line }: { line: string }) {
  return (
    <div className="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <div className="rounded-lg border border-gray-200 bg-white p-10 text-center" data-testid="pick-your-town">
        <h1 className="text-3xl font-bold text-gray-900">Pick your town</h1>
        <p className="mt-2 text-gray-700">{line}</p>
        <button
          type="button"
          className="mt-5 rounded-full bg-[#0f766e] px-6 py-3 font-bold text-white hover:bg-[#115e59]"
          onClick={() => window.dispatchEvent(new Event(OPEN_FIND_TOWN_EVENT))}
        >
          Find my town
        </button>
        <p className="mt-4 text-sm">
          <Link to="/jurisdictions" className="font-semibold text-teal-800 underline">
            Browse all places
          </Link>
        </p>
      </div>
    </div>
  )
}

/** `/your-town` (#4204): opens the reader's town, or asks which one it is. */
export default function YourTown() {
  const [params] = useSearchParams()
  const { location } = usePlaceLocation()
  const target = yourTownTarget(params, location)
  const place = useQuery({
    queryKey: ['place', 'by-name', target?.state, target?.city],
    queryFn: () => fetchPlace(target!),
    enabled: target !== null,
    staleTime: 60 * 60_000,
    retry: 1,
  })
  useDocumentTitle('Your town')
  if (!target) return <Ask line="See its latest meetings, who governs it, where the money goes and where to get help." />
  if (place.data) return <Navigate to={townPath(place.data.jurisdiction_id)} replace />
  if (place.data === null) return <Ask line={`We don't have a page for ${target.city}, ${target.state} yet.`} />
  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
      {place.isError ? <LoadError what="your town" onRetry={() => void place.refetch()} /> : <PageSkeleton what="your town" />}
    </div>
  )
}
