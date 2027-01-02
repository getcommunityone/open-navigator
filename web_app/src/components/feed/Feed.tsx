// The home feed (#5532, #5566): a row of topic buttons, then one column of decision cards. A reader with a town sees their own
// towns' decisions and the topics they follow there, newest first, and no tabs (#5637): everyone's decisions are one link at
// the end of the list, read "Everywhere", and have a way back. A reader with no town has the "My town" and "National" tabs. A
// place in the address (`?state=&city=`) is on neither. Signed in, a reader with a town has "My block" beside it (#5624). Every filter is in the address, and the heading names the one in effect.
import { Fragment, useMemo, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { HOW_WE_USE_AI_URL } from '../../utils/docsLinks'
import { keepPreviousData, useQueries, useQuery } from '@tanstack/react-query'
import { fetchDecisionTopics, fetchMeetings, type DecisionTopic, type MeetingListParams } from '../../api/meetings'
import { fetchTopicMeetings } from '../../api/topics'
import { useMeetingHighlights } from '../../hooks/useMeetingHighlights'
import {
  BLOCK_HREF, isBlock, feedHref, feedScopeLabel, feedTab, feedTopic, feedView, feedWhat, mergeFeed, NATIONAL_HREF, placeSources, shownView, SPLIT_VOTES, topicSources, TOWN_PARAM, TOWNS_HREF, townParts,
  type FeedPlace, type FeedScope, type FeedSource, type FeedView, type PlaceSource, type Talking, type TopicSource,
} from '../../utils/feed'
import { lensRuleLine } from '../../utils/lensRule'
import { widenedNote } from '../../utils/homeWindow'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import { PLAIN_NAMES } from '../../utils/plainNames'
import { townPath } from '../../utils/townPaths'
import { tracer } from '../../instrumentation'
import HomeTalking from '../home/HomeTalking'
import PanelSkeleton from '../loading/PanelSkeleton'
import { WhenSelector } from '../place/MeetingHighlights'
import ReelsStrip from '../reels/ReelsStrip'
import type { ApiCard } from '../StoryLenses'
import BlockFeed from './BlockFeed'
import BlockPrompt from './BlockPrompt'
import FeedPostCard from './FeedPostCard'
import { useEntryState } from '../../hooks/useEntryState'
import { useReaderFollows } from './useReaderFollows'
import { lensPost, meetingPost, ownPost, topicPost, type FeedPost } from './posts'

/** Six decisions, then "Show more": the quotes and tiles after them stay within reach. */
const PAGE = 6
/** The name "Show more" keeps its count under for the history entry, so Back finds the same cards (#5496). */
export const FEED_SHOWN = 'feed-shown'
/** The most either list endpoint gives in one page (`/topics/{id}/meetings`). */
const MOST = 60
const MINUTES_5 = 5 * 60_000
const HOUR = 60 * 60_000

const chip = (on: boolean) =>
  `inline-flex min-h-[44px] shrink-0 items-center whitespace-nowrap rounded-full border px-4 text-[15px] font-semibold ${on ? 'border-[#0f766e] bg-[#0f766e] text-white' : 'border-stone-400 bg-white text-stone-900 hover:bg-teal-50'}`

/**
 * The row of towns. Below 640 px it is one line that scrolls sideways inside itself, so the first card starts sooner; from
 * 640 px the buttons wrap. The padding keeps a button's focus ring inside the scrolling box, which would cut it off, and
 * the margin takes the same room back.
 */
const TOWN_ROW =
  '-mx-1 -mt-1 mb-2 flex items-center gap-2 overflow-x-auto overscroll-x-contain p-1 [scrollbar-width:none] min-[640px]:flex-wrap min-[640px]:overflow-visible'

const tab = (on: boolean) =>
  `inline-flex min-h-[44px] items-center justify-center rounded-full px-3 text-[15px] font-bold no-underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700 ${on ? 'bg-[#115e59] text-white' : 'text-stone-900 hover:bg-white'}`

/** The reader's own tab: its words, the same as on Reels, and whether it has a list to open (or is still finding out). */
export interface OwnTab {
  label: string
  list: boolean
  /** The reader's town ("Mobile"), or "my towns" with two or more. With one there are no tabs (#5637). */
  town?: string | null
  /** My block stands beside it: the reader is signed in, or their sign-in is still being read (#6101). */
  block?: boolean
}

const pressed = (name: string, attributes: Record<string, string | number>) => tracer.startSpan(name, { attributes }).end()

/** Whose meetings: the reader's own, or everyone's. With no town yet, the first one opens the town picker. */
function Tabs({ at, own }: { at: 'mine' | 'national' | null; own: OwnTab }) {
  const press = (id: string) => () => pressed('feed.tab', { 'feed.tab': id })
  return (
    <nav aria-label="Whose meetings" data-testid="feed-tabs" className="mb-3 grid grid-cols-2 gap-1 rounded-full bg-[#f0efea] p-1">
      {own.list ? (
        <Link to="/" className={tab(at === 'mine')} aria-current={at === 'mine' ? 'true' : undefined} onClick={press('mine')}>{own.label}</Link>
      ) : (
        <button type="button" className={`${tab(false)} border-0 bg-transparent`} onClick={() => { press('pick')(); window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT)) }}>{own.label}</button>
      )}
      <Link to={NATIONAL_HREF} className={tab(at === 'national')} aria-current={at === 'national' ? 'true' : undefined} onClick={press('national')}>National</Link>
    </nav>
  )
}

