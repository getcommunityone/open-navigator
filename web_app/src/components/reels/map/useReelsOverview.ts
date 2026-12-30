// The clips counted by theme and by town (GET /api/reels/overview), for one topic and date or for all.
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { fetchReelsOverview } from '../../../api/reelMap'

export function useReelsOverview(theme: string | null, since: string | undefined) {
  return useQuery({
    queryKey: theme || since ? ['reels', 'overview', theme, since ?? null] : ['reels', 'overview'],
    queryFn: () => fetchReelsOverview({ theme: theme ?? undefined, since }),
    staleTime: 10 * 60_000,
    retry: 1,
    // The topic menu keeps its choices while new dates load. A list or map checks isPlaceholderData and waits.
    placeholderData: keepPreviousData,
  })
}
