import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchEdition, fetchEditionList, type EditionDetail, type EditionLine } from '../../api/editions'
import { fetchMeetings } from '../../api/meetings'
import type { LocalEvents } from '../../api/localEvents'
import type { PlaceIdentity } from '../../api/places'
import LoadError from '../../components/loading/LoadError'
import PanelSkeleton from '../../components/loading/PanelSkeleton'
import MeetingThumbnail from '../../components/MeetingThumbnail'
import StoryPicture from '../../components/StoryPicture'
import LocalEventList from '../../components/place/LocalEventList'
import CommunityPageLink from '../../components/place/CommunityPageLink'
import PastRecordings from '../../components/place/PastRecordings'
import TownFollow from '../../components/place/TownFollow'
import { WhatsNewSection } from '../../components/place/MeetingHighlights'
import { usePlaceEvents } from '../../hooks/usePlaceEvents'
import { useTopicStories } from '../../hooks/useTopicStories'
import { storyHref } from '../../utils/storyPath'
import { storyPicture } from '../../utils/storyPictures'
import { comingUp, frontWeeks, localIsoDate, storyLink, topStories, videoIdOf } from '../../utils/townFront'
import { townPath } from '../../utils/townPaths'
import { useDocumentTitle } from '../../utils/useDocumentTitle'
import { dayLabel, weekLabel } from '../ThisWeek'
import { townLabel, useTown } from './TownLayout'
import { PLAIN_NAMES } from '../../utils/plainNames'

/**
 * A town's front page (#4204), in the order of the owner's site map (4.1): top stories with what's coming up beside them,
 * the latest meetings, the money banner, short ways into the sections, and the data stories. Every item is a teaser for
 * its own page, and every one is a real record of this place; a block with no records isn't drawn.
 */

const rule = 'mt-10 border-t-2 border-gray-900 pt-5'

function StoryTitle({ line, className }: { line: EditionLine; className: string }) {
  const link = storyLink(line)
  return link.internal ? (
    <Link to={link.to} className={className}>
      {line.title}
    </Link>
  ) : (
    <a href={link.to} target="_blank" rel="noopener noreferrer" className={className}>
      {line.title}
    </a>
  )
}

function byline(line: EditionLine, rollup: boolean): string {
  const votes = line.votes_yes != null && line.votes_no != null ? `${line.votes_yes}–${line.votes_no}` : null
  return [rollup ? line.from_name : null, line.body_name, line.outcome, votes, dayLabel(line.occurred_on)].filter(Boolean).join(' · ')
}