/** A signed-in reader's two lists: what is decided close to home, and in their town (#5624). Signed out there is the town's alone, so no tabs (#6101). There is no National (#5637). */
function OwnTabs({ block, town }: { block: boolean; town: string }) {
  const press = (id: string) => () => pressed('feed.tab', { 'feed.tab': id })
  return (
    <nav aria-label="Whose decisions" data-testid="feed-own-tabs" className="mb-3 grid grid-cols-2 gap-1 rounded-full bg-[#f0efea] p-1">
      <Link to={BLOCK_HREF} className={tab(block)} aria-current={block ? 'true' : undefined} onClick={press('block')}>My block</Link>
      <Link to={TOWNS_HREF} className={tab(!block)} aria-current={!block ? 'true' : undefined} onClick={press('mine')}>{town.charAt(0).toUpperCase() + town.slice(1)}</Link>
    </nav>
  )
}

/** In the tabs' place for a reader with a town who is looking at everyone's decisions, or another place's. */
function BackToMine({ town }: { town: string }) {
  return (
    <p className="m-0 mb-2">
      <Link to={TOWNS_HREF} data-testid="feed-back" className="inline-flex min-h-[44px] items-center text-[15px] font-bold text-teal-800 underline underline-offset-4" onClick={() => pressed('feed.tab', { 'feed.tab': 'mine' })}>
        <span aria-hidden="true">←&nbsp;</span>Back to {town}
      </Link>
    </p>
  )
}

const townOnly = (name: string) => townParts(name)?.city ?? name

/** With two towns or more, a button for each, to see one town's meetings alone. */
function TownButtons({ towns, params }: { towns: readonly PlaceSource[]; params: URLSearchParams }) {
  const at = towns.find((t) => t.jurisdictionId === params.get(TOWN_PARAM))?.jurisdictionId ?? null
  const one = (id: string | null, name: string) => (
    <Link key={id ?? 'all'} to={feedHref(params, { town: id })} className={chip(at === id)} aria-current={at === id ? 'true' : undefined} onClick={() => pressed('feed.town', { 'feed.town': id ?? 'all' })}>
      {name}
    </Link>
  )
  return (
    <nav aria-label="Which of my towns" className={TOWN_ROW} data-testid="feed-towns">
      {one(null, 'All my towns')}
      {towns.map((t) => one(t.jurisdictionId, t.name))}
    </nav>
  )
}

/** How many topic buttons a computer shows before "More topics": as many as fit one row (#5798). */
const TOP_TOPICS = 3
/** How many buttons a phone shows before it: All. Split votes is under it (owner, #5960). */
const PHONE_TOPICS = 1

interface TopicButton {
  id: string
  label: string
  to: { view: FeedView } | { topic: string }
}

