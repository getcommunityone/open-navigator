// The Reels page's clips (`GET /api/reels`, #5432, #5580): the main feed, a page at a time, a Census block/neighborhood feed
// with fallback, the reader's own list (their places, then their topics, #5775), or the list they chose (#5589).
import { useState } from 'react'
import { useInfiniteQuery, useQueries, useQuery } from '@tanstack/react-query'
import { fetchReel, fetchReels, fetchReelsNear, type ReelLevel, type ReelLevelTotal, type ReelList } from '../../api/reels'
import type { FollowItem } from '../../lib/follows'
import { choiceQuery, type ReelChoice } from '../../utils/reelChoice'
import { interleave, nextOffset, reelFromClip, type NearBlockFilter, type Reel } from '../../utils/reels'

const PAGE = 12
const STALE = 10 * 60_000
const NO_LEVELS: readonly ReelLevelTotal[] = []

export type ReelSource = Pick<FollowItem, 'target_type' | 'target_id'>

export const feedQuery = {
  queryKey: ['reels', 'feed'],
  queryFn: ({ pageParam }: { pageParam: number }) => fetchReels({ limit: PAGE, offset: pageParam }),
  initialPageParam: 0,
  getNextPageParam: nextOffset,
  staleTime: STALE,
  retry: 1,
}

/** The clips of one choice, or with none the main feed. The search reads the same query, so a result opens where it was listed. */
export function choiceFeed(choice: ReelChoice | null) {
  if (!choice) return feedQuery
  return {
    ...feedQuery,
    queryKey: ['reels', 'choice', choice.kind, choice.value, ...(choice.place ? [choice.place] : [])],
    queryFn: ({ pageParam }: { pageParam: number }) => fetchReels({ ...choiceQuery(choice), limit: PAGE, offset: pageParam }),
  }
}

