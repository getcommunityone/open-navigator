import { useQuery } from '@tanstack/react-query'
import { fetchPlaceNews, fetchStateNews } from '../api/news'

/** One place's news stories. The town's tabs, front page and Local News tab share this one request. */
export function usePlaceNews(jurisdictionId: string | undefined) {
  return useQuery({
    queryKey: ['town', 'news', jurisdictionId],
    queryFn: () => fetchPlaceNews(jurisdictionId!),
    enabled: Boolean(jurisdictionId),
    staleTime: 30 * 60_000,
    retry: 1,
  })
}

/** State-level fallback news, fetched only when a place has no directly matched stories yet. */
export function useStateNews(stateCode: string | null | undefined, enabled: boolean) {
  const code = stateCode?.trim().toUpperCase()
  return useQuery({
    queryKey: ['town', 'state-news', code],
    queryFn: () => fetchStateNews(code!),
    enabled: Boolean(code) && enabled,
    staleTime: 30 * 60_000,
    retry: 1,
  })
}
