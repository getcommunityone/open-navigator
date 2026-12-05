import { useQuery } from '@tanstack/react-query'
import { fetchInactiveTopics } from '../api/topics'

/**
 * The merged and retired themes (#1851), read once from the registry (`GET /api/topics?include_inactive=true`). Lists
 * that bypass `/api/topics` (yoy, rankings) drop these so a retired or merged theme never shows as a pill or tile.
 * While it loads (or fails) the list is returned as-is: nothing is invented, and the server omits them by default.
 */
export function useInactiveTopics() {
  return useQuery({ queryKey: ['topics', 'inactive'], queryFn: fetchInactiveTopics, staleTime: 30 * 60_000, retry: 1 }).data
}
