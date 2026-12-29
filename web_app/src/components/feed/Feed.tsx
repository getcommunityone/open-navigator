// The home feed: pills, then one column of meeting cards. "For you" lists the followed topics and places when the reader
// follows any; otherwise the country, or the place the address names.
import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { keepPreviousData, useQueries, useQuery } from '@tanstack/react-query'
import { fetchMeetings } from '../../api/meetings'
import { fetchTopicMeetings } from '../../api/topics'
import { recentMeetingsParams, type MeetingHighlightsData } from '../../hooks/useMeetingHighlights'
import { feedScopeLabel, feedView, feedViewHref, mergeFeed, type FeedScope, type FeedView } from '../../utils/feed'
import { lensRuleLine } from '../../utils/lensRule'
import { widenedNote } from '../../utils/homeWindow'
import { PLAIN_NAMES } from '../../utils/plainNames'
import { tracer } from '../../instrumentation'
import PanelSkeleton from '../loading/PanelSkeleton'
import { WhenSelector } from '../place/MeetingHighlights'
import type { ApiCard } from '../StoryLenses'
import FeedPostCard from './FeedPostCard'
import { useEntryState } from '../../hooks/useEntryState'
import { useReaderFollows } from './useReaderFollows'
import { lensPost, meetingPost, topicPost, type FeedPost } from './posts'

const PAGE = 10
/** The name "Show more" keeps its count under for the history entry, so Back finds the same cards (#5496). */
export const FEED_SHOWN = 'feed-shown'
/** The most either list endpoint gives in one page (`/topics/{id}/meetings`). */
const MOST = 60

const chip = (on: boolean) =>
  `inline-flex min-h-[44px] items-center rounded-full border px-4 text-[15px] font-semibold ${on ? 'border-[#0f766e] bg-[#0f766e] text-white' : 'border-stone-400 bg-white text-stone-900'}`

const PILLS: { id: FeedView; label: string }[] = [
  { id: 'foryou', label: 'For you' },
  { id: 'latest', label: PLAIN_NAMES.latest },
  { id: 'contested', label: PLAIN_NAMES.disputed },
  { id: 'flags', label: PLAIN_NAMES.closerLook },
]

function Cards({ posts }: { posts: FeedPost[] }) {
  // The reader's follows are the page's own list (one cached request), so a card's Follow asks the server nothing.
  const { follows } = useReaderFollows()
  const followed = useMemo(() => new Set(follows.filter((f) => f.target_type === 'place').map((f) => f.target_id)), [follows])
  return (
    <ul className="flex list-none flex-col gap-4 p-0" data-testid="feed-cards">
      {posts.map((post) => (
        <li key={post.key}>
          <FeedPostCard post={post} followed={followed} />
        </li>
      ))}
    </ul>
  )
}

const Note = ({ children, role }: { children: React.ReactNode; role?: string }) => (
  <p role={role} className="rounded-2xl border border-stone-200 bg-white px-4 py-6 text-center text-stone-600">
    {children}
  </p>
)

function More({ shown, limit, onMore }: { shown: number; limit: number; onMore: () => void }) {
  if (shown < limit || limit >= MOST) return null
  return (
    <button
      type="button"
      onClick={() => {
        tracer.startSpan('feed.more', { attributes: { 'feed.limit': limit + PAGE } }).end()
        onMore()
      }}
      className="mt-4 min-h-[44px] w-full rounded-full border border-stone-300 bg-white font-semibold text-teal-800"
    >
      Show more
    </button>
  )
}

function FollowingFeed({ scope }: { scope: Extract<FeedScope, { mode: 'following' }> }) {
  const [limit, setLimit] = useEntryState<number>(FEED_SHOWN, PAGE)
  const results = useQueries({
    queries: scope.sources.map((s) => ({
      queryKey: s.kind === 'topic' ? ['feed', 'topic', s.topicId, limit] : ['feed', 'place', s.jurisdictionId, limit],
      queryFn: async (): Promise<FeedPost[]> => {
        if (s.kind === 'topic') {
          const data = await fetchTopicMeetings(s.topicId, { limit })
          return data.items.flatMap((m) => topicPost(m, s.name) ?? [])
        }
        const data = await fetchMeetings({ jurisdictionId: s.jurisdictionId, sort: 'recent', limit })
        return data.items.map(meetingPost)
      },
      placeholderData: keepPreviousData,
      staleTime: 5 * 60_000,
      retry: 1,
    })),
  })
  if (results.some((r) => r.isPending)) return <PanelSkeleton what="your feed" minHeight={420} />
  const failed = scope.sources.filter((_, i) => results[i].isError).map((s) => s.name)
  const items = mergeFeed(results.map((r) => r.data ?? []), limit)
  return (
    <>
      {failed.length > 0 && <Note role="alert">Meetings for {failed.join(', ')} could not be loaded right now.</Note>}
      {items.length > 0 ? (
        <Cards posts={items} />
      ) : failed.length === 0 ? (
        <Note>
          No recorded meetings for what you follow yet. <Link to="/?feed=latest" className="font-semibold text-teal-800 underline">See the latest meetings</Link>
        </Note>
      ) : null}
      <More shown={items.length} limit={limit} onMore={() => setLimit((n) => Math.min(n + PAGE, MOST))} />
    </>
  )
}

