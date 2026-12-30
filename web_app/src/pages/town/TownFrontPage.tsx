import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { CalendarIcon, DocumentTextIcon, MapPinIcon } from '@heroicons/react/24/outline'
import { fetchEdition, fetchEditionList, type EditionDetail } from '../../api/editions'
import { fetchMeetings, type MeetingCard } from '../../api/meetings'
import type { LocalEvents } from '../../api/localEvents'
import type { NewsItem, NewsResponse } from '../../api/news'
import type { PlaceIdentity } from '../../api/places'
import LoadError from '../../components/loading/LoadError'
import PanelSkeleton from '../../components/loading/PanelSkeleton'
import StoryCard, { NewsStoryCard } from '../../components/place/StoryCard'
import StoryPicture from '../../components/StoryPicture'
import DiscussionBreakdown from '../../components/place/DiscussionBreakdown'
import LocalEventList from '../../components/place/LocalEventList'
import PlaceNewsList from '../../components/place/PlaceNewsList'
import CommunityPageLink from '../../components/place/CommunityPageLink'
import PastRecordings from '../../components/place/PastRecordings'
import TownFollow from '../../components/place/TownFollow'
import JustDecided from '../../components/place/JustDecided'
import LawsAndBills from '../../components/place/LawsAndBills'
import VotesCard from '../../components/place/VotesCard'
import LatestMeetingsList from '../../components/place/LatestMeetingsList'
import NextUp from '../../components/place/NextUp'
import DateBadge from '../../components/DateBadge'
import { usePlaceEvents } from '../../hooks/usePlaceEvents'
import { usePlaceNews, useStateNews } from '../../hooks/usePlaceNews'
import { usePlacePublicSafetyNews } from '../../hooks/usePlacePublicSafety'
import { useTownComingUp } from '../../hooks/useTownComingUp'
import { useTopicStories } from '../../hooks/useTopicStories'
import { useLoadTimeout } from '../../hooks/useLoadTimeout'
import { newsCheckedLabel } from '../../utils/newsChecked'
import { storyHref } from '../../utils/storyPath'
import { distinctStoryPictures, pickDistinctPicture, storyPicture, type StoryPictureName } from '../../utils/storyPictures'
import { aboutPrivatePerson, frontWeeks, justDecided, localIsoDate, nextUp, normalizeStoryTitle, storyWeeks, topStories, weekAgo, type ComingUpItem } from '../../utils/townFront'
import { townPath } from '../../utils/townPaths'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import { weekLabel } from '../ThisWeek'
import { townLabel, useTown } from './TownLayout'
import { newsTopicLabel } from '../../components/place/PlaceNewsList'
import { PublicSafetyNewsSection } from './TownPublicSafety'
import { PLAIN_NAMES } from '../../utils/plainNames'
import { NEUTRAL_LINE } from '../../utils/neutralLine'

/**
 * A town's front page (#4204, #5542): what was just decided, with what's coming up and the news beside it, then the weekly
 * email; after them the other meetings, how much was discussed, the topics, the money banner, short ways into the sections,
 * and the data stories. Every item is a real record of this place; a block with no records isn't drawn.
 */

/** How many of the town's newest meetings the page reads: enough to find two with a decision between the ones without. */
const LATEST = 20

const rule = 'mt-10 border-t-2 border-gray-900 pt-5'

