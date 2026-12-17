import { useQuery } from '@tanstack/react-query'
import { fetchPlaceNews } from '../api/news'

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
