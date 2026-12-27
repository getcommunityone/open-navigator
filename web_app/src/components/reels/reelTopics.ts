// The topics reels are drawn from: every live story that the catalog can list meetings for.
import type { TopicSummary } from '../../api/topics'
import type { LiveStory } from '../../utils/storyNav'
import type { ReelTopic } from './useReels'

export function reelTopics(topics: readonly TopicSummary[] | undefined, live: readonly LiveStory[]): ReelTopic[] {
  return live.flatMap((s) => {
    const t = topics?.find((x) => x.query_id === s.id)
    return t ? [{ slug: s.id, topicId: t.topic_id, name: s.title }] : []
  })
}
