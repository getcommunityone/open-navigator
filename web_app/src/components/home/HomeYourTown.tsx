import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchEdition, fetchEditionList } from '../../api/editions'
import { fetchPlace, type PlaceIdentity } from '../../api/places'
import { ComingUp, LatestNews, TopStories } from '../../pages/town/TownFrontPage'
import DiscussionBreakdown from '../../components/place/DiscussionBreakdown'
import { frontWeeks, localIsoDate, storyWeeks, topStories } from '../../utils/townFront'
import { usePlaceEvents } from '../../hooks/usePlaceEvents'
import { usePlaceNews, useStateNews } from '../../hooks/usePlaceNews'
import { useTownComingUp } from '../../hooks/useTownComingUp'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import { townPath } from '../../utils/townPaths'
import LoadError from '../loading/LoadError'
import NewsletterSignup from '../NewsletterSignup'
import PanelSkeleton from '../loading/PanelSkeleton'
import type { HomeTown } from './HomeHero'

/** Home for a reader with a town (#4138): its top stories and what is coming up, from the same records as its front page. */
export default function HomeYourTown({ town }: { town: HomeTown }) {
  const today = localIsoDate(new Date())
  const place = useQuery({
    queryKey: town.id ? ['place', 'by-id', town.id] : ['place', 'by-name', town.stateCode, town.name],
    queryFn: () => fetchPlace(town.id ? { jurisdictionId: town.id } : { state: town.stateCode, city: town.name }),
    staleTime: 60 * 60_000,
    retry: 1,
  })
  const id = place.data?.jurisdiction_id
  const list = useQuery({
    queryKey: ['editions', 'list', id, 'live'],
    queryFn: () => fetchEditionList({ jurisdictionId: id, includeLive: true }),
    enabled: Boolean(id),
  })
  const { lead: newestLead, newest } = frontWeeks(list.data?.editions ?? [])
  const weeks = storyWeeks(list.data?.editions ?? [])
  const [picked, setPicked] = useState<string | null>(null)
  const lead = picked && weeks.includes(picked) ? picked : newestLead
  const leadEdition = useQuery({
    queryKey: ['editions', 'edition', id, lead],
    queryFn: () => fetchEdition(id!, lead!),
    enabled: Boolean(id && lead),
    // Another week of the same town keeps the cards in place while it loads; another town never shows this one's.
    placeholderData: (previous, query) => (query?.queryKey[2] === id ? previous : undefined),
  })
  const newestEdition = useQuery({
    queryKey: ['editions', 'edition', id, newest],
    queryFn: () => fetchEdition(id!, newest!),
    enabled: Boolean(id && newest && newest !== lead),
  })
  const edition = leadEdition.data ?? null
  const stories = topStories(edition)
  const rollup = (edition ?? newestEdition.data)?.edition_kind === 'county_rollup'
  const failed = place.isError || list.isError || leadEdition.isError
  const loading =
    !failed && (place.isPending || (Boolean(id) && list.isPending) || (Boolean(lead) && leadEdition.isPending))
  // The same Coming up as the town's front page: posted meetings with their time and room (release review 2026-12-18).
  const comingUp = useTownComingUp({ id, rollup, newest: newest === lead ? edition : newestEdition.data, today, ready: !loading })
  const events = usePlaceEvents(id)
  const news = usePlaceNews(id)
  const hasNews = (news.data?.items.length ?? 0) > 0
  const stateNews = useStateNews(place.data?.state_code ?? town.stateCode, news.isSuccess && !hasNews)
  const showingStateFallback = !hasNews && (stateNews.data?.items.length ?? 0) > 0
  const upcoming = comingUp.items
  const query = new URLSearchParams({ state: town.stateCode, city: town.name })

  return (
    <div data-testid="home-your-town">
      <h1 id="home-hero-h" className="font-display text-3xl font-bold leading-tight text-gray-900 sm:text-4xl">
        What’s happening in {town.name}
      </h1>
      <div className="mb-6 mt-4 flex flex-wrap items-center gap-x-5 gap-y-2">
        {place.data !== null && (
          <Link
            to={id ? townPath(id) : `/your-town?${query}`}
            className="inline-flex min-h-[44px] items-center rounded-xl bg-[#0f766e] px-6 text-base font-bold text-white hover:bg-[#115e59]"
          >
            Open {town.name}’s page
          </Link>
        )}
        {place.data !== null && (
          <button
            type="button"
            onClick={() => document.getElementById('home-email-signup')?.scrollIntoView({ behavior: 'smooth', block: 'center' })}
            className="inline-flex min-h-[44px] items-center rounded-xl border border-[#0f766e] bg-white px-5 text-base font-semibold text-[#0f766e] hover:bg-teal-50"
            data-testid="home-email-jump"
          >
            Get {town.name}’s week by email
          </button>
        )}
        <button
          type="button"
          onClick={() => window.dispatchEvent(new Event(OPEN_FIND_TOWN_EVENT))}
          className="min-h-[44px] text-base font-semibold text-teal-800 underline underline-offset-4"
        >
          Find another town
        </button>
      </div>
      {loading && <PanelSkeleton what={`the latest from ${town.name}`} minHeight={260} />}
      {failed && (
        <LoadError
          what={`the latest from ${town.name}`}
          onRetry={() => {
            void place.refetch()
            if (id) void list.refetch()
            if (lead) void leadEdition.refetch()
          }}
        />
      )}
      {!loading && !failed && !comingUp.isPending && !comingUp.isError && stories.length === 0 && weeks.length < 2 && upcoming.length === 0 && (
        <p className="text-base text-gray-700" data-testid="home-town-empty">
          {place.data === null
            ? `We don’t have a page for ${town.name}, ${town.stateCode} yet.`
            : `We have no recent meeting records for ${town.name}. That doesn’t mean nothing happened: we may not have them yet.`}
        </p>
      )}
      {comingUp.isError && <LoadError what="the meetings coming up" onRetry={comingUp.refetch} />}
      {place.data && (stories.length > 0 || weeks.length > 1 || upcoming.length > 0 || comingUp.isPending) && (
        <div className={(stories.length > 0 || weeks.length > 1) && (upcoming.length > 0 || comingUp.isPending) ? 'grid gap-8 lg:grid-cols-[2fr_1fr]' : ''}>
          {edition && (stories.length > 0 || weeks.length > 1) && (
            <TopStories
              edition={edition}
              place={place.data}
              compact={upcoming.length === 0}
              today={today}
              weeks={weeks}
              onPick={setPicked}
              leadNews={hasNews ? news.data?.items[0] ?? null : null}
              newsLabel="Local news"
              eventsBadge={
                events.isSuccess && (events.data?.total ?? 0) > 0
                  ? {
                      count: events.data.total,
                      to: townPath(place.data.jurisdiction_id, 'events'),
                      label: 'Local events',
                      title: 'Shows, festivals, city and nonprofit events. Public meetings are listed separately under Meetings.',
                    }
                  : null
              }
            />
          )}
          {comingUp.isPending && <PanelSkeleton what="the meetings coming up" minHeight={160} />}
          <ComingUp items={upcoming.slice(0, 4)} today={today} place={place.data} />
        </div>
      )}
      {place.data && hasNews && (
        <LatestNews data={news.data} place={place.data} />
      )}
      {place.data && <DiscussionBreakdown jurisdictionId={place.data.jurisdiction_id} placeName={place.data.name} />}
      {place.data && showingStateFallback && (
        <LatestNews
          data={stateNews.data}
          place={place.data}
          title={`${place.data.state_code} news`}
          subtitle={`No stories matched ${place.data.name} directly yet. Recent stories from across ${place.data.state_code}:`}
        />
      )}
      {place.data && (
        <div id="home-email-signup">
          <HomeWeekly place={place.data} hasEditions={(list.data?.editions.length ?? 0) > 0} />
        </div>
      )}
    </div>
  )
}

/** The town's weekly email or follow fallback (#4278, #4805): every town offers a way to stay notified. */
export function HomeWeekly({
  place,
  hasEditions = true,
}: {
  place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'>
  hasEditions?: boolean
}) {
  const testId = hasEditions ? 'home-weekly' : 'home-follow'
  const headingId = hasEditions ? 'home-weekly-h' : 'home-follow-h'
  return (
    <section className="mt-8 border-t border-gray-300 pt-5" aria-labelledby={headingId} data-testid={testId}>
      <h2 id={headingId} className="text-xl font-bold text-gray-900">
        {hasEditions ? `Get ${place.name}’s week by email` : `Follow ${place.name} updates by email`}
      </h2>
      <p className="mb-3 mt-1 text-gray-700">
        {hasEditions
          ? 'The week’s main local decisions and upcoming meetings, every Monday.'
          : 'Get notified when new local meetings and decisions are published.'}
      </p>
      <NewsletterSignup jurisdictionId={place.jurisdiction_id} placeName={place.name} quiet />
    </section>
  )
}