export function nearBlockQuery(near: NearBlockFilter) {
  return {
    queryKey: ['reels', 'near-block', near.block ?? '', near.blockGroup ?? '', near.place ?? '', near.level ?? ''],
    queryFn: ({ pageParam }: { pageParam: number }) =>
      fetchReelsNear({
        block: near.block,
        block_group: near.block ? undefined : near.blockGroup,
        place: near.place,
        level: near.level,
        limit: PAGE,
        offset: pageParam,
      }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
    staleTime: STALE,
    retry: 1,
  }
}

/** One page of one followed place's or topic's clips. Home's strip reads a place's first page too (#5637). */
export function followQuery({ target_type, target_id }: ReelSource, offset = 0) {
  return {
    queryKey: ['reels', target_type, target_id, offset],
    queryFn: async (): Promise<ReelList> => {
      const filter = target_type === 'place' ? { place: target_id } : { topic: target_id }
      try {
        return await fetchReels({ ...filter, limit: PAGE, offset })
      } catch (error) {
        // A followed topic the API doesn't know has no clips; that is not a failed load.
        if (target_type === 'topic' && (error as { response?: { status?: number } }).response?.status === 404) return { items: [], total: 0, kinds: [], limit: PAGE, offset }
        throw error
      }
    },
    staleTime: STALE,
    retry: 1,
  }
}

/** The clip an address names (`?reel=`), for when the list doesn't have it (#5998). Null when it isn't one we can play. */
export function linkedQuery(id: string) {
  return {
    queryKey: ['reels', 'clip', id],
    queryFn: async (): Promise<Reel | null> => {
      const clip = await fetchReel(id)
      return clip && reelFromClip(clip)
    },
    staleTime: STALE,
    retry: 1,
  }
}

/** `id` null: nothing is asked. `lost`: why there is no clip, once we know: it is not served, or it didn't load. */
export function useLinkedReel(id: string | null) {
  const q = useQuery({ ...linkedQuery(id ?? ''), enabled: id !== null })
  return {
    reel: id === null ? null : (q.data ?? null),
    pending: id !== null && q.isPending,
    lost: id === null || q.isPending || q.data ? null : q.isError ? ('failed' as const) : ('gone' as const),
  }
}

export const clipsOf = (page: ReelList | undefined): Reel[] => (page?.items ?? []).flatMap((c) => reelFromClip(c) ?? [])

/**
 * The reader's own list from each source's pages: every source's first page taking turns, then every second page, and so on,
 * so a page that arrives never moves a clip already there.
 */
export function joinOwnPages(sources: readonly (readonly (ReelList | undefined)[])[]): Reel[] {
  const depth = Math.max(0, ...sources.map((s) => s.length))
  return interleave([Array.from({ length: depth }, (_, k) => interleave(sources.map((s) => clipsOf(s[k])))).flat()])
}

/** The reader's own list, a page of every source at a time. The next pages are added only when all of them are in. */
function useOwnPages(sources: readonly ReelSource[]) {
  const key = sources.map((s) => `${s.target_type}:${s.target_id}`).join()
  const [want, setWant] = useState({ key, depth: 1 })
  const depth = want.key === key ? want.depth : 1
  const first = useQueries({ queries: sources.map((s) => followQuery(s)) })
  /** Does this source have a page `k` (from 0)? Its first page says how many clips it has. */
  const has = (i: number, k: number) => k * PAGE < (first[i]?.data?.total ?? 0)
  const asked = sources.flatMap((source, i) =>
    Array.from({ length: depth - 1 }, (_, k) => k + 1).filter((k) => has(i, k)).map((k) => ({ i, k, query: followQuery(source, k * PAGE) })),
  )
  const later = useQueries({ queries: asked.map((a) => a.query) })
  const page = (i: number, k: number) => (k === 0 ? first[i]?.data : later[asked.findIndex((a) => a.i === i && a.k === k)]?.data)
  // All lists together, so a clip never moves once shown.
  const pending = first.some((q) => q.isPending)
  let shown = 1
  while (shown < depth && sources.every((_, i) => !has(i, shown) || page(i, shown))) shown++
  const lost = later.filter((q) => q.isError && !q.data)
  const hasMore = !pending && sources.some((_, i) => has(i, shown))
  const failed = first.some((q) => q.isError)
  return {
    reels: pending ? [] : joinOwnPages(sources.map((_, i) => Array.from({ length: shown }, (__, k) => page(i, k)))),
    pending: pending || later.some((q) => q.isFetching && !q.data),
    total: !pending && !failed && sources.length > 0 ? first.reduce((n, q) => n + (q.data?.total ?? 0), 0) : null,
    matchedScope: null as ReelLevel | null,
    levels: NO_LEVELS,
    failed,
    moreFailed: lost.length > 0,
    hasMore,
    loaded: shown,
    loadMore: () => {
      if (lost.length > 0) for (const q of lost) void q.refetch({ cancelRefetch: false })
      else if (hasMore && shown === depth) setWant({ key, depth: depth + 1 })
    },
  }
}

/**
 * The reader's places first, taking turns, then the clips of their topics (#5775). A topic's clips come from every town, so
 * none is asked for until the places' last page is in: a town's clip is never behind one from elsewhere, and none moves.
 */
function useOwnList(sources: readonly ReelSource[]) {
  const places = useOwnPages(sources.filter((s) => s.target_type === 'place'))
  const topicSources = sources.filter((s) => s.target_type !== 'place')
  const topics = useOwnPages(!places.pending && !places.hasMore && !places.moreFailed ? topicSources : [])
  return {
    ...places,
    reels: interleave([[...places.reels, ...topics.reels]]),
    pending: places.pending || topics.pending,
    /** A number only for places alone: a place's clip can be a topic's too, so those lists can't be added up. */
    total: topicSources.length > 0 ? null : places.total,
    failed: places.failed || topics.failed,
    moreFailed: places.moreFailed || topics.moreFailed,
    hasMore: places.hasMore || topics.hasMore,
    loaded: places.loaded + (topics.reels.length > 0 ? topics.loaded : 0),
    loadMore: () => (places.hasMore || places.moreFailed ? places.loadMore() : topics.loadMore()),
  }
}

/**
 * `following` null: the chosen list, the `near` block/neighborhood feed when given, or the main feed. Otherwise the clips of
 * those followed places, then topics. `orNational`: when those hold no clip (and none failed to load), the main feed, and
 * `fellBack` says so.
 */
export function useReels(following: readonly ReelSource[] | null, choice: ReelChoice | null = null, near: NearBlockFilter | null = null, orNational = false) {
  const own = useOwnList(following ?? [])
  const fellBack = orNational && following !== null && !own.pending && !own.failed && !own.hasMore && own.reels.length === 0
  const national = following === null || fellBack
  const feed = useInfiniteQuery({ ...choiceFeed(choice), enabled: national && near === null })
  const nearFeed = useInfiniteQuery({ ...nearBlockQuery(near ?? {}), enabled: national && near !== null })

  if (!national) return { ...own, fellBack }
  const active = near !== null ? nearFeed : feed
  const pages = active.data?.pages ?? []
  const nearest = near !== null ? nearFeed.data?.pages[0] : undefined
  return {
    reels: interleave([pages.flatMap(clipsOf)]),
    pending: active.isPending || active.isFetchingNextPage,
    /** The list's own count: the number on the topic, place or state it was chosen by, or on Home's Watch Reels link. */
    total: pages[0]?.total ?? null,
    matchedScope: nearest?.level ?? null,
    levels: nearest?.levels ?? NO_LEVELS,
    failed: active.isError,
    moreFailed: active.isFetchNextPageError,
    hasMore: active.hasNextPage,
    loaded: pages.length,
    loadMore: () => void active.fetchNextPage({ cancelRefetch: false }),
    fellBack,
  }
}