/** "For you" with nothing followed, and "Latest meetings". */
function MeetingsFeed({ scope, view }: { scope: Extract<FeedScope, { mode: 'all' }>; view: 'foryou' | 'latest' }) {
  const [limit, setLimit] = useEntryState<number>(FEED_SHOWN, PAGE)
  const national = !scope.place
  // Nationally "For you" is the analysed meetings with decisions (#5343); "Latest meetings" is simply the newest.
  const params = recentMeetingsParams({ national, stateCode: scope.place?.stateCode, city: scope.place?.city ?? undefined })
  const sort = view === 'latest' ? 'recent' : params.sort
  const q = useQuery({
    queryKey: ['feed', 'all', sort, scope.place?.stateCode ?? null, scope.place?.city ?? null, limit],
    queryFn: () => fetchMeetings({ ...params, sort, limit }).then((r) => r.items),
    placeholderData: keepPreviousData,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const posts = (q.data ?? []).map(meetingPost)
  if (q.isPending) return <PanelSkeleton what="the latest meetings" minHeight={420} />
  if (q.isError) return <Note role="alert">The latest meetings could not be loaded right now.</Note>
  if (posts.length === 0) {
    return <Note>{national ? 'No meetings are on file yet.' : `No recorded meetings for ${feedScopeLabel(scope)} yet.`}</Note>
  }
  return (
    <>
      <Cards posts={posts} />
      <More shown={posts.length} limit={limit} onMore={() => setLimit((n) => Math.min(n + PAGE, MOST))} />
    </>
  )
}

function LensFeed({ id, scope, highlights }: { id: 'contested' | 'flags'; scope: FeedScope; highlights: MeetingHighlightsData }) {
  const lens = highlights.lensById[id]
  const cards = (lens && !lens.placeholder ? lens.cards : []) as ApiCard[]
  const note = widenedNote(highlights.lensesData?.widenedFrom ?? '', highlights.lensesData?.window, Boolean(highlights.lensesData?.widenedFrom))
  const label = PILLS.find((p) => p.id === id)!.label
  if (highlights.lensesPending) return <PanelSkeleton what={`the ${label} cards`} minHeight={420} />
  if (highlights.lensesError) return <Note role="alert">{label} could not be loaded right now.</Note>
  return (
    <>
      <WhenSelector data={highlights} />
      {id === 'flags' && (
        <p className="my-2 text-sm font-semibold text-violet-800">A difference between the minutes and our AI summary, not a finding about anyone.</p>
      )}
      {cards.length === 0 ? (
        <Note>No {label.toLowerCase()} activity in {feedScopeLabel(scope)} in this time window.</Note>
      ) : (
        <>
          <p className="my-2 text-sm text-stone-600" data-testid="window-note">{lensRuleLine(id, note)}</p>
          <Cards posts={cards.map(lensPost)} />
        </>
      )}
    </>
  )
}

export default function Feed({ scope, params, highlights }: {
  scope: FeedScope
  params: URLSearchParams
  highlights: MeetingHighlightsData
}) {
  const view = feedView(params)
  const label = feedScopeLabel(scope)
  const following = scope.mode === 'following'
  const what = following ? 'Following' : view === 'foryou' && !scope.place ? 'Meetings with decisions' : PILLS.find((p) => p.id === view)!.label
  return (
    <section aria-labelledby="feed-h" data-testid="feed">
      <nav aria-label="Feed filter" className="mb-3 flex flex-wrap items-center gap-2">
        {PILLS.map((p) => (
          <Link
            key={p.id}
            to={feedViewHref(params, p.id)}
            className={chip(view === p.id)}
            aria-current={view === p.id ? 'true' : undefined}
            onClick={() => tracer.startSpan('feed.filter', { attributes: { 'feed.view': p.id } }).end()}
          >
            {p.label}
          </Link>
        ))}
      </nav>
      <h2 id="feed-h" className="mb-3 text-sm font-semibold text-stone-600" data-testid="feed-scope">
        {what === 'For you' ? PLAIN_NAMES.latest : what} · {label}
      </h2>
      {scope.mode === 'all' && scope.place && (
        <Link to={view === 'foryou' ? '/?scope=national' : `/?scope=national&feed=${view}`} className="mb-3 inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline">
          Show all of the U.S.
        </Link>
      )}
      {scope.mode === 'following' ? (
        <FollowingFeed key={label} scope={scope} />
      ) : view === 'contested' || view === 'flags' ? (
        <LensFeed id={view} scope={scope} highlights={highlights} />
      ) : (
        <MeetingsFeed key={`${view}|${label}`} scope={scope} view={view} />
      )}
    </section>
  )
}