export function TopStories({ edition, place, compact = false, today, weeks = [], onPick, leadNews = null, newsLabel = 'News', eventsBadge = null }: {
  edition: EditionDetail
  place: Pick<PlaceIdentity, 'name'>
  /** On a wide screen, the other stories stand beside the lead instead of under it: home stays short (#4138). */
  compact?: boolean
  /** The reader's own date, to say how long ago the week was (#4395). */
  today: string
  /** Weeks the reader can switch to, newest first; pills show when there is more than one. */
  weeks?: string[]
  onPick?: (weekStart: string) => void
  /** Optional lead news story mixed into the top-right slot above the fold (#5053). */
  leadNews?: NewsItem | null
  /** Kicker / scope label for leadNews (e.g. 'News' or 'GA news'). */
  newsLabel?: string
  /** Optional top-right local events count badge that drills down to Events without listing them inline. */
  eventsBadge?: { count: number; to: string; label?: string; title?: string } | null
}) {
  const stories = topStories(edition)
  const pills = weeks.length > 1 && onPick
  if (stories.length === 0 && !leadNews && !pills) return null
  const rollup = edition.edition_kind === 'county_rollup'
  const ago = weekAgo(edition.week_start, today)
  const label = (w: string) => weekAgo(w, today) ?? weekLabel(w)
  type MixedCard =
    | { kind: 'meeting'; key: string; line: (typeof stories)[number] }
    | { kind: 'news'; key: string; item: NewsItem }
  const cards: MixedCard[] = stories.map((l) => ({ kind: 'meeting', key: l.weekly_edition_item_id, line: l }))
  if (leadNews) {
    const insertAt = cards.length > 0 ? 1 : 0
    cards.splice(insertAt, 0, { kind: 'news', key: `news-${leadNews.news_story_id}`, item: leadNews })
  }
  const visibleCards = cards.slice(0, 3)
  return (
    <section aria-labelledby="top-stories" data-testid="top-stories">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="top-stories" className="text-lg font-bold text-gray-900">
          Top stories
        </h2>
        {eventsBadge && eventsBadge.count > 0 && (
          <Link
            to={eventsBadge.to}
            data-testid="upcoming-events-badge"
            title={eventsBadge.title}
            className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-900 hover:bg-teal-100"
          >
            <CalendarIcon className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
            <span>{eventsBadge.label ?? 'Local events'}</span>
            <span className="inline-flex min-w-[20px] items-center justify-center rounded-full bg-[#0f766e] px-1.5 py-0.5 text-[11px] font-bold text-white">
              {eventsBadge.count.toLocaleString()}
            </span>
          </Link>
        )}
      </div>
      <p className="mb-3 text-sm text-gray-600" data-testid="top-stories-week">
        {rollup ? `From meetings across ${place.name}` : `From ${place.name} meetings`}
        {leadNews ? ` and ${newsLabel}` : ''},{' '}
        {ago ? `${ago.toLowerCase()}${edition.is_live && ago === 'This week' ? ' so far' : ''} (${weekLabel(edition.week_start)})` : `week of ${weekLabel(edition.week_start)}`}
      </p>
      {pills && (
        <div className="mb-3 flex flex-wrap gap-2" role="group" aria-label="Choose the week">
          {weeks.map((w) => (
            <button
              key={w}
              type="button"
              aria-pressed={w === edition.week_start}
              title={weekLabel(w)}
              onClick={() => onPick(w)}
              className={`rounded-full border px-3 py-1 text-sm font-semibold ${
                w === edition.week_start ? 'border-[#0f766e] bg-[#0f766e] text-white' : 'border-gray-300 bg-white text-gray-700 hover:bg-gray-50'
              }`}
            >
              {label(w)}
            </button>
          ))}
        </div>
      )}
      {visibleCards.length === 0 && <p className="text-gray-700">No top stories that week.</p>}
      <ul className={`grid gap-4 sm:grid-cols-2 ${compact && visibleCards.length > 2 ? 'lg:grid-cols-3' : ''}`}>
        {(() => {
          const usedPics = new Set<StoryPictureName>()
          return visibleCards.map((c, i) => {
            // Three stories: a large lead. Two stand side by side, with no empty corner. One has the width to itself.
            const large = i === 0 && visibleCards.length !== 2
            const sizes = large ? '(min-width: 1152px) 1104px, 100vw' : '(min-width: 640px) 550px, 100vw'
            const avoid = new Set(usedPics)
            const basePic = c.kind === 'news'
              ? storyPicture({ title: c.item.title, source_kind: 'meeting', subject: null })
              : storyPicture(c.line)
            const picked = pickDistinctPicture(basePic, usedPics)
            usedPics.add(picked)
            return (
              <li key={c.key} className={large ? `sm:col-span-2 ${compact && visibleCards.length > 2 ? 'lg:row-span-2' : ''}` : ''}>
                {c.kind === 'news' ? (
                  <NewsStoryCard item={c.item} kicker={newsLabel} index={i} sizes={sizes} picture={picked} />
                ) : (
                  <StoryCard line={c.line} rollup={rollup} index={i} sizes={sizes} avoidPictures={avoid} />
                )}
              </li>
            )
          })
        })()}
      </ul>
    </section>
  )
}