/** The buttons over the cards, in one order: every decision, split votes, the topics, then (National) the other lists. */
// eslint-disable-next-line react-refresh/only-export-components
export function topicButtons(topics: readonly DecisionTopic[], scope: FeedScope, followsTopics: boolean): { first: TopicButton[]; rest: TopicButton[] } {
  const all: TopicButton[] = [
    { id: 'decided', label: 'All', to: { view: 'decided' } },
    { id: 'split', label: SPLIT_VOTES, to: { view: 'split' } },
    ...topics.map((t) => ({ id: t.slug, label: t.label, to: { topic: t.slug } })),
  ]
  const other: TopicButton[] = scope.mode === 'following' ? [] : [
    ...(followsTopics && !scope.place ? [{ id: 'followed', label: 'Topics you follow', to: { view: 'followed' as const } }] : []),
    { id: 'latest', label: PLAIN_NAMES.latest, to: { view: 'latest' as const } },
    { id: 'flags', label: PLAIN_NAMES.closerLook, to: { view: 'flags' as const } },
  ]
  return { first: all.slice(0, 2 + TOP_TOPICS), rest: [...all.slice(2 + TOP_TOPICS), ...other] }
}

/**
 * The topics over the cards. A phone shows All and the one picked, each whole (#5960), and a computer Split votes and three
 * topics more; the button opens the rest (#5863). Until then a phone's row ran off the screen, cut through a word.
 */
function TopicRow({ buttons: { first, rest }, chosen, params }: { buttons: ReturnType<typeof topicButtons>; chosen: string; params: URLSearchParams }) {
  const [open, setOpen] = useState(false)
  const one = (b: TopicButton, tucked = '') => (
    <Link
      key={b.id}
      to={feedHref(params, b.to)}
      className={`${chip(chosen === b.id)}${open || chosen === b.id ? '' : tucked}`}
      aria-current={chosen === b.id ? 'true' : undefined}
      onClick={() => pressed('feed.filter', { 'feed.view': b.id })}
    >
      {b.label}
    </Link>
  )
  return (
    <nav aria-label="Topics" data-testid="feed-topics" className="mb-2 flex flex-wrap items-center gap-2">
      {first.map((b, i) => one(b, i < PHONE_TOPICS ? '' : ' max-[639px]:hidden'))}
      {rest.map((b) => one(b, ' hidden'))}
      {first.length + rest.length > PHONE_TOPICS && (
        <button type="button" className={`inline-flex min-h-[44px] shrink-0 items-center border-0 bg-transparent px-2 text-[15px] font-semibold text-teal-800 underline ${rest.length ? '' : 'min-[640px]:hidden'}`} aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? 'Fewer topics' : 'More topics'}
        </button>
      )}
    </nav>
  )
}

/**
 * The topics with a decision on record in this scope, and the whole short list, which names the topic in the address even
 * when the place has none. Both are in the list's own order: it is no ranking.
 */
function useTopics(scope: FeedScope, enabled = true): { here: DecisionTopic[]; all: DecisionTopic[] } {
  const all = useQuery({ queryKey: ['decision-topics', 'national'], queryFn: () => fetchDecisionTopics(), enabled, staleTime: HOUR, retry: 1 }).data ?? []
  const asks = scope.mode === 'following'
    ? placeSources(scope.sources).map((p) => ({ jurisdictionId: p.jurisdictionId }))
    : scope.place ? [{ state: scope.place.stateCode, city: scope.place.city ?? undefined }] : []
  const answers = useQueries({ queries: asks.map((ask) => ({ queryKey: ['decision-topics', ask], queryFn: () => fetchDecisionTopics(ask), enabled, staleTime: HOUR, retry: 1 })) })
  if (!enabled || asks.length === 0) return { here: all, all }
  const have = new Set(answers.flatMap((a) => a.data ?? []).map((t) => t.slug))
  return { here: all.filter((t) => have.has(t.slug)), all }
}

/** The Reels strip comes after this many cards, or after the last of fewer. On a phone it follows the first. */
const STRIP_AFTER = 3
const TALKING_AFTER = 2
const NATIONAL_TALK: Talking = { state: null, townId: null }

