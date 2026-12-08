import { useQuery } from '@tanstack/react-query'
import { fetchTopicConferences, type TopicConferencesResponse } from '../api/topicConferences'

/** Conferences on a topic (#2189): one cache entry shared by the story screen, its headline and its panel. */
export function useTopicConferences(topic: string, stateCode?: string | null) {
  return useQuery<TopicConferencesResponse>({
    queryKey: ['topic-conferences', topic, stateCode ?? ''],
    queryFn: () => fetchTopicConferences(topic, stateCode),
    staleTime: 30 * 60_000,
    retry: 1,
  })
}
