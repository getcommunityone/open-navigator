import { useMemo } from 'react'
import { useTopicStories } from '../../../hooks/useTopicStories'
import { CORE_STORIES, useDecisionStory, useMeetingStory, type LabStory, type LabStoryDef } from './data'
import type { Pill } from './ui'
import type { LabScope } from './scope'

/** The core four stories, then every other live topic story from the catalog, as pills and story definitions. */
export function useLabTopics() {
  const ts = useTopicStories()
  return useMemo(() => {
    const extra: LabStoryDef[] = Object.values(ts.stories)
      .filter((d) => !CORE_STORIES.some((c) => c.id === d.slug))
      .sort((a, b) => b.meetings - a.meetings)
      .map((d) => ({ id: d.slug, kind: 'meetings' as const, label: d.title, noun: d.subject.toLowerCase(), topicId: d.topicId, storyHref: `/stories/${d.slug}` }))
    const defs = [...CORE_STORIES, ...extra]
    // The same four pills on every view; other live topics stay reachable by ?topic= and the "More topics" link.
    const pills: Pill[] = CORE_STORIES.map((d) => ({ id: d.id, label: d.label }))
    return { defs, pills, byId: (id: string | null | undefined) => defs.find((d) => d.id === id) ?? null, topicStories: ts.stories }
  }, [ts.stories])
}

/** Calls the right data hook for a story definition. One component per story keeps the hook count fixed. */
export function useLabStory(def: LabStoryDef, scope: LabScope): LabStory {
  const meetingsDef = def.kind === 'meetings' ? def : (CORE_STORIES[0] as Extract<LabStoryDef, { kind: 'meetings' }>)
  const decisionsDef = def.kind === 'decisions' ? def : (CORE_STORIES[2] as Extract<LabStoryDef, { kind: 'decisions' }>)
  const m = useMeetingStory(meetingsDef, scope)
  const d = useDecisionStory(decisionsDef, scope)
  return def.kind === 'meetings' ? m : d
}

export const hasStanceMap = (id: string, topicStories: Record<string, unknown>) => id === 'data-centers' || Boolean(topicStories[id])