/** What stands between the decisions, whichever list is on screen. */
export interface Between {
  /** On a phone: the cards that stand beside the feed on a computer and matter most, under the first decision and the second. */
  afterFirst?: ReactNode
  afterSecond?: ReactNode
  /** Whose speakers "What people are talking about" counts (`talkingAbout`): the whole country's when left out, no card when null. */
  talking?: Talking | null
}

function Cards({ posts, between: { afterFirst, afterSecond, talking = NATIONAL_TALK } }: { posts: FeedPost[]; between: Between }) {
  // The reader's follows are the page's own list (one cached request), so a card's Follow asks the server nothing.
  const { follows } = useReaderFollows()
  const followed = useMemo(() => new Set(follows.filter((f) => f.target_type === 'place').map((f) => f.target_id)), [follows])
  const last = (after: number) => Math.min(after, posts.length) - 1
  return (
    <ul className="flex list-none flex-col gap-4 p-0" data-testid="feed-cards">
      {posts.map((post, i) => (
        <Fragment key={post.key}>
          <li>
            <FeedPostCard post={post} followed={followed} />
          </li>
          {i === 0 && afterFirst && <li className="flex flex-col gap-4">{afterFirst}</li>}
          {i === last(afterFirst ? 1 : STRIP_AFTER) && <li className="empty:hidden" data-testid="feed-reels"><ReelsStrip /></li>}
          {i === last(TALKING_AFTER) && afterSecond && <li className="empty:hidden">{afterSecond}</li>}
          {i === last(TALKING_AFTER) && talking && <li className="empty:hidden"><HomeTalking inFeed state={talking.state} townId={talking.townId} /></li>}
        </Fragment>
      ))}
    </ul>
  )
}

const Note = ({ children, role }: { children: ReactNode; role?: string }) => (
  <p role={role} className="m-0 rounded-2xl border border-stone-200 bg-white px-4 py-6 text-center text-stone-600">
    {children}
  </p>
)

/** One request the list is made of: its cache key, whose it is, and how it is read. */
interface Ask {
  key: readonly unknown[]
  name: string
  load: (limit: number) => Promise<FeedPost[]>
  /** The list is drawn without waiting for this one, whose cards join it when they arrive. */
  late?: boolean
}

/** Several requests as one list, newest first (one alone keeps its own order), with "Show more". */
function List({ asks, what, head = null, empty, instead, lead = null, between }: {
  asks: readonly Ask[]
  what: string
  /** The buttons and the heading over the cards, which say what the list holds. */
  head?: ReactNode
  /** What stands under them when nothing is on record. */
  empty?: ReactNode
  /** Another list, under its own heading, in place of this one when nothing is on record (#6009). */
  instead?: ReactNode
  lead?: ReactNode
  between: Between
}) {
  const [limit, setLimit] = useEntryState<number>(FEED_SHOWN, PAGE)
  const results = useQueries({
    queries: asks.map((a) => ({
      queryKey: ['feed', ...a.key, limit],
      queryFn: () => a.load(limit),
      placeholderData: keepPreviousData,
      staleTime: MINUTES_5,
      retry: 1,
    })),
  })
  const lists = results.map((r) => r.data ?? [])
  const posts = lists.length === 1 ? lists[0]! : mergeFeed(lists, limit)
  const coming = results.some((r) => r.isPending)
  if (coming && (posts.length === 0 || results.some((r, i) => r.isPending && !asks[i]!.late))) return <>{head}<PanelSkeleton what={what} minHeight={420} /></>
  const failed = [...new Set(asks.filter((_, i) => results[i]!.isError).map((a) => a.name))]
  const more = limit < MOST && (posts.length >= limit || lists.some((l) => l.length >= limit))
  if (instead && posts.length === 0 && failed.length === 0) return <>{instead}</>
  return (
    <>
      {head}
      {failed.length > 0 && <div className="mb-4"><Note role="alert">Meetings for {failed.join(', ')} could not be loaded right now.</Note></div>}
      {posts.length > 0 ? (
        <>
          {lead}
          <Cards posts={posts} between={between} />
        </>
      ) : failed.length === 0 ? empty : between.afterFirst && <div className="flex flex-col gap-4">{between.afterFirst}{between.afterSecond}</div>}
      {coming && <p role="status" className="m-0 mt-4 text-center text-sm text-stone-600">Adding meetings on the topics you follow…</p>}
      {posts.length > 0 && more && (
        <button
          type="button"
          onClick={() => {
            pressed('feed.more', { 'feed.limit': limit + PAGE })
            setLimit((n) => Math.min(n + PAGE, MOST))
          }}
          className="mt-4 min-h-[44px] w-full rounded-full border border-stone-300 bg-white font-semibold text-teal-800"
        >
          Show more
        </button>
      )}
    </>
  )
}

