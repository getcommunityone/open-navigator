import { useQuery } from '@tanstack/react-query'
import { fetchTopicLocalGroups, type TopicLocalGroupsResponse } from '../api/topicLocalGroups'

/**
 * Local groups on a topic (#2235): one cache entry shared by the story screen and its panel. `enabled` is false for
 * stories that have no such list, so they never ask.
 */
export function useTopicLocalGroups(topic: string, stateCode?: string | null, city?: string | null, enabled = true) {
  return useQuery<TopicLocalGroupsResponse>({
    queryKey: ['topic-local-groups', topic, stateCode ?? '', city ?? ''],
    queryFn: () => fetchTopicLocalGroups(topic, stateCode, city),
    enabled,
    staleTime: 30 * 60_000,
    retry: 1,
  })
}
