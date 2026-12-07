import { useQuery } from '@tanstack/react-query'
import { fetchTopicMoving, type TopicMovingResponse } from '../api/topicMoving'

/** Where a topic is moving (#2182): one cache entry shared by the story screen, its headline and its panel. */
export function useTopicMoving(topic: string, stateCode?: string | null) {
  return useQuery<TopicMovingResponse>({
    queryKey: ['topic-moving', topic, stateCode ?? ''],
    queryFn: () => fetchTopicMoving(topic, stateCode, 12),
    staleTime: 5 * 60_000,
    retry: 1,
  })
}