/** Which meetings a list holds, beside its place: a topic's, those with a split vote, or any with a decision. */
type Filter = Pick<MeetingListParams, 'topic' | 'split' | 'decided'>

const pickOf = (view: Exclude<FeedView, 'foryou'>, topic: string | null): Filter => (topic ? { topic } : view === 'split' ? { split: true } : { decided: true })

/** Why a town's card is in the reader's own list. Nothing when it is the list's one town: the heading names it (#5798). */
// eslint-disable-next-line react-refresh/only-export-components
export function whyTown(p: PlaceSource, count: number): string | null {
  const name = townOnly(p.name)
  if (count <= 1) return null
  return p.followed ? `Because you follow ${name}` : `Because ${name} is your town`
}

const townAsk = (p: PlaceSource, count: number, pick: Filter): Ask => ({
  key: ['place', p.jurisdictionId, pick],
  name: p.name,
  load: async (limit) => (await fetchMeetings({ jurisdictionId: p.jurisdictionId, sort: 'recent', limit, ...pick })).items.map((m) => ownPost(meetingPost(m), whyTown(p, count))),
})

/**
 * A followed topic's meetings: in the reader's towns, or, for a reader with no town, across the country. A topic's search
 * can take seconds (#5566), so the towns' own decisions never wait for it.
 */
const topicAsk = (t: TopicSource, town: { city: string; stateCode: string } | null): Ask => ({
  key: ['topic', t.topicId, town],
  name: t.name,
  late: town !== null,
  load: async (limit) => (await fetchTopicMeetings(t.topicId, { limit, ...(town ? { state: town.stateCode, city: town.city } : {}) })).items.flatMap((m) => topicPost(m, t.name) ?? []),
})

const placeAsk = (place: FeedPlace | null, name: string, sort: 'recent' | 'places', pick: Filter): Ask => ({
  key: ['all', place, sort, pick],
  name,
  load: async (limit) => (await fetchMeetings({ state: place?.stateCode, city: place?.city ?? undefined, sort, limit, ...pick })).items.map(meetingPost),
})

const Lead = ({ children }: { children: ReactNode }) => <p className="m-0 mb-2 text-sm text-stone-600" data-testid="feed-lead">{children}</p>

/** The requests behind the list in effect, and the newest recorded meetings to show in its place when it holds nothing. */
// eslint-disable-next-line react-refresh/only-export-components
export function feedAsks(scope: FeedScope, view: Exclude<FeedView, 'foryou'>, topic: string | null, sources: readonly FeedSource[]): { asks: Ask[]; newest: Ask[] | null } {
  const pick = pickOf(view, topic)
  const plain = !topic && view === 'decided'
  if (scope.mode === 'following') {
    const places = placeSources(scope.sources)
    const count = placeSources(sources).length
    const topics = plain
      ? topicSources(scope.sources).flatMap((t) => (places.length ? places.flatMap((p) => townParts(p.name) ?? []) : [null]).map((town) => topicAsk(t, town)))
      : []
    return {
      asks: [...places.map((p) => townAsk(p, count, pick)), ...topics],
      newest: plain && places.length ? places.map((p) => townAsk(p, count, {})) : null,
    }
  }
  const name = feedScopeLabel(scope)
  if (!topic && view === 'followed') return { asks: topicSources(sources).map((t) => topicAsk(t, null)), newest: null }
  if (!topic && view === 'latest') return { asks: [placeAsk(scope.place, name, 'recent', {})], newest: null }
  // One busy town can fill the country's newest page, or a state's, by itself: each place's newest comes first.
  const sort = scope.place?.city ? 'recent' : 'places'
  return { asks: [placeAsk(scope.place, name, sort, pick)], newest: plain && scope.place ? [placeAsk(scope.place, name, 'recent', {})] : null }
}