const COMING_UP_PAGE_SIZE = 3

export function ComingUp({ items, today, place }: { items: ComingUpItem[]; today: string; place: Pick<PlaceIdentity, 'name'> }) {
  const [page, setPage] = useState(0)
  if (items.length === 0) return null

  const totalPages = Math.ceil(items.length / COMING_UP_PAGE_SIZE)
  const currentPage = Math.min(page, totalPages - 1)
  const start = currentPage * COMING_UP_PAGE_SIZE
  const visible = items.slice(start, start + COMING_UP_PAGE_SIZE)

  return (
    <section aria-labelledby="coming-up" data-testid="coming-up">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="coming-up" className="text-lg font-bold text-gray-900">
          Coming up in {place.name}
        </h2>
        {items.length > COMING_UP_PAGE_SIZE && (
          <span className="text-xs font-medium text-gray-600" data-testid="coming-up-count">
            {start + 1}–{start + visible.length} of {items.length.toLocaleString()}
          </span>
        )}
      </div>
      <p className="mt-0.5 text-sm text-gray-600">Public meetings</p>
      <ul className="mt-3 space-y-3">
        {(() => {
          const pics = distinctStoryPictures(
            visible.map((m) => storyPicture({ title: m.title, source_kind: 'meeting', subject: null })),
          )
          return visible.map((m, idx) => {
            const pic = pics[idx]!
          // The day is the badge; the line under the title is the posted time and room.
          const locationText = m.details.slice(1).join(' · ')
          const metaLine = m.details.filter(Boolean).join(' · ')
          return (
            <li
              key={m.key}
              className="relative aspect-[16/9] w-full overflow-hidden rounded-xl bg-gray-900 text-white shadow-sm transition-shadow hover:shadow-md"
              data-testid="coming-up-card"
            >
              <StoryPicture name={pic} className="h-full w-full object-cover" sizes="(min-width: 1024px) 360px, 100vw" />
              <div
                aria-hidden="true"
                className="absolute inset-0 bg-gradient-to-t from-gray-950/95 via-gray-950/55 to-gray-950/20"
              />
              <div className="absolute inset-x-0 top-0 flex items-start justify-between gap-2 p-2.5">
                <span className="flex items-start gap-2">
                  <DateBadge date={m.date} className="ring-1 ring-white/40" />
                  {m.date === today && (
                    <span className="rounded-full bg-gray-950/80 px-2.5 py-0.5 text-xs font-semibold text-white">Today</span>
                  )}
                </span>
                {m.canceled && (
                  <span className="rounded-full bg-gray-950/85 px-2.5 py-0.5 text-xs font-semibold text-white">
                    Canceled
                  </span>
                )}
              </div>
              <div className="absolute inset-x-0 bottom-0 p-3">
                <h3 className="line-clamp-2 text-sm font-bold leading-snug text-white">{m.title}</h3>
                {metaLine && (
                  <p className="mt-1 flex items-center gap-1.5 text-xs text-gray-200">
                    {locationText ? (
                      <MapPinIcon className="h-3.5 w-3.5 shrink-0 text-gray-300" aria-hidden="true" />
                    ) : (
                      <CalendarIcon className="h-3.5 w-3.5 shrink-0 text-gray-300" aria-hidden="true" />
                    )}
                    <span className="truncate">{metaLine}</span>
                  </p>
                )}
                {/* We hold no page for a coming meeting, so its source is a link of its own, named as the source (#4912). */}
                {m.href && (
                  <a
                    href={m.href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-1.5 inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-200 underline underline-offset-2 hover:text-white"
                  >
                    <DocumentTextIcon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <span>{m.hrefLabel}</span>
                  </a>
                )}
              </div>
            </li>
          )
          })
        })()}
      </ul>
      {totalPages > 1 && (
        <nav
          aria-label={`Upcoming meetings in ${place.name}`}
          data-testid="coming-up-pager"
          className="mt-3 flex items-center justify-between gap-2 border-t border-gray-200 pt-2.5"
        >
          <button
            type="button"
            onClick={() => setPage((p) => Math.max(0, p - 1))}
            disabled={currentPage === 0}
            className="rounded-full border border-gray-300 bg-white px-3 py-1 text-xs font-semibold text-gray-800 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
          >
            ← Prev
          </button>
          <span className="text-xs font-medium text-gray-600">
            Page {currentPage + 1} of {totalPages}
          </span>
          <button
            type="button"
            onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
            disabled={currentPage >= totalPages - 1}
            className="rounded-full border border-gray-300 bg-white px-3 py-1 text-xs font-semibold text-gray-800 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Next →
          </button>
        </nav>
      )}
    </section>
  )
}

/** The next few things to go to (#4223). Public meetings are in Coming up, never here. */
export function NextEvents({ data, place }: { data: LocalEvents | undefined; place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'> }) {
  if (!data || data.events.length === 0) return null
  return (
    <section className={rule} aria-labelledby="town-events">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="town-events" className="text-xl font-bold text-gray-900">
          Events in {place.name}
        </h2>
        <Link to={townPath(place.jurisdiction_id, 'events')} className="font-semibold text-teal-800 hover:underline">
          {data.total > 1 ? `All ${data.total.toLocaleString()} events →` : 'See the event →'}
        </Link>
      </div>
      <LocalEventList events={data.events.slice(0, 4)} heading="h3" />
      {/* #4556: Ticketmaster is credited wherever its shows appear. */}
      {data.events.slice(0, 4).some((e) => e.host_kind === 'ticketmaster') && (
        <p className="mt-2 text-sm text-gray-600" data-testid="town-events-ticketmaster">
          Some shows at public venues are listed from Ticketmaster.
        </p>
      )}
    </section>
  )
}

const NEWS_PAGE_SIZE = 3

/** The town's news headlines (#4219), shown prominently with a clean pager (no inner scrollbar). */
export function LatestNews({
  data,
  place,
  title,
  subtitle,
  first = false,
}: {
  data: NewsResponse | undefined
  place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'>
  title?: string
  subtitle?: string
  /** The first block of its column: no rule above it. */
  first?: boolean
}) {
  const [page, setPage] = useState(0)
  if (!data || data.items.length === 0) return null

  const totalPages = Math.ceil(data.items.length / NEWS_PAGE_SIZE)
  const currentPage = Math.min(page, totalPages - 1)
  const start = currentPage * NEWS_PAGE_SIZE
  const visible = data.items.slice(start, start + NEWS_PAGE_SIZE)
  const end = start + visible.length
  const checked = newsCheckedLabel(data.checked_at)

  return (
    <section className={first ? undefined : rule} aria-labelledby="town-news" data-testid="latest-news">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 id="town-news" className="text-xl font-bold text-gray-900">
            {title ?? `${place.name} in the news`}
          </h2>
          {checked && (
            <p className="mt-1 text-sm text-gray-600" data-testid="news-checked">
              {checked}
            </p>
          )}
          {subtitle && <p className="mt-1 text-sm text-gray-600">{subtitle}</p>}
        </div>
        <span className="text-xs font-medium text-gray-600" data-testid="latest-news-count">
          {data.items.length > NEWS_PAGE_SIZE
            ? `Showing ${start + 1}–${end} of ${data.items.length.toLocaleString()}`
            : `${data.items.length.toLocaleString()} ${data.items.length === 1 ? 'story' : 'stories'}`}
        </span>
      </div>
      <PlaceNewsList items={visible} heading="h3" />
      {totalPages > 1 && (
        <nav
          aria-label={`${place.name} news pages`}
          data-testid="latest-news-pager"
          className="mt-3 flex items-center justify-between gap-2 border-t border-gray-200 pt-2.5"
        >
          <button
            type="button"
            onClick={() => setPage((p) => Math.max(0, p - 1))}
            disabled={currentPage === 0}
            className="rounded-full border border-gray-300 bg-white px-3 py-1 text-xs font-semibold text-gray-800 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
          >
            ← Newer
          </button>
          <span className="text-xs font-medium text-gray-600">
            Page {currentPage + 1} of {totalPages}
          </span>
          <button
            type="button"
            onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
            disabled={currentPage >= totalPages - 1}
            className="rounded-full border border-gray-300 bg-white px-3 py-1 text-xs font-semibold text-gray-800 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Older →
          </button>
        </nav>
      )}
    </section>
  )
}

function MoneyBanner({ place }: { place: PlaceIdentity }) {
  return (
    <section className={rule} aria-labelledby="town-money">
      <div className="flex flex-col gap-4 rounded-2xl border border-teal-300 bg-emerald-50 p-5 sm:flex-row sm:items-center">
        <div className="flex-1">
          <h2 id="town-money" className="text-xl font-bold text-gray-900">
            How much of your money is on the line?
          </h2>
          <p className="mt-1 text-gray-700">See what you pay, where it goes and what it means for your grandkids.</p>
        </div>
        <Link
          to={townPath(place.jurisdiction_id, 'money')}
          className="shrink-0 rounded-full bg-[#0f766e] px-6 py-3 text-center font-bold text-white hover:bg-[#115e59]"
        >
          {PLAIN_NAMES.taxes} →
        </Link>
      </div>
    </section>
  )
}

export function SectionTeasers({ place }: { place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'> }) {
  const teasers = [
    { to: townPath(place.jurisdiction_id, 'government'), title: 'Government', line: 'Who governs, who was heard from lately, and the local laws on file.' },
    { to: townPath(place.jurisdiction_id, 'community'), title: 'Community', line: 'Shelter, food, health care and other help nearby.' },
    { to: '/near-home', title: 'Near my home', line: 'Decisions, food, shelter and health care near you, or in your ZIP code.' },
    { to: '/who-governs', title: 'Who governs where I live', line: 'Whether the city or the county makes the decisions where you live.' },
  ]
  return (
    <section className={rule} aria-label="More from this town">
      <ul className="grid gap-6 sm:grid-cols-2">
        {teasers.map((t) => (
          <li key={t.title}>
            <h2 className="text-xl font-bold text-gray-900">
              <Link to={t.to} className="hover:underline">
                {t.title} <span aria-hidden="true">→</span>
              </Link>
            </h2>
            <p className="mt-1 text-gray-700">{t.line}</p>
          </li>
        ))}
      </ul>
      <CommunityPageLink jurisdictionId={place.jurisdiction_id} placeName={place.name} />
    </section>
  )
}

function DataStories({ place }: { place: PlaceIdentity }) {
  const { live } = useTopicStories()
  if (live.length === 0) return null
  const city = place.jurisdiction_type === 'city' || place.jurisdiction_type === 'town' ? place.name : null
  const query = new URLSearchParams()
  if (city) query.set('city', city)
  return (
    <section className={rule} aria-labelledby="town-stories">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="town-stories" className="text-xl font-bold text-gray-900">
          Explore data stories
        </h2>
        <Link to="/stories" className="font-semibold text-teal-800 hover:underline">
          All data stories →
        </Link>
      </div>
      <ul className="flex flex-wrap gap-3">
        {live.slice(0, 6).map((s) => (
          <li key={s.id}>
            <Link
              to={storyHref(s.id, place.state_code, query)}
              className="inline-block rounded-full border border-gray-400 bg-white px-4 py-2 font-semibold text-gray-900 hover:bg-gray-50"
            >
              {s.title}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

/**
 * Multi-topic news overview on a town's front page (#5044): replaces the single hardcoded animal shelter block with
 * topic filter pills and a 2-column StoryCard overlay grid spanning multiple topics (round-robin under "All topics").
 */
function TownTopicsOverview({
  place,
  excludeIds,
  excludeTitles,
}: {
  place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'>
  excludeIds?: ReadonlySet<string>
  excludeTitles?: ReadonlySet<string>
}) {
  const { data } = usePlacePublicSafetyNews(place.jurisdiction_id)
  const [selectedTopic, setSelectedTopic] = useState<string | null>(null)
  const items = (data?.items ?? []).filter((item) => {
    if (excludeIds?.has(item.news_item_id)) return false
    const norm = normalizeStoryTitle(item.title)
    if (norm && excludeTitles?.has(norm)) return false
    return true
  })
  if (items.length === 0) return null

  const counts = new Map<string, number>()
  for (const item of items) counts.set(item.topic_slug, (counts.get(item.topic_slug) ?? 0) + 1)
  const topics = Array.from(counts.entries()).sort((a, b) => b[1] - a[1])

  let shown = items
  if (selectedTopic && counts.has(selectedTopic)) {
    shown = items.filter((item) => item.topic_slug === selectedTopic).slice(0, 4)
  } else {
    // Round-robin across topics so multiple topics are visible at once instead of one topic filling all 4 cards.
    const buckets = topics.map(([slug]) => items.filter((i) => i.topic_slug === slug))
    const picked: typeof items = []
    let round = 0
    while (picked.length < 4) {
      let added = false
      for (const b of buckets) {
        if (round < b.length && picked.length < 4) {
          picked.push(b[round])
          added = true
        }
      }
      if (!added) break
      round += 1
    }
    shown = picked
  }

  return (
    <section className={rule} aria-labelledby="topics-in-town" data-testid="town-topics-overview">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="topics-in-town" className="text-2xl font-bold text-gray-900" style={{ fontFamily: 'Merriweather, Georgia, serif' }}>
          Topics in {place.name}
        </h2>
        <div className="flex flex-wrap gap-4 text-sm font-semibold">
          <Link to={townPath(place.jurisdiction_id, 'public-safety')} className="text-teal-800 underline">
            See public safety
          </Link>
          <Link to={townPath(place.jurisdiction_id, 'news')} className="text-teal-800 underline">
            See all local news
          </Link>
        </div>
      </div>

      {topics.length > 1 && (
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Filter stories by topic">
          <button
            type="button"
            onClick={() => setSelectedTopic(null)}
            aria-pressed={selectedTopic === null}
            className={`rounded-full px-3 py-1 text-sm font-semibold ${
              selectedTopic === null ? 'bg-teal-800 text-white' : 'border border-gray-300 bg-white text-gray-800 hover:bg-gray-50'
            }`}
          >
            All topics ({items.length})
          </button>
          {topics.map(([slug, n]) => (
            <button
              key={slug}
              type="button"
              onClick={() => setSelectedTopic(slug)}
              aria-pressed={selectedTopic === slug}
              className={`rounded-full px-3 py-1 text-sm font-semibold ${
                selectedTopic === slug ? 'bg-teal-800 text-white' : 'border border-gray-300 bg-white text-gray-800 hover:bg-gray-50'
              }`}
            >
              {newsTopicLabel(slug)} ({n})
            </button>
          ))}
        </div>
      )}

      <div className="mt-4">
        <PublicSafetyNewsSection items={shown} place={place} />
      </div>
    </section>
  )
}

/** A called-off meeting is named so by its own government, in its title. */
const CANCELED = /\bcancel(?:l)?ed\b/i

/** The meetings a town's front page leads with, and whether they are there for a decision. */
// eslint-disable-next-line react-refresh/only-export-components
export function leadMeetings(meetings: MeetingCard[] | undefined): { shown: MeetingCard[]; decided: boolean } {
  const decided = justDecided(meetings)
  return decided.length > 0 ? { shown: decided, decided: true } : { shown: (meetings ?? []).filter((m) => !aboutPrivatePerson(m) && !CANCELED.test(m.title ?? '')).slice(0, 2), decided: false }
}

export default function TownFrontPage() {
  const place = useTown()
  const id = place.jurisdiction_id
  useDocumentTitle(`Our Town: ${townLabel(place)}`)
  const today = localIsoDate(new Date())

  const list = useQuery({ queryKey: ['editions', 'list', id, 'live'], queryFn: () => fetchEditionList({ jurisdictionId: id, includeLive: true }) })
  // A county's page leads with the week's stories from the cities and towns in it; any other place with its own meetings.
  // Until the list says which, or when it can't be loaded, a county is one: its page never opens on a town's cards.
  const rollup = list.data ? list.data.edition_kind === 'county_rollup' : place.jurisdiction_type === 'county'
  const { lead: newestLead, newest } = frontWeeks(list.data?.editions ?? [])
  const weeks = storyWeeks(list.data?.editions ?? [])
  const [picked, setPicked] = useState<string | null>(null)
  const lead = picked && weeks.includes(picked) ? picked : newestLead
  const leadEdition = useQuery({
    queryKey: ['editions', 'edition', id, lead],
    queryFn: () => fetchEdition(id, lead!),
    enabled: rollup && Boolean(lead),
    // Another week of the same county keeps the cards in place while it loads; another county never shows this one's.
    placeholderData: (previous, query) => (query?.queryKey[2] === id ? previous : undefined),
  })
  const newestEdition = useQuery({
    queryKey: ['editions', 'edition', id, newest],
    queryFn: () => fetchEdition(id, newest!),
    enabled: rollup && Boolean(newest && newest !== lead),
  })
  const meetings = useQuery({
    queryKey: ['town', 'latest-meetings', id],
    queryFn: () => fetchMeetings({ jurisdictionId: id, sort: 'recent', limit: LATEST }).then((r) => r.items),
    staleTime: 5 * 60_000,
  })
  const events = usePlaceEvents(id)
  const news = usePlaceNews(id)
  const hasNews = (news.data?.items.length ?? 0) > 0
  const stateNews = useStateNews(place.state_code, news.isSuccess && !hasNews)
  const showingStateFallback = !hasNews && (stateNews.data?.items.length ?? 0) > 0

  const edition = leadEdition.data ?? null
  const storiesPending = list.isPending || (rollup && Boolean(lead) && leadEdition.isPending)
  const storiesError = rollup && (list.isError || leadEdition.isError)
  // A place's posted meetings with their time and room; a county edition's agenda items (release review 2026-12-18).
  const comingUp = useTownComingUp({ id, rollup, newest: newest === lead ? edition : newestEdition.data, today, ready: !storiesPending })
  const storiesTimeout = useLoadTimeout(storiesPending)
  const comingUpTimeout = useLoadTimeout(comingUp.isPending)
  const meetingsTimeout = useLoadTimeout(meetings.isPending)
  const storiesFailed = storiesError || (rollup && storiesPending && storiesTimeout.timedOut)
  const comingUpFailed = comingUp.isError || (comingUp.isPending && comingUpTimeout.timedOut)
  const meetingsFailed = meetings.isError || (meetings.isPending && meetingsTimeout.timedOut)

  const { shown, decided } = leadMeetings(rollup ? [] : meetings.data)
  const upcoming = nextUp(comingUp.items, events.data?.events, today)
  const stories = topStories(edition)
  const showStories = rollup && Boolean(edition) && (stories.length > 0 || weeks.length > 1)
  const eventCount = events.data?.total ?? 0
  const shownNewsIds = new Set((news.data?.items ?? []).map((i) => i.news_item_id).filter((nid): nid is string => Boolean(nid)))
  const shownNewsTitles = new Set((news.data?.items ?? []).map((i) => normalizeStoryTitle(i.title)).filter(Boolean))
  const nothing =
    !storiesPending && !storiesFailed && !comingUp.isPending && !comingUpFailed && !showStories && upcoming.length === 0 && meetings.isSuccess && meetings.data.length === 0
  const side = upcoming.length > 0 || eventCount > 0 || events.isError || comingUp.isPending || comingUpFailed || hasNews

  return (
    <div data-testid="town-front">
      {nothing && (
        <PastRecordings
          jurisdictionId={id}
          placeName={place.name}
          fallback={
            <p className="rounded-lg border border-gray-200 bg-white p-8 text-center text-gray-700" data-testid="town-empty">
              No meetings recorded for {place.name} yet.
            </p>
          }
        />
      )}
      <div className={`grid gap-8 ${side && !nothing ? 'lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)] lg:grid-rows-[auto_1fr] lg:gap-x-10' : ''} lg:gap-y-0`}>
        {!nothing && (
          <div className="min-w-0">
            {rollup ? (
              <>
                {storiesPending && !storiesFailed && <PanelSkeleton what="the top stories" minHeight={320} />}
                {storiesFailed && (
                  <LoadError
                    what="the top stories"
                    onRetry={() => {
                      storiesTimeout.reset()
                      void list.refetch()
                      if (lead) void leadEdition.refetch()
                    }}
                  />
                )}
                {edition && showStories && <TopStories edition={edition} place={place} today={today} weeks={weeks} onPick={setPicked} />}
                {!storiesPending && <p className="mt-4 text-sm text-gray-600">{NEUTRAL_LINE}</p>}
              </>
            ) : (
              <>
                {meetings.isPending && !meetingsFailed && <PanelSkeleton what="the latest decisions" minHeight={520} />}
                {meetingsFailed && (
                  <LoadError
                    what="the latest decisions"
                    onRetry={() => {
                      meetingsTimeout.reset()
                      void meetings.refetch()
                    }}
                  />
                )}
                <JustDecided meetings={shown} decided={decided} today={today} />
                {meetings.isSuccess && shown.length === 0 && (
                  <p className="m-0 rounded-lg border border-gray-200 bg-white p-6 text-gray-700" data-testid="town-no-lead">
                    {meetings.data.length === 0 ? `No meetings recorded for ${place.name} yet.` : `${place.name}’s latest meetings are listed below.`}
                  </p>
                )}
              </>
            )}
            <VotesCard key={id} placeId={id} placeName={place.name} section />
          </div>
        )}
        {side && (
          <div className={`min-w-0 space-y-8 ${nothing ? '' : 'lg:col-start-2 lg:row-span-2 lg:row-start-1'}`}>
            {/* News first (owner, 2026-12-29, #5628): under a long Coming up list it read as no news at all. */}
            {hasNews && <LatestNews data={news.data} place={place} first />}
            {comingUp.isPending && !comingUpFailed && <PanelSkeleton what="the meetings coming up" minHeight={160} />}
            {comingUpFailed && (
              <LoadError
                what="the meetings coming up"
                onRetry={() => {
                  comingUpTimeout.reset()
                  comingUp.refetch()
                }}
              />
            )}
            {!comingUp.isPending && (
              <NextUp items={upcoming} place={place} today={today} meetings={comingUp.total} events={eventCount} eventsFailed={events.isError} />
            )}
          </div>
        )}
        {/* Last on a phone (#5633): it has the state's bills, and the town's own news comes before those. */}
        {!nothing && <div className="min-w-0 empty:hidden max-lg:[&>section]:mt-0"><LawsAndBills place={place} /></div>}
      </div>
      <div id="town-follow">
        <TownFollow place={place} kind={(list.data?.editions.length ?? 0) > 0 ? 'weekly' : 'follow'} />
      </div>
      {showingStateFallback && (
        <LatestNews
          data={stateNews.data}
          place={place}
          title={`${place.state_code} news`}
          subtitle={`No stories matched ${place.name} directly yet. Recent stories from across ${place.state_code}:`}
        />
      )}
      {rollup && meetings.isPending && !meetingsFailed && (
        <div className={rule}>
          <PanelSkeleton what="the latest meetings" minHeight={420} />
        </div>
      )}
      {rollup && meetingsFailed && (
        <LoadError
          what="the latest meetings"
          onRetry={() => {
            meetingsTimeout.reset()
            void meetings.refetch()
          }}
        />
      )}
      {meetings.data && meetings.data.length > shown.length && (
        <div className={rule}>
          <LatestMeetingsList meetings={meetings.data} place={place} skip={shown} />
        </div>
      )}
      <DiscussionBreakdown jurisdictionId={id} placeName={place.name} />
      <TownTopicsOverview place={place} excludeIds={shownNewsIds} excludeTitles={shownNewsTitles} />
      <MoneyBanner place={place} />
      <SectionTeasers place={place} />
      <DataStories place={place} />
    </div>
  )
}
