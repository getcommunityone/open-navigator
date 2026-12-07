import { useQuery } from '@tanstack/react-query'
import { fetchTopicBallotMeasures, type TopicBallotMeasuresResponse } from '../api/topicBallotMeasures'

/** Statewide ballot measures on a topic (#2105): one cache entry shared by the story screen, its headline and its panel. */
export function useTopicBallotMeasures(topic: string, stateCode?: string | null) {
  return useQuery<TopicBallotMeasuresResponse>({
    queryKey: ['topic-ballot-measures', topic, stateCode ?? ''],
    queryFn: () => fetchTopicBallotMeasures(topic, stateCode, 20),
    staleTime: 10 * 60_000,
    retry: 1,
  })
}