function LensFeed({ scope, between }: { scope: FeedScope; between: Between }) {
  const place = scope.mode === 'all' ? scope.place : null
  const highlights = useMeetingHighlights({ national: !place, stateCode: place?.stateCode, city: place?.city ?? undefined })
  const lens = highlights.lensById.flags
  const cards = (lens && !lens.placeholder ? lens.cards : []) as ApiCard[]
  const note = widenedNote(highlights.lensesData?.widenedFrom ?? '', highlights.lensesData?.window, Boolean(highlights.lensesData?.widenedFrom))
  const label = PLAIN_NAMES.closerLook
  if (highlights.lensesPending) return <PanelSkeleton what={`the ${label} cards`} minHeight={420} />
  if (highlights.lensesError) return <Note role="alert">{label} could not be loaded right now.</Note>
  return (
    <>
      <WhenSelector data={highlights} />
      <p className="my-2 text-sm font-semibold text-violet-800">A difference between the minutes and our AI summary, not a finding about anyone.</p>
      {cards.length === 0 ? (
        <Note>No {label.toLowerCase()} activity in {feedScopeLabel(scope)} in this time window.</Note>
      ) : (
        <>
          <p className="my-2 text-sm text-stone-600" data-testid="window-note">{lensRuleLine('flags', note)}</p>
          <Cards posts={cards.map(lensPost)} between={between} />
        </>
      )}
    </>
  )
}

/** "decisions on housing and zoning", "split votes": what is missing, in the empty note. */
const missing = (view: Exclude<FeedView, 'foryou'>, topicLabel: string | null) =>
  topicLabel ? `decisions on ${topicLabel.charAt(0).toLowerCase()}${topicLabel.slice(1)}` : view === 'split' ? 'split votes' : view === 'decided' ? 'decisions' : 'recorded meetings'

const NO_TOWN: OwnTab = { label: 'My town', list: false }
const NOTHING: Between = {}

