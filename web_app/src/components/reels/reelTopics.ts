// Not used since #5432: Reels lists its clips from `GET /api/reels` and no longer starts from topics. Kept until the file
// is removed by hand. It pairs every live story with its topic in the catalog.
import type { TopicSummary } from '../../api/topics'
import type { LiveStory } from '../../utils/storyNav'

export interface ReelTopic {
  slug: string
  topicId: number
  name: string
}

export function reelTopics(topics: readonly TopicSummary[] | undefined, live: readonly LiveStory[]): ReelTopic[] {
  return live.flatMap((s) => {
    const t = topics?.find((x) => x.query_id === s.id)
    return t ? [{ slug: s.id, topicId: t.topic_id, name: s.title }] : []
  })
}
