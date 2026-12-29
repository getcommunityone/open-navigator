import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useOutletContext, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ChevronLeftIcon, ChevronRightIcon, EnvelopeIcon } from '@heroicons/react/24/outline'
import { fetchEditionList } from '../../api/editions'
import { fetchPlace, type PlaceIdentity } from '../../api/places'
import { fetchPlacePhoto, type PlacePhoto } from '../../api/placePhoto'
import { GET_WEEKLY_HASH } from '../../components/place/townWeekly'
import MakeMyTown from '../../components/place/MakeMyTown'
import MyTownsRow from '../../components/place/MyTownsRow'
import NicknameLine from '../../components/place/PlaceNickname'
import PlacePhotoHeader from '../../components/PlacePhotoHeader'
import { FOLLOW_UPDATES_LABEL } from '../../utils/newsletter'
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
import { scrollEdges, useScrollEdges } from '../../hooks/useScrollEdges'
import { useLoadTimeout } from '../../hooks/useLoadTimeout'
import { sameTabPath, townCrumbs, townDateline, townPlaceholderTitle, townTabs } from '../../utils/townPaths'
import { useDocumentTitle } from '../../utils/useDocumentTitle'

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
  const crumbs = townCrumbs(place)
  const id = place.jurisdiction_id
  // On a phone the tabs are wider than the screen: bring the open one into view, sideways only.
  const strip = useRef<HTMLUListElement>(null)
  const { pathname } = useLocation()
  // #4568: the tabs cut off at either side fade there, so the reader sees there are more.
  useScrollEdges(strip)
  // On narrow screens, page the tab strip with prev/next buttons instead of showing a scrollbar.
  const [edges, setEdges] = useState({ left: false, right: false })
  useEffect(() => {
    const ul = strip.current
    if (!ul) return
    const update = () => {
      const next = scrollEdges(ul)
      setEdges((prev) => (prev.left === next.left && prev.right === next.right ? prev : next))
    }
    const open = ul.querySelector<HTMLElement>('[aria-current="page"]')
    if (open) ul.scrollLeft += open.getBoundingClientRect().left - ul.getBoundingClientRect().left - (ul.clientWidth - open.offsetWidth) / 2
    update()
    ul.addEventListener('scroll', update, { passive: true })
    const ro = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(update)
    if (ro) {
      ro.observe(ul)
      for (const child of Array.from(ul.children)) ro.observe(child)
    }
    return () => {
      ul.removeEventListener('scroll', update)
      ro?.disconnect()
    }
  }, [pathname, weekly, events, news, schools, publicSafety])
  const pageTabs = (dir: -1 | 1) => {
    const ul = strip.current
    if (!ul) return
    const step = Math.max(120, Math.floor(ul.clientWidth * 0.75)) * dir
    if (typeof ul.scrollBy === 'function') ul.scrollBy({ left: step, behavior: 'smooth' })
    else ul.scrollLeft += step
  }
  return (
    <div>
      <nav aria-label="Breadcrumb" className="mb-3 text-sm text-gray-600" data-testid="town-crumbs">
        <ol className="flex flex-wrap items-center gap-x-2">
          {crumbs.map((c, i) => (
            <li key={`${i}-${c.label}`} className="flex items-center gap-x-2">
              {i > 0 && <span aria-hidden="true">/</span>}
              {c.to ? (
                <Link to={c.to} className="underline-offset-2 hover:underline">
                  {c.label}
                </Link>
              ) : (
                <span aria-current={i === crumbs.length - 1 ? 'page' : undefined}>{c.label}</span>
              )}
            </li>
          ))}
        </ol>
      </nav>

      <PlacePhotoHeader placeName={townLabel(place)} photo={photo} fallbackPicture={fallbackPicture}>
        <div data-testid="town-masthead">
          <p className="place-banner__eyebrow">Our Town</p>
          <Name className="place-banner__name">{place.name}</Name>
          <NicknameLine nickname={place.nickname} sourceUrl={place.nickname_source_url} className="place-banner__nickname" />
          <p className="place-banner__dateline">{townDateline(place, today)}</p>
          <p className="mt-1 text-sm font-medium text-white" data-testid="town-masthead-value">
            What {place.name}&apos;s public meetings decided, and what&apos;s coming up.
          </p>
          {/* #5342: one consistent first-screen subscribe action on Home, National and town pages. */}
          <Link
            to={`/jurisdiction/${encodeURIComponent(id)}${GET_WEEKLY_HASH}`}
            data-testid="town-masthead-follow"
            className="mt-3 inline-flex min-h-[44px] items-center gap-1.5 rounded-lg bg-[#0f766e] px-4 py-2 text-sm font-semibold text-white hover:bg-[#115e59]"
          >
            <EnvelopeIcon className="h-4 w-4" aria-hidden="true" /> {FOLLOW_UPDATES_LABEL}
          </Link>
        </div>
      </PlacePhotoHeader>

      <nav aria-label={`${place.name} sections`} className="relative mt-3 flex items-center border-y-2 border-gray-900" data-testid="town-tabs">
        {edges.left && (
          <button
            type="button"
            onClick={() => pageTabs(-1)}
            aria-label="Previous sections"
            data-testid="town-tabs-prev"
            className="z-10 flex h-11 w-9 shrink-0 items-center justify-center bg-[#fafaf9] text-gray-700 hover:text-gray-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[#0f766e] sm:hidden"
          >
            <ChevronLeftIcon className="h-5 w-5" aria-hidden="true" />
          </button>
        )}
        <ul
          ref={strip}
          className="flex min-w-0 flex-1 gap-x-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden sm:flex-wrap sm:justify-center sm:overflow-visible"
        >
          {townTabs(id, { weekly, events, news, schools, publicSafety }).map((t) => (
            <li key={t.key} className="shrink-0">
              <NavLink
                to={t.to}
                end={t.end}
                className={({ isActive }) =>
                  `block whitespace-nowrap px-3 py-3 text-[15px] font-semibold ${
                    isActive ? 'text-gray-900 shadow-[inset_0_-3px_0_#0f766e]' : 'text-gray-600 hover:text-gray-900'
                  }`
                }
              >
                {t.label}
              </NavLink>
            </li>
          ))}
        </ul>
        {edges.right && (
          <button
            type="button"
            onClick={() => pageTabs(1)}
            aria-label="Next sections"
            data-testid="town-tabs-next"
            className="z-10 flex h-11 w-9 shrink-0 items-center justify-center bg-[#fafaf9] text-gray-700 hover:text-gray-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-[#0f766e] sm:hidden"
          >
            <ChevronRightIcon className="h-5 w-5" aria-hidden="true" />
          </button>
        )}
      </nav>

      <div className="flex flex-wrap items-center gap-x-6 gap-y-3 border-b border-gray-300 py-3" data-testid="town-actions">
        {/* One subscribe action (release review 2026-12-18, #5342): Follow is offered in the masthead button above and
            topic alerts are linked inside the box it opens. Save stays: it is a bookmark, not a subscription. */}
        <div className="flex flex-wrap items-center gap-3 sm:ml-auto">
          <MakeMyTown place={place} />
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
        <MyTownsRow hrefOf={(town) => sameTabPath(pathname, town)} />
        {place.isPending && !placeFailed && (
          <>
            <TownFallbackTitle title="Our Town" />
            <PageSkeleton what="this town’s page" title={placeholderTitle} />
          </>
        )}
        {placeFailed && (
          <>
            <TownFallbackTitle title="Our Town" />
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
            </div>
          </>
        )}
      </div>
    </div>
  )
}
