// The home feed (#5532): two tabs, then one column of meeting cards. "My town" lists the reader's own towns and what they
// follow, newest first; "National" has four filters. A place in the address (`?state=&city=`) is on neither tab.
import { Fragment, useEffect, useMemo, useRef } from 'react'
import { Link } from 'react-router-dom'
import { keepPreviousData, useQueries, useQuery } from '@tanstack/react-query'
import { fetchMeetings } from '../../api/meetings'
import { fetchTopicMeetings } from '../../api/topics'
import { recentMeetingsParams, type MeetingHighlightsData } from '../../hooks/useMeetingHighlights'
import { feedScopeLabel, feedTab, feedView, feedViewHref, mergeFeed, shownView, type FeedScope, type FeedView } from '../../utils/feed'
import { lensRuleLine } from '../../utils/lensRule'
import { widenedNote } from '../../utils/homeWindow'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import { PLAIN_NAMES } from '../../utils/plainNames'
import { tracer } from '../../instrumentation'
import PanelSkeleton from '../loading/PanelSkeleton'
import { WhenSelector } from '../place/MeetingHighlights'
import ReelsStrip from '../reels/ReelsStrip'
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
  `inline-flex min-h-[44px] shrink-0 items-center whitespace-nowrap rounded-full border px-4 text-[15px] font-semibold ${on ? 'border-[#0f766e] bg-[#0f766e] text-white' : 'border-stone-400 bg-white text-stone-900'}`

/**
 * The row of filters (#5500). Below 640 px it is one line that scrolls sideways inside itself, so the first card starts
 * sooner; from 640 px the buttons wrap as before. The padding keeps a button's focus ring inside the scrolling box,
 * which would cut it off, and the margin takes the same room back.
 */
export const FILTER_ROW =
  '-mx-1 -mt-1 mb-2 flex items-center gap-2 overflow-x-auto overscroll-x-contain p-1 [scrollbar-width:none] min-[640px]:flex-wrap min-[640px]:overflow-visible'

interface Edges { left: number; right: number }

/**
 * Where to scroll the row so the chosen filter is in view, with a little room before it and never past the start. Null
 * when the whole button is already in view: the row then stays where the reader left it. The room before it shrinks
 * when the button would not fit with it, and a button wider than the row starts at the row's start. Pure.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function filterScrollLeft(chip: Edges, row: Edges & { scrollLeft: number }, pad = 16): number | null {
  if (chip.left >= row.left && chip.right <= row.right) return null
  const spare = row.right - row.left - (chip.right - chip.left)
  const lead = Math.max(0, Math.min(pad, spare))
  return Math.max(0, Math.round(chip.left - row.left + row.scrollLeft - lead))
}

/** What `showChosenFilter` needs of the row: the real `<nav>`, or a stand-in in a test. */
export interface FilterRowBox {
  scrollWidth: number
  clientWidth: number
  scrollLeft: number
  getBoundingClientRect(): Edges
  querySelector(selector: string): { getBoundingClientRect(): Edges } | null
}

/**
 * Bring the chosen filter into view when the row's edge cuts it off (the last one, opened by its link). Only the row
 * moves: never the page, and never the focus. A row that shows every button is left alone.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function showChosenFilter(row: FilterRowBox | null): void {
  const on = row?.querySelector('[aria-current="true"]')
  if (!row || !on || row.scrollWidth <= row.clientWidth) return
  const box = row.getBoundingClientRect()
  const to = filterScrollLeft(on.getBoundingClientRect(), { left: box.left, right: box.right, scrollLeft: row.scrollLeft })
  if (to != null) row.scrollLeft = to
}

/** National's filters. The first is what the page opens on for a reader with no town (#5343). */
const PILLS: { id: Exclude<FeedView, 'foryou'>; label: string }[] = [
  { id: 'decided', label: 'Meetings with decisions' },
  { id: 'latest', label: PLAIN_NAMES.latest },
  { id: 'contested', label: PLAIN_NAMES.disputed },
  { id: 'flags', label: PLAIN_NAMES.closerLook },
]

const tab = (on: boolean) =>
  `inline-flex min-h-[44px] items-center justify-center rounded-full px-3 text-[15px] font-bold no-underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700 ${on ? 'bg-[#115e59] text-white' : 'text-stone-900 hover:bg-white'}`

/** The reader's own tab: its words, the same as on Reels, and whether it has a list to open (or is still finding out). */
export interface OwnTab {
  label: string
  list: boolean
}

