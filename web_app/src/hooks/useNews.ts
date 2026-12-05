import { useQuery } from '@tanstack/react-query'
import { fetchNews, type NewsResponse } from '../api/news'

/** Local-government news headlines for a topic in a place (#1834). */
export function useNews(topic: string, stateCode?: string | null, city?: string | null, limit = 5) {
  return useQuery<NewsResponse>({
    queryKey: ['news', topic, stateCode ?? '', (stateCode && city) || '', limit],
    queryFn: () => fetchNews(topic, stateCode, city, limit),
    staleTime: 5 * 60_000,
    retry: 1,
  })
}
