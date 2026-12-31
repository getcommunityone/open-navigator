// The clips counted by theme and by town (GET /api/reels/overview), for one topic and date or for all, and for the reader's own
// towns or for every town (#5710).
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { fetchReelsOverview } from '../../../api/reelMap'

/** Every town. */
const EVERY: readonly string[] = []

export function useReelsOverview(theme: string | null, since: string | undefined, places: readonly string[] = EVERY, enabled = true) {
  return useQuery({
    queryKey: places.length > 0 ? ['reels', 'overview', theme, since ?? null, ...places] : theme || since ? ['reels', 'overview', theme, since ?? null] : ['reels', 'overview'],
    queryFn: () => fetchReelsOverview({ theme: theme ?? undefined, since, places }),
    enabled,
    staleTime: 10 * 60_000,
    retry: 1,
    // The topic menu keeps its choices while new dates load. A list or map checks isPlaceholderData and waits.
    placeholderData: keepPreviousData,
  })
}
