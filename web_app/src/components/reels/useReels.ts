// The Reels page's clips (`GET /api/reels`, #5432): the main feed, a page at a time, one list for each place and topic the
// reader follows, or the list they chose (#5589).
import { useInfiniteQuery, useQueries } from '@tanstack/react-query'
import { fetchReels } from '../../api/reels'
import type { FollowItem } from '../../lib/follows'
import { choiceQuery, type ReelChoice } from '../../utils/reelChoice'
import { interleave, nextOffset, reelFromClip, type Reel } from '../../utils/reels'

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

/** `following` null: the chosen list, or with no choice the main feed. Otherwise the clips of those followed places and topics. */
export function useReels(following: readonly ReelSource[] | null, choice: ReelChoice | null = null) {
  const feed = useInfiniteQuery({ ...choiceFeed(choice), enabled: following === null })
  const lists = useQueries({ queries: (following ?? []).map(followQuery) })

  if (following === null) {
    const pages = feed.data?.pages ?? []
    return {
      reels: interleave([pages.flatMap((p) => p.items.flatMap((c) => reelFromClip(c) ?? []))]),
      pending: feed.isPending || feed.isFetchingNextPage,
      /** The list's own count: the number on the topic, place or state it was chosen by, or on Home's Watch Reels link. */
      total: pages[0]?.total ?? null,
      failed: feed.isError,
      moreFailed: feed.isFetchNextPageError,
      hasMore: feed.hasNextPage,
      loaded: pages.length,
      loadMore: () => void feed.fetchNextPage({ cancelRefetch: false }),
    }
  }
  // All lists together, so a clip never moves once shown.
  const pending = lists.some((q) => q.isPending)
  return {
    reels: pending ? [] : interleave(lists.map((q) => q.data ?? [])),
    pending,
    total: null,
    failed: lists.some((q) => q.isError),
    moreFailed: false,
    hasMore: false,
    loaded: 0,
    loadMore: () => {},
  }
}
