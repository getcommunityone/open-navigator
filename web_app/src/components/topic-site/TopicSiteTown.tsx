import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchPlace, type PlaceIdentity } from '../../api/places'
import { fetchTopicPlaceMeetings } from '../../api/topics'
import { TopicMomentsBody } from '../../pages/town/TownTopicMoments'
import { sectionOfScreen, type TopicSite } from '../../topicSites/topicSites'
import { HOUSE_STYLE } from '../../utils/houseTheme'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { townPath } from '../../utils/townPaths'
import { ownRows } from '../../utils/townTopicMoments'
import PlaceGovernance from '../bodies/PlaceGovernance'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import UpcomingPanel from '../stance/UpcomingPanel'

const LINK = 'font-semibold text-teal-800 underline underline-offset-2'

export function useSitePlace(stateCode: string | null | undefined, city: string | null | undefined) {
  return useQuery({
    queryKey: ['topic-site', 'place', stateCode ?? '', city ?? ''],
    queryFn: () => fetchPlace({ state: stateCode!, city: city! }),
    enabled: Boolean(stateCode && city),
    staleTime: 30 * 60_000,
    retry: 1,
  })
}

export function PickTown({ why, onAskPlace }: { why: string; onAskPlace: () => void }) {
  return (
    <div className="mt-8" data-testid="topic-site-pick-town">
      <p className="text-base text-gray-700">{why}</p>
      <button type="button" onClick={onAskPlace} className="mt-3 min-h-[44px] rounded-lg bg-[#0f766e] px-4 py-2 text-sm font-semibold text-white hover:bg-[#115e59]">
        Choose your town
      </button>
    </div>
  )
}

interface Props {
  site: TopicSite
  stateCode: string | null | undefined
  city: string | null | undefined
  onAskPlace: () => void
}

/** What this town's own meetings said on the topic, or a plain line that we hold none. */
function TownSaid({ site, place }: { site: TopicSite; place: PlaceIdentity }) {
  const topic = { topicId: String(site.topicId), slug: site.slug, label: site.name, words: site.words }
  const q = useQuery({
    // The key and the request TownTopicMoments uses, so the town's front page and this page share one answer.
    queryKey: ['town', 'topic-moments', topic.topicId, place.jurisdiction_id, 'with-docs'],
    queryFn: () => fetchTopicPlaceMeetings(topic.topicId, place.state_code ?? '', [place.jurisdiction_id], 10, true),
    enabled: place.state_code?.length === 2,
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const what = `the ${site.subject} meetings`
  if (q.isError || q.data?.available === false) return <LoadError what={what} onRetry={() => void q.refetch()} />
  if (!q.data) return <PanelSkeleton what={what} minHeight={240} />
  if (ownRows(q.data, place.jurisdiction_id).length === 0) {
    return (
      <p className="mt-8 text-base text-gray-700" data-testid="topic-site-town-none">
        We hold no meeting of {place.name}’s own government where {site.subject} came up. It may have come up in a meeting we haven’t read.
      </p>
    )
  }
  return <TopicMomentsBody data={q.data} place={place} topic={topic} />
}

/** The town page of a topic site (#5254): what the town's own meetings said, what is coming up there, and the ways on. */
export function TopicSiteTown({ site, stateCode, city, onAskPlace }: Props) {
  const q = useSitePlace(stateCode, city)
  if (!stateCode || !city) return <PickTown why={`Choose a town to see what its own meetings said about ${site.subject}.`} onAskPlace={onAskPlace} />
  if (q.isError) return <LoadError what={city} onRetry={() => void q.refetch()} />
  if (q.isPending) return <PanelSkeleton what={city} minHeight={240} />
  const place = q.data
  if (!place) return <PickTown why={`We have no page for ${city}. Try another town.`} onAskPlace={onAskPlace} />
  const label = `${place.name}, ${STATE_CODE_TO_NAME[stateCode] ?? stateCode}`
  // The page of the menu that lists what is coming up, else the story's own screen.
  const calendar = sectionOfScreen(site, 'upcoming')
  const decisions = new URLSearchParams({ types: 'decisions', topic_id: String(site.topicId), sort: 'date_desc', state: stateCode, city })
  return (
    <div data-testid="topic-site-town">
      <TownSaid site={site} place={place} />
      <div className="folio topic-site-after stance-game stance-story topic-site-panels" data-mode="stacked" style={HOUSE_STYLE}>
        <UpcomingPanel topic={site.slug} stateCode={stateCode} city={city} scopeLabel={label} subject={site.subject} basePath={`/stories/${site.slug}`} widerQuery={calendar ? `section=${calendar.id}` : 'screen=upcoming'} />
      </div>
      <p className="mt-6 flex flex-wrap gap-x-6 gap-y-2">
        <Link to={`/search?${decisions}`} className={LINK}>Search {place.name}’s decisions on {site.subject}</Link>
        <Link to={townPath(place.jurisdiction_id)} className={LINK}>Everything on {place.name}</Link>
      </p>
    </div>
  )
}

/** Who decides (#5254): the town's own bodies and members, the ones its town page shows; without a town, how to find out. */
export function TopicSiteWhoDecides({ site, stateCode, city, onAskPlace }: Props) {
  const q = useSitePlace(stateCode, city)
  const lookUp = (
    <p className="mt-6">
      <Link to="/who-governs" className={LINK}>Not sure which government covers your home? Look it up by ZIP code</Link>
    </p>
  )
  if (!stateCode || !city) {
    return (
      <>
        <PickTown why="Choose a town to see its council, its boards and who sits on them." onAskPlace={onAskPlace} />
        {lookUp}
      </>
    )
  }
  if (q.isError) return <LoadError what={city} onRetry={() => void q.refetch()} />
  if (q.isPending) return <PanelSkeleton what={city} minHeight={240} />
  if (!q.data) return <PickTown why={`We have no page for ${city}. Try another town.`} onAskPlace={onAskPlace} />
  return (
    <div className="mt-8" data-testid="topic-site-who-decides">
      <p className="mb-4 text-base text-gray-700">
        These bodies make {q.data.name}’s decisions. We list every one on file, because our records don’t say which of them handles {site.subject}.
      </p>
      <PlaceGovernance jurisdictionId={q.data.jurisdiction_id} />
      {lookUp}
    </div>
  )
}