/** Whose meetings: the reader's own, or everyone's. With no town yet, the first one opens the town picker. */
function Tabs({ at, own }: { at: 'mine' | 'national' | null; own: OwnTab }) {
  const press = (id: string) => () => tracer.startSpan('feed.tab', { attributes: { 'feed.tab': id } }).end()
  return (
    <nav aria-label="Whose meetings" data-testid="feed-tabs" className="mb-3 grid grid-cols-2 gap-1 rounded-full bg-[#f0efea] p-1">
      {own.list ? (
        <Link to="/" className={tab(at === 'mine')} aria-current={at === 'mine' ? 'true' : undefined} onClick={press('mine')}>{own.label}</Link>
      ) : (
        <button type="button" className={`${tab(false)} border-0 bg-transparent`} onClick={() => { press('pick')(); window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT)) }}>{own.label}</button>
      )}
      <Link to="/?feed=decided" className={tab(at === 'national')} aria-current={at === 'national' ? 'true' : undefined} onClick={press('national')}>National</Link>
    </nav>
  )
}

/** The Reels strip comes after this many cards, or after the last of fewer. */
const STRIP_AFTER = 3

function Cards({ posts }: { posts: FeedPost[] }) {
  // The reader's follows are the page's own list (one cached request), so a card's Follow asks the server nothing.
  const { follows } = useReaderFollows()
  const followed = useMemo(() => new Set(follows.filter((f) => f.target_type === 'place').map((f) => f.target_id)), [follows])
  return (
    <ul className="flex list-none flex-col gap-4 p-0" data-testid="feed-cards">
      {posts.map((post, i) => (
        <Fragment key={post.key}>
          <li>
            <FeedPostCard post={post} followed={followed} />
          </li>
          {i === Math.min(STRIP_AFTER, posts.length) - 1 && <li className="empty:hidden" data-testid="feed-reels"><ReelsStrip /></li>}
        </Fragment>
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
          No recorded meetings here yet. <Link to="/?feed=latest" className="font-semibold text-teal-800 underline">See the latest meetings in the U.S.</Link>
        </Note>
      ) : null}
      <More shown={items.length} limit={limit} onMore={() => setLimit((n) => Math.min(n + PAGE, MOST))} />
    </>
  )
}

/** "Meetings with decisions" and "Latest meetings". */
function MeetingsFeed({ scope, view }: { scope: Extract<FeedScope, { mode: 'all' }>; view: 'decided' | 'latest' }) {
  const [limit, setLimit] = useEntryState<number>(FEED_SHOWN, PAGE)
  const national = !scope.place
  // Nationally the first filter is the analysed meetings with decisions (#5343); "Latest meetings" is simply the newest.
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

const NO_TOWN: OwnTab = { label: 'My town', list: false }

export default function Feed({ scope, params, highlights, own = NO_TOWN, notice = null }: {
  scope: FeedScope
  params: URLSearchParams
  highlights: MeetingHighlightsData
  own?: OwnTab
  /** Why a reader with a town sees the whole country (`nationalInstead`). */
  notice?: string | null
}) {
  const at = feedTab(scope)
  const { signedIn } = useReaderFollows()
  const view = shownView(feedView(params), scope)
  const label = feedScopeLabel(scope)
  const what = view === 'foryou' ? 'Newest meetings' : PILLS.find((p) => p.id === view)!.label
  // A place's list has no "with decisions" filter of its own.
  const filtersShown = scope.mode === 'all' && scope.place ? PILLS.filter((p) => p.id !== 'decided') : PILLS
  const filters = useRef<HTMLElement>(null)
  // On a phone the chosen filter can be past the edge of the row (the last one, opened by its link): bring it into view.
  useEffect(() => showChosenFilter(filters.current), [view])
  return (
    <section aria-labelledby="feed-h" data-testid="feed">
      <Tabs at={at} own={own} />
      {notice && <p role="status" className="mb-3 rounded-2xl border border-stone-200 bg-white px-4 py-3 text-sm text-stone-700" data-testid="feed-notice">{notice}</p>}
      {at !== 'mine' && <nav ref={filters} aria-label="Feed filter" className={FILTER_ROW}>
        {filtersShown.map((p) => (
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
      </nav>}
      <div className="mb-2 flex flex-wrap items-center justify-between gap-x-3">
        <h2 id="feed-h" className="m-0 py-1 text-sm font-semibold text-stone-600" data-testid="feed-scope">
          {what} · {label}
        </h2>
        {/* Signed out on a phone, Home's header has no town button (#5532). */}
        {at === 'mine' && !signedIn && (
          <button type="button" className="min-[768px]:hidden min-h-[44px] border-0 bg-transparent p-0 text-sm font-semibold text-teal-800 underline" onClick={() => window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT))}>
            Change town
          </button>
        )}
      </div>
      {scope.mode === 'all' && scope.place && (
        <Link to={`/?scope=national&feed=${view}`} className="mb-3 inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline">
          Show all of the U.S.
        </Link>
      )}
      {scope.mode === 'following' ? (
        <FollowingFeed key={label} scope={scope} />
      ) : view === 'contested' || view === 'flags' ? (
        <LensFeed id={view} scope={scope} highlights={highlights} />
      ) : (
        <MeetingsFeed key={`${view}|${label}`} scope={scope} view={view === 'latest' ? 'latest' : 'decided'} />
      )}
    </section>
  )
}