export default function Feed({ scope, params, sources = [], own = NO_TOWN, askBlock = false, notice = null, between = NOTHING }: {
  scope: FeedScope
  params: URLSearchParams
  /** Everything the reader's own tab lists, whichever of their towns is chosen now. */
  sources?: readonly FeedSource[]
  own?: OwnTab
  /** Signed in, with no neighborhood saved: My block can't open by itself until they choose one (#6103). */
  askBlock?: boolean
  /** Why a reader with a town sees the whole country (`nationalInstead`). */
  notice?: string | null
  between?: Between
}) {
  const at = feedTab(scope)
  const { signedIn } = useReaderFollows()
  const topic = feedTopic(params)
  const view = shownView(feedView(params))
  // A reader with a town has no National: everyone's list reads "Everywhere", as on Reels (#5637).
  const everyone = scope.mode === 'all' && !scope.place
  const label = everyone && own.town ? 'Everywhere' : feedScopeLabel(scope)
  const block = Boolean(own.town && own.block) && isBlock(params)
  const { here, all } = useTopics(scope, !block)
  const topicLabel = topic ? (all.find((t) => t.slug === topic)?.label ?? topic.replace(/-/g, ' ')) : null
  const mine = placeSources(sources)
  const oneTown = scope.mode === 'following' && placeSources(scope.sources).length === 1 ? placeSources(scope.sources)[0]! : null
  const { asks, newest } = feedAsks(scope, view, topic, sources)
  const listKey = `${label}|${topic ?? view}`
  const under = between.afterFirst && <div className="mt-4 flex flex-col gap-4">{between.afterFirst}{between.afterSecond}</div>
  const nothing = (
    <>
      <Note>
        No {missing(view, topicLabel)} on record for {everyone ? 'the U.S.' : label} yet.{' '}
        {at !== 'national' && <Link to={feedHref(new URLSearchParams('scope=national'), topic ? { topic } : { view })} className="font-semibold text-teal-800 underline">{own.town ? 'See decisions from everywhere' : 'See the whole U.S.'}</Link>}
      </Note>
      {under}
    </>
  )
  if (block) {
    return (
      <section aria-labelledby="feed-h" data-testid="feed">
        <OwnTabs block town={own.town!} />
        <BlockFeed town={own.town!} />
        {under}
      </section>
    )
  }
  const heading = (what: string) => (
    <div className="mb-2 flex flex-wrap items-center justify-between gap-x-3">
      <h2 id="feed-h" className="m-0 font-display text-lg font-bold leading-snug text-stone-900 min-[640px]:text-xl" data-testid="feed-scope">
        {what} · {label}
      </h2>
      <span className="flex items-center gap-x-4">
        {oneTown && <Link to={townPath(oneTown.jurisdictionId, 'meetings')} className="inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline">All meetings</Link>}
        {/* Signed out on a phone, Home's header has no town button (#5532). */}
        {at === 'mine' && !signedIn && (
          <button type="button" className="min-[768px]:hidden min-h-[44px] border-0 bg-transparent p-0 text-sm font-semibold text-teal-800 underline" onClick={() => window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT))}>
            Change town
          </button>
        )}
        {scope.mode === 'all' && scope.place && !own.town && <Link to={NATIONAL_HREF} className="inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline">Show all of the U.S.</Link>}
      </span>
    </div>
  )
  const head = (
    <>
      <TopicRow buttons={topicButtons(here, scope, topicSources(sources).length > 0)} chosen={topic ?? view} params={params} />
      {heading(feedWhat(view, topicLabel))}
    </>
  )
  return (
    <section aria-labelledby="feed-h" data-testid="feed">
      {askBlock && <BlockPrompt />}
      {own.town && own.block && at === 'mine' && <OwnTabs block={false} town={own.town} />}
      {/* No way back from everyone's list standing in for a town we have no record of: it would only open itself. */}
      {!own.town ? <Tabs at={at} own={own} /> : at !== 'mine' && !notice && <BackToMine town={own.town} />}
      {notice && <p role="status" className="mb-3 rounded-2xl border border-stone-200 bg-white px-4 py-3 text-sm text-stone-700" data-testid="feed-notice">{notice}</p>}
      {at === 'mine' && mine.length > 1 && <TownButtons towns={mine} params={params} />}
      {!topic && view === 'flags' ? (
        <>
          {head}
          <LensFeed scope={scope} between={between} />
        </>
      ) : (
        <List
          key={listKey}
          asks={asks}
          what="the meetings"
          between={between}
          lead={asks[0]?.key[2] === 'places' ? <Lead>Each place’s newest first, so one busy town doesn’t fill the list.</Lead> : null}
          head={head}
          empty={nothing}
          // A town with no decision shows its meetings, and the heading says so: no decision is under it (#6009).
          instead={newest && (
            <List
              asks={newest}
              what="the meetings"
              between={between}
              head={heading(PLAIN_NAMES.latest)}
              lead={<Lead>We have no decisions on record for {label} yet. These are its newest meetings.</Lead>}
              instead={<>{head}{nothing}</>}
            />
          )}
        />
      )}
      {own.town && at === 'mine' && (
        <p className="m-0 mt-4 text-center">
          <Link to={NATIONAL_HREF} data-testid="feed-everywhere" className="inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline" onClick={() => pressed('feed.tab', { 'feed.tab': 'everywhere' })}>
            Decisions from everywhere
          </Link>
        </p>
      )}
      {/* Said once for every card above (#5566); each card's sentence carries the short label too. */}
      <p className="m-0 mt-4 text-center text-sm text-stone-600" data-testid="feed-ai-note">
        AI helped write these summaries and can make mistakes. <a href={HOW_WE_USE_AI_URL} target="_blank" rel="noopener noreferrer" className="font-semibold text-teal-800 underline">Details</a>
      </p>
    </section>
  )
}
