// The Reels page's clips (`GET /api/reels`, #5432, #5580): the main feed, a page at a time, a Census block/neighborhood feed
// with fallback, one list for each place and topic the reader follows, or the list they chose (#5589).
import { useInfiniteQuery, useQueries } from '@tanstack/react-query'
import { fetchReels } from '../../api/reels'
import type { FollowItem } from '../../lib/follows'
import { choiceQuery, type ReelChoice } from '../../utils/reelChoice'
import { interleave, nextOffset, reelFromClip, type NearBlockFilter, type Reel, type ReelGeoScope } from '../../utils/reels'

const PAGE = 12
const STALE = 10 * 60_000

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
    queryKey: ['reels', 'choice', choice.kind, choice.value],
    queryFn: ({ pageParam }: { pageParam: number }) => fetchReels({ ...choiceQuery(choice), limit: PAGE, offset: pageParam }),
  }
}

export function nearBlockQuery(near: NearBlockFilter) {
  return {
    queryKey: ['reels', 'near-block', near.block ?? '', near.blockGroup ?? '', near.place ?? ''],
    queryFn: ({ pageParam }: { pageParam: number }) =>
      fetchReels({
        block: near.block,
        block_group: near.block ? undefined : near.blockGroup,
        place: near.place,
        fallback: true,
        limit: PAGE,
        offset: pageParam,
      }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
    staleTime: STALE,
    retry: 1,
  }
}

export function followQuery({ target_type, target_id }: ReelSource) {
  return {
    queryKey: ['reels', target_type, target_id],
    queryFn: async (): Promise<Reel[]> => {
      const filter = target_type === 'place' ? { place: target_id } : { topic: target_id }
      try {
        const { items } = await fetchReels({ ...filter, limit: PAGE })
        return items.flatMap((c) => reelFromClip(c) ?? [])
      } catch (error) {
        // A followed topic the API doesn't know has no clips; that is not a failed load.
        if (target_type === 'topic' && (error as { response?: { status?: number } }).response?.status === 404) return []
        throw error
      }
    },
    staleTime: STALE,
    retry: 1,
  }
}

/**
 * `following` null: the chosen list, the `near` block/neighborhood feed when given, or the main feed. Otherwise the clips of
 * those followed places and topics.
 */
export function useReels(following: readonly ReelSource[] | null, choice: ReelChoice | null = null, near: NearBlockFilter | null = null) {
  const feed = useInfiniteQuery({ ...choiceFeed(choice), enabled: following === null && near === null })
  const nearFeed = useInfiniteQuery({ ...nearBlockQuery(near ?? {}), enabled: following === null && near !== null })
  const lists = useQueries({ queries: (following ?? []).map(followQuery) })

  if (following === null) {
    const active = near !== null ? nearFeed : feed
    const pages = active.data?.pages ?? []
    const matchedScope: ReelGeoScope | null = near !== null ? (pages[0]?.matched_scope ?? null) : null
    return {
      reels: interleave([pages.flatMap((p) => p.items.flatMap((c) => reelFromClip(c) ?? []))]),
      pending: active.isPending || active.isFetchingNextPage,
      /** The list's own count: the number on the topic, place or state it was chosen by, or on Home's Watch Reels link. */
      total: pages[0]?.total ?? null,
      matchedScope,
      failed: active.isError,
      moreFailed: active.isFetchNextPageError,
      hasMore: active.hasNextPage,
      loaded: pages.length,
      loadMore: () => void active.fetchNextPage({ cancelRefetch: false }),
    }
  }
  // All lists together, so a clip never moves once shown.
  const pending = lists.some((q) => q.isPending)
  return {
    reels: pending ? [] : interleave(lists.map((q) => q.data ?? [])),
    pending,
    total: null,
    matchedScope: null as ReelGeoScope | null,
    failed: lists.some((q) => q.isError),
    moreFailed: false,
    hasMore: false,
    loaded: 0,
    loadMore: () => {},
  }
}
