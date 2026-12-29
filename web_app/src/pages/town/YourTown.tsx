import { Link, Navigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchPlace } from '../../api/places'
import FindMyTown from '../../components/home/FindMyTown'
import LoadError from '../../components/loading/LoadError'
import PageSkeleton from '../../components/loading/PageSkeleton'
import SampleTown from '../../components/place/SampleTown'
import { useLocation as usePlaceLocation, type LocationData } from '../../contexts/LocationContext'
import { savedPlaceId } from '../../contexts/savedPlace'
import { asTownSection, townPath, type TownSection } from '../../utils/townPaths'
import { useDocumentTitle } from '../../utils/useDocumentTitle'

function withId(target: { state: string; city: string }, saved: Partial<LocationData> | null) {
  const id = savedPlaceId(saved, target.state, target.city)
  return id ? { ...target, id } : target
}

/** The place to open: the address's `?state=&city=`, else the reader's saved place. A saved county opens the county. */
// eslint-disable-next-line react-refresh/only-export-components
export function yourTownTarget(
  params: URLSearchParams,
  saved: Partial<LocationData> | null,
): { state: string; city: string; id?: string } | null {
  const state = (params.get('state') ?? '').trim().toUpperCase()
  const city = (params.get('city') ?? '').trim()
  if (state.length === 2 && city) return withId({ state, city }, saved)
  const savedState = (saved?.state ?? '').trim().toUpperCase()
  // A state alone (a story's state view) still opens the reader's town when it is in that state; another state asks.
  if (state.length === 2 && state !== savedState) return null
  const name = (saved?.city ?? '').trim() || (saved?.county ?? '').trim()
  return savedState.length === 2 && name ? withId({ state: savedState, city: name }, saved) : null
}

function Ask({ line, title = 'Pick your town', example = false }: {
  line: string
  title?: string
  /** Show one real town's front page under the box, named as an example (#5542). */
  example?: boolean
}) {
  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-10">
      <div className="mx-auto max-w-3xl rounded-lg border border-gray-200 bg-white p-6 text-center sm:p-10" data-testid="pick-your-town">
        <h1 className="text-3xl font-bold text-gray-900">{title}</h1>
        <p className="mt-2 text-gray-700">{line}</p>
        {/* The home page's ZIP or city box, right here (release review 2026-12-18): a place we have no page for comes back
            to this page, which says so and keeps the box. */}
        <div className="mt-5 text-left">
          <FindMyTown />
        </div>
        <p className="mt-4 text-sm">
          <Link to="/jurisdictions" className="font-semibold text-teal-800 underline">
            Browse all places
          </Link>
        </p>
      </div>
      {example && <SampleTown />}
    </div>
  )
}

/** Where `/your-town` redirects once it knows the town's id: its latest edition for `?tab=weekly` (#4619), else the tab or front page. */
// eslint-disable-next-line react-refresh/only-export-components
export function yourTownDestination(
  jurisdictionId: string,
  section: TownSection | undefined,
  tabParam: string | null | undefined,
): string {
  if (!section && tabParam === 'weekly') return `/this-week/${encodeURIComponent(jurisdictionId)}`
  return townPath(jurisdictionId, section ?? asTownSection(tabParam))
}

/**
 * `/your-town` (#4204): opens the reader's town, or asks which one it is. With `section`, it opens that tab: the old
 * `/money-and-talk?state=&city=` addresses open the town's Government tab this way (#4226). `?tab=` opens a tab too: a town
 * picked in the header on a town's tab keeps that tab (#4561), and `?tab=weekly` opens its latest weekly edition (#4619).
 * With `ask`, the page that asks for a town names what the reader came for (`/money-and-talk`, #4565) instead of the
 * generic "Pick your town".
 */
export default function YourTown({
  section,
  ask,
}: { section?: TownSection; ask?: { title: string; line: string } } = {}) {
  const [params] = useSearchParams()
  const tabParam = params.get('tab')
  const { location } = usePlaceLocation()
  const target = yourTownTarget(params, location)
  const place = useQuery({
    queryKey: ['place', 'by-name', target?.state, target?.city],
    queryFn: () => fetchPlace(target!),
    enabled: target !== null && !target.id,
    staleTime: 60 * 60_000,
    retry: 1,
  })
  useDocumentTitle(ask?.title ?? 'My Town')
  if (!target)
    return (
      <Ask
        title={ask?.title}
        line={ask?.line ?? 'See its latest meetings, who governs it, where the money goes and where to get help.'}
        example={!ask}
      />
    )
  if (target.id) return <Navigate to={yourTownDestination(target.id, section, tabParam)} replace />
  if (place.data) return <Navigate to={yourTownDestination(place.data.jurisdiction_id, section, tabParam)} replace />
  if (place.data === null) return <Ask line={`We don't have a page for ${target.city}, ${target.state} yet.`} />
  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
      {place.isError ? <LoadError what="your town" onRetry={() => void place.refetch()} /> : <PageSkeleton what="your town" />}
    </div>
  )
}
