import { Link, NavLink, Outlet, useLocation, useOutletContext, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { EnvelopeIcon } from '@heroicons/react/24/outline'
import { fetchEditionList } from '../../api/editions'
import { fetchPlace, type PlaceIdentity } from '../../api/places'
import { fetchPlacePhoto, type PlacePhoto } from '../../api/placePhoto'
import PageBreadcrumb, { type BreadcrumbItem } from '../../components/PageBreadcrumb'
import { GET_WEEKLY_HASH } from '../../components/place/townWeekly'
import NicknameLine from '../../components/place/PlaceNickname'
import PlacePhotoHeader from '../../components/PlacePhotoHeader'
import type { StoryPictureName } from '../../utils/storyPictures'

function sectionFallbackHero(pathname: string): StoryPictureName {
  if (/\/public-safety\/?$/.test(pathname)) return 'public-safety'
  if (/\/government\/?$/.test(pathname)) return 'city-hall'
  if (/\/community\/?$/.test(pathname)) return 'shelters'
  if (/\/schools\/?$/.test(pathname)) return 'schools'
  if (/\/events\/?$/.test(pathname)) return 'events'
  if (/\/meetings\/?$/.test(pathname)) return 'public-meeting'
  if (/\/money\/?$/.test(pathname)) return 'budget-and-taxes'
  return 'city-hall'
}
import SaveFavoritePlaceButton from '../../components/SaveFavoritePlaceButton'
import LoadError from '../../components/loading/LoadError'
import PageSkeleton from '../../components/loading/PageSkeleton'
import LazyRouteBoundary from '../../components/LazyRouteBoundary'
import { usePlaceEvents } from '../../hooks/usePlaceEvents'
import { useSchoolCount } from '../../hooks/usePlaceSchools'
import { usePublicSafetyCount } from '../../hooks/usePlacePublicSafety'
import { usePlaceNews } from '../../hooks/usePlaceNews'
import { useLoadTimeout } from '../../hooks/useLoadTimeout'
import { townCrumbs, townDateline, townPlaceholderTitle, townTabs } from '../../utils/townPaths'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import TownMore from './TownMore'

/**
 * The frame every Your town page shares (#4204), laid out as the owner's site map has it (4.1): State / County / City,
 * the newspaper masthead on the town's own photo with its credit (#4326), the tabs, then Get Our Town Weekly and Save.
 * The tabs are links to pages with their own addresses, never in-page state.
 */

/** The place a town page is about; each page reads it from the layout. */
// eslint-disable-next-line react-refresh/only-export-components
export function useTown(): PlaceIdentity {
  return useOutletContext<PlaceIdentity>()
}

/** "Tuscaloosa, Alabama". */
// eslint-disable-next-line react-refresh/only-export-components
export function townLabel(place: Pick<PlaceIdentity, 'name' | 'state'>): string {
  return place.state ? `${place.name}, ${place.state}` : place.name
}

export function TownMasthead({ place, photo, fallbackPicture, front, weekly = true, events = false, news = false, schools = false, publicSafety = false, today = new Date() }: {
  place: PlaceIdentity
  /** Undefined while it is being looked up, null when the town has none. */
  photo: PlacePhoto | null | undefined
  /** Section illustration shown when the place has no Wikimedia photo (#5044). */
  fallbackPicture?: StoryPictureName
  /** On the front page the town's name is the page's heading; a section page has its own. */
  front: boolean
  /** Whether the town has a weekly edition; without one, nothing links to it. */
  weekly?: boolean
  /** Whether the town has upcoming events; without one there is no Events tab (#4223). */
  events?: boolean
  /** Whether we hold a news story about the town; without one there is no Local News tab (#4219). */
  news?: boolean
  /** Whether we hold public schools for it; without them there is no Schools tab (#4221). */
  schools?: boolean
  /** Whether we hold a fire, EMS or police station for it; without one there is no Public Safety tab (#4225). */
  publicSafety?: boolean
  today?: Date
}) {
  const Name = front ? 'h1' : 'p'
  const id = place.jurisdiction_id
  const { pathname } = useLocation()
  const tabs = townTabs(id, { weekly, events, news, schools, publicSafety })
  const activeSubTab = !front ? tabs.find((t) => !t.end && pathname.startsWith(t.to)) : undefined
  const homeParams = new URLSearchParams()
  if (place.state_code) {
    homeParams.set('state', place.state_code)
    if (place.jurisdiction_type !== 'state' && place.jurisdiction_type !== 'county') {
      homeParams.set('city', place.name)
    }
  }
  const homeTo = homeParams.toString() ? `/?${homeParams}` : '/'
  // Home › Your Town › State › County › Town (› Section) (#5177, #5189): the section named as in the top nav, then the
  // place's own hierarchy, so the state's places and the county's page stay one click up from every town page.
  const placeCrumbs: BreadcrumbItem[] = townCrumbs(place)
  const townBreadcrumbItems: BreadcrumbItem[] = [
    { label: 'Home', to: homeTo },
    { label: 'Your Town', to: '/your-town' },
    ...(activeSubTab
      ? [
          ...placeCrumbs.slice(0, -1),
          { label: place.name, to: `/jurisdiction/${encodeURIComponent(id)}` },
          { label: activeSubTab.label },
        ]
      : placeCrumbs),
  ]
  return (
    <div>
      <PageBreadcrumb items={townBreadcrumbItems} testId="town-crumbs" />

      <PlacePhotoHeader placeName={townLabel(place)} photo={photo} fallbackPicture={fallbackPicture}>
        <div data-testid="town-masthead">
          <p className="place-banner__eyebrow">Your Town</p>
          <Name className="place-banner__name">{place.name}</Name>
          <NicknameLine nickname={place.nickname} sourceUrl={place.nickname_source_url} className="place-banner__nickname" />
          <p className="place-banner__dateline">{townDateline(place, today)}</p>
        </div>
      </PlacePhotoHeader>

      <nav aria-label={`${place.name} sections`} className="relative mt-3 border-y-2 border-gray-900" data-testid="town-tabs">
        <ul className="flex flex-wrap items-center justify-start gap-x-3 gap-y-0.5 py-1 sm:justify-center sm:gap-x-1 sm:gap-y-0 sm:py-0">
          {tabs.map((t) => (
            <li key={t.key} className="shrink-0">
              <NavLink
                to={t.to}
                end={t.end}
                className={({ isActive }) =>
                  `block whitespace-nowrap px-1 py-1.5 text-[13px] font-semibold sm:px-3 sm:py-3 sm:text-[15px] ${
                    isActive
                      ? 'text-gray-900 shadow-[inset_0_-3px_0_#0f766e]'
                      : 'text-gray-600 hover:text-gray-900'
                  }`
                }
              >
                {t.label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <div className="flex flex-wrap items-center gap-x-6 gap-y-3 border-b border-gray-300 py-3" data-testid="town-actions">
        {/* #4251: the town pages' one main action. It opens the address box at the end of the front page. The edition
            itself left the tab row (#5166), so it is linked here, beside the subscribe action, on every town page. */}
        <Link
          to={`/jurisdiction/${encodeURIComponent(id)}${GET_WEEKLY_HASH}`}
          className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg bg-[#0f766e] px-4 py-2 text-sm font-semibold text-white hover:bg-[#115e59]"
        >
          <EnvelopeIcon className="h-4 w-4" aria-hidden="true" /> Get Our Town Weekly
        </Link>
        {weekly && (
          <Link
            to={`/this-week/${encodeURIComponent(id)}`}
            className="inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline underline-offset-2 hover:text-teal-950"
            data-testid="town-read-weekly"
          >
            Read the latest edition
          </Link>
        )}
        {/* One subscribe action (release review 2026-12-18): Follow is offered in the box "Get Our Town Weekly" opens, and
            topic alerts are linked under it. Save stays: it is a bookmark, not a subscription. */}
        <div className="flex flex-wrap items-start gap-3 sm:ml-auto">
          <SaveFavoritePlaceButton target={{ jurisdiction_id: id }} name={place.name} compact />
        </div>
      </div>
    </div>
  )
}

// eslint-disable-next-line react-refresh/only-export-components
export function isFrontPage(pathname: string): boolean {
  return /^\/jurisdiction\/[^/]+\/?$/.test(pathname)
}

function TownFallbackTitle({ title }: { title: string }) {
  useDocumentTitle(title)
  return null
}

export default function TownLayout() {
  const { jurisdictionId = '' } = useParams<{ jurisdictionId: string }>()
  const { pathname } = useLocation()
  const place = useQuery({
    queryKey: ['place', jurisdictionId],
    queryFn: () => fetchPlace({ jurisdictionId }),
    enabled: Boolean(jurisdictionId),
    staleTime: 60 * 60_000,
    retry: 1,
  })
  const id = place.data?.jurisdiction_id
  const photo = useQuery({
    queryKey: ['place-photo', id],
    queryFn: () => fetchPlacePhoto(id!),
    enabled: Boolean(id),
    staleTime: 60 * 60_000,
    retry: 1,
  })
  // The front page reads the same list, so this is one request there.
  const editions = useQuery({
    queryKey: ['editions', 'list', id],
    queryFn: () => fetchEditionList({ jurisdictionId: id }),
    enabled: Boolean(id),
  })
  const events = usePlaceEvents(id)
  const schools = useSchoolCount(id)
  const publicSafety = usePublicSafetyCount(id)
  const news = usePlaceNews(id)
  const placeTimeout = useLoadTimeout(place.isPending)
  const placeFailed = place.isError || (place.isPending && placeTimeout.timedOut)
  const placeholderTitle = townPlaceholderTitle(jurisdictionId)
  return (
    <div className="min-h-screen page-bg">
      <div className="mx-auto max-w-6xl px-4 pb-12 pt-4 sm:px-6">
        {place.isPending && !placeFailed && (
          <>
            <TownFallbackTitle title="Your Town" />
            <PageSkeleton what="this town’s page" title={placeholderTitle} />
          </>
        )}
        {placeFailed && (
          <>
            <TownFallbackTitle title="Your Town" />
            <h1 className="ld-page-title mb-4">{placeholderTitle}</h1>
            <LoadError
              what="this town’s page"
              onRetry={() => {
                placeTimeout.reset()
                void place.refetch()
              }}
            />
          </>
        )}
        {place.data === null && (
          <>
            <TownFallbackTitle title="Place Not Found" />
            <div className="rounded-lg border border-gray-200 bg-white p-12 text-center text-gray-700" data-testid="town-unknown">
              <p>We don’t have a page for this place.</p>
              <Link to="/jurisdictions" className="mt-3 inline-block font-semibold text-teal-800 underline">
                Find a place
              </Link>
            </div>
          </>
        )}
        {place.data && (
          <>
            <TownMasthead place={place.data} photo={photo.isPending ? undefined : (photo.data?.photo ?? null)} fallbackPicture={sectionFallbackHero(pathname)} front={isFrontPage(pathname)} weekly={!editions.isSuccess || editions.data.editions.length > 0} events={(events.data?.total ?? 0) > 0} news={(news.data?.total ?? 0) > 0} schools={(schools.data ?? 0) > 0} publicSafety={(publicSafety.data ?? 0) > 0} />
            <div className="pt-6">
              {/* Its own boundary, so the masthead and tabs stay while a tab's code loads. */}
              <LazyRouteBoundary key={pathname} name="This section">
                <Outlet context={place.data} />
              </LazyRouteBoundary>
              <TownMore
                place={place.data}
                tabs={townTabs(place.data.jurisdiction_id, {
                  events: (events.data?.total ?? 0) > 0,
                  schools: (schools.data ?? 0) > 0,
                  publicSafety: (publicSafety.data ?? 0) > 0,
                })}
              />
            </div>
          </>
        )}
      </div>
    </div>
  )
}