export function TopStories({ edition, place, video = true }: {
  edition: EditionDetail
  place: Pick<PlaceIdentity, 'name'>
  /** Draw the lead story's video still across the top; home puts its drawing beside it instead, to stay short (#4138). */
  video?: boolean
}) {
  const [lead, ...rest] = topStories(edition)
  if (!lead) return null
  const rollup = edition.edition_kind === 'county_rollup'
  const leadVideo = video ? videoIdOf(lead) : null
  return (
    <section aria-labelledby="top-stories" data-testid="top-stories">
      <h2 id="top-stories" className="text-lg font-bold text-gray-900">
        Top stories
      </h2>
      <p className="mb-3 text-sm text-gray-600">
        {rollup ? `From meetings across ${place.name}` : `From ${place.name} meetings`}, week of {weekLabel(edition.week_start)}
      </p>
      {leadVideo && (
        <div className="mb-3 overflow-hidden rounded-lg">
          <MeetingThumbnail videoId={leadVideo} alt={lead.title ?? undefined} place={lead.from_name ?? place.name} date={lead.occurred_on} />
        </div>
      )}
      <div className={leadVideo ? '' : 'gap-6 sm:flex sm:items-start'}>
        {!leadVideo && <StoryPicture name={storyPicture(lead)} className="mb-3 w-full rounded-lg sm:mb-0 sm:w-2/5 sm:max-w-[400px] sm:shrink-0" />}
        <div className="min-w-0">
          <h3 className="text-2xl font-bold leading-snug text-gray-900 sm:text-3xl">
            <StoryTitle line={lead} className="hover:underline" />
          </h3>
          {lead.summary && <p className="mt-2 text-gray-800">{lead.summary.replace(/<\/?mark>/g, '')}</p>}
          <p className="mt-2 text-sm text-gray-600">{byline(lead, rollup)}</p>
        </div>
      </div>
      {rest.length > 0 && (
        <ul className="mt-5 grid gap-5 border-t border-gray-300 pt-4 sm:grid-cols-2">
          {rest.map((l) => (
            <li key={l.weekly_edition_item_id} className="flex items-start gap-3">
              <StoryPicture name={storyPicture(l)} className="w-28 shrink-0 rounded" />
              <div className="min-w-0">
                <h3 className="text-lg font-bold leading-snug text-gray-900">
                  <StoryTitle line={l} className="hover:underline" />
                </h3>
                <p className="mt-1 text-sm text-gray-600">{byline(l, rollup)}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export function ComingUp({ lines, today, place, rollup }: { lines: EditionLine[]; today: string; place: Pick<PlaceIdentity, 'name'>; rollup: boolean }) {
  if (lines.length === 0) return null
  return (
    <section aria-labelledby="coming-up" data-testid="coming-up">
      <h2 id="coming-up" className="text-lg font-bold text-gray-900">
        Coming up in {place.name}
      </h2>
      <ul className="mt-2 divide-y divide-gray-200">
        {lines.slice(0, 6).map((l) => (
          <li key={l.weekly_edition_item_id} className="py-3">
            <a href={l.source_url} target="_blank" rel="noopener noreferrer" className="font-semibold text-gray-900 hover:underline">
              {l.title}
            </a>
            <p className="text-sm text-gray-600">
              {[l.occurred_on === today ? 'Today' : dayLabel(l.occurred_on), rollup ? l.from_name : null].filter(Boolean).join(' · ')}
            </p>
          </li>
        ))}
      </ul>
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
                {t.title} →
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

export default function TownFrontPage() {
  const place = useTown()
  const id = place.jurisdiction_id
  useDocumentTitle(`Our Town: ${townLabel(place)}`)
  const today = localIsoDate(new Date())

  const list = useQuery({ queryKey: ['editions', 'list', id], queryFn: () => fetchEditionList({ jurisdictionId: id }) })
  const { lead, newest } = frontWeeks(list.data?.editions ?? [])
  const leadEdition = useQuery({
    queryKey: ['editions', 'edition', id, lead],
    queryFn: () => fetchEdition(id, lead!),
    enabled: Boolean(lead),
  })
  const newestEdition = useQuery({
    queryKey: ['editions', 'edition', id, newest],
    queryFn: () => fetchEdition(id, newest!),
    enabled: Boolean(newest && newest !== lead),
  })
  const meetings = useQuery({
    queryKey: ['town', 'latest-meetings', id],
    queryFn: () => fetchMeetings({ jurisdictionId: id, sort: 'recent', limit: 6 }).then((r) => r.items),
    staleTime: 5 * 60_000,
  })

  const events = usePlaceEvents(id)

  const loading = list.isPending || (Boolean(lead) && leadEdition.isPending)
  const failed = list.isError || leadEdition.isError
  const edition = leadEdition.data ?? null
  const upcoming = comingUp(newest === lead ? edition : newestEdition.data, today)
  const rollup = (edition ?? newestEdition.data)?.edition_kind === 'county_rollup'
  const stories = topStories(edition)
  const nothing = !loading && !failed && stories.length === 0 && upcoming.length === 0 && meetings.isSuccess && meetings.data.length === 0

  return (
    <div data-testid="town-front">
      {loading && <PanelSkeleton what="the top stories" minHeight={320} />}
      {failed && <LoadError what="the top stories" onRetry={() => { void list.refetch(); if (lead) void leadEdition.refetch() }} />}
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
      {(stories.length > 0 || upcoming.length > 0) && (
        <div className={stories.length > 0 && upcoming.length > 0 ? 'grid gap-8 lg:grid-cols-[2fr_1fr]' : ''}>
          {edition && stories.length > 0 && <TopStories edition={edition} place={place} />}
          <ComingUp lines={upcoming} today={today} place={place} rollup={rollup} />
        </div>
      )}
      {meetings.isPending && (
        <div className={rule}>
          <PanelSkeleton what="the latest meetings" minHeight={420} />
        </div>
      )}
      {meetings.isError && <LoadError what="the latest meetings" onRetry={() => void meetings.refetch()} />}
      {meetings.data && meetings.data.length > 0 && (
        <div className={rule}>
          <div className="-mt-[30px]">
            <WhatsNewSection
              meetings={meetings.data}
              placeLabel={place.name}
              title="Latest meetings"
              moreHref={townPath(id, 'meetings')}
            />
          </div>
        </div>
      )}
      <NextEvents data={events.data} place={place} />
      <MoneyBanner place={place} />
      <SectionTeasers place={place} />
      <DataStories place={place} />
      <TownFollow place={place} kind={(list.data?.editions.length ?? 0) > 0 ? 'weekly' : 'follow'} />
    </div>
  )
}
