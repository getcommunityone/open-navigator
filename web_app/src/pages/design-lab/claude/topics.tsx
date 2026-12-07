import { type ReactNode } from 'react'
import { useTopicStories } from '../../../hooks/useTopicStories'
import type { LabStory, LabStoryDef } from './data'
import { DataCenterStanceMap, TopicStanceMap } from './StanceMap'
import type { LabScope } from './scope'
import { useLabStory } from './topicHooks'

export function StorySlot({ def, scope, children }: { def: LabStoryDef; scope: LabScope; children: (s: LabStory) => ReactNode }) {
  const s = useLabStory(def, scope)
  return <>{children(s)}</>
}

/** The live stance map for a topic: data centers' own feed, or the topic story feed; null for a topic with no map. */
export function LabStanceMap({
  topicId,
  scope,
  stateHref,
  onPlace,
  cardSlot,
}: {
  topicId: string
  scope: LabScope
  stateHref: (code: string) => string
  onPlace: (state: string | null, city: string | null) => void
  cardSlot: HTMLElement | null
}) {
  const ts = useTopicStories()
  if (topicId === 'data-centers') return <DataCenterStanceMap scope={scope} stateHref={stateHref} onPlace={onPlace} cardSlot={cardSlot} />
  const def = ts.stories[topicId]
  if (!def) return ts.pending ? <div className="c1-map-skel" aria-hidden="true" /> : null
  return <TopicStanceMap key={def.slug} def={def} scope={scope} stateHref={stateHref} onPlace={onPlace} cardSlot={cardSlot} />
}
