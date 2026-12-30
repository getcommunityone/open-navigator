import { Navigate, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchPlace } from '../../api/places'
import LoadError from '../../components/loading/LoadError'
import PageSkeleton from '../../components/loading/PageSkeleton'
import FindTown from '../../components/place/FindTown'
import SampleTown from '../../components/place/SampleTown'
import type { LocationData } from '../../contexts/LocationContext'
import { savedPlaceId } from '../../contexts/savedPlace'
import MyTownsRow from '../../components/place/MyTownsRow'
import { useReaderPlace } from '../../hooks/useMyTowns'
import { PLAIN_NAMES } from '../../utils/plainNames'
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

/** What the page says under its heading (#5601). */
const ASK_LINE = 'Browse local decisions, recorded meetings and votes. Free, no account needed.'

/** Where a town chosen here opens: its page, or the tab the reader came for (`/money-and-talk`, `?tab=`). */
// eslint-disable-next-line react-refresh/only-export-components
export function chosenTownPath(url: string, section: TownSection | undefined, tabParam: string | null): string {
  const id = /^\/jurisdiction\/([^/?]+)$/.exec(url)?.[1]
  if (id) return yourTownDestination(decodeURIComponent(id), section, tabParam)
  // A place found by name comes back to this page, which looks its record up.
  const tab = section ?? tabParam
  return tab && url.startsWith('/your-town?') ? `${url}&tab=${encodeURIComponent(tab)}` : url
}

/**
 * `/your-town` (#4204): opens the reader's town, or asks which one it is with one box (#5601). With `section`, it opens that tab: the old
 * `/money-and-talk?state=&city=` addresses open the town's Government tab this way (#4226). `?tab=` opens a tab too: a town
 * picked in the header on a town's tab keeps that tab (#4561), and `?tab=weekly` opens its latest weekly edition (#4619).
 * With `ask`, the page that asks for a town names what the reader came for (`/money-and-talk`, #4565) instead of
 * "Find your town".
 */
export default function YourTown({
  section,
  ask,
}: { section?: TownSection; ask?: { title: string; line: string } } = {}) {
  const [params] = useSearchParams()
  const tabParam = params.get('tab')
  // The town selected, else the account's, else the only one they follow (#5628).
  const own = useReaderPlace()
  // "Find another town" on a town's page (#5595) asks, whatever town is saved, and changes nothing the reader has saved.
  const finding = params.has('find')
  const target = finding ? null : yourTownTarget(params, own.place)
  const place = useQuery({
    queryKey: ['place', 'by-name', target?.state, target?.city],
    queryFn: () => fetchPlace(target!),
    enabled: target !== null && !target.id,
    staleTime: 60 * 60_000,
    retry: 1,
  })
  const missing = target !== null && !target.id && place.data === null
  useDocumentTitle(ask?.title ?? (target && !missing ? 'My Town' : PLAIN_NAMES.findTown))
  // Their follows are still being read, and may name it: the question isn't asked and then taken back.
  if (!target && !finding && own.pending)
    return (
      <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        <PageSkeleton what="your town" />
      </div>
    )
  if (!target || missing)
    return (
      <div className="mx-auto w-full max-w-[47rem] px-4 py-6 sm:py-14">
        {/* A reader who follows two or more towns and has selected none picks one of them here. */}
        <MyTownsRow hrefOf={(id) => yourTownDestination(id, section, tabParam)} />
        <FindTown
          title={ask?.title ?? PLAIN_NAMES.findTown}
          line={missing ? `We don't have a page for ${target.city}, ${target.state} yet.` : (ask?.line ?? ASK_LINE)}
          openAt={(url) => chosenTownPath(url, section, tabParam)}
        />
        {!ask && <SampleTown />}
      </div>
    )
  if (target.id) return <Navigate to={yourTownDestination(target.id, section, tabParam)} replace />
  if (place.data) return <Navigate to={yourTownDestination(place.data.jurisdiction_id, section, tabParam)} replace />
  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
      {place.isError ? <LoadError what="your town" onRetry={() => void place.refetch()} /> : <PageSkeleton what="your town" />}
    </div>
  )
}
