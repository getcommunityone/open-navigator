/** Topic pills on every design-lab concept (#2118). */

export type PillMode = 'meetings' | 'decisions'

export interface PillTopic {
  id: string
  label: string
  mode: PillMode
  topicId?: number
  q?: string
}

export const PILL_TOPICS: PillTopic[] = [
  { id: 'data-centers', label: 'Data centers', mode: 'meetings', topicId: 100001 },
  { id: 'license-plate-readers', label: 'Flock cameras', mode: 'meetings', topicId: 100004 },
  { id: 'property-tax', label: 'Taxes', mode: 'decisions', q: 'property tax' },
  { id: 'healthcare', label: 'Healthcare', mode: 'decisions', q: 'healthcare' },
]

export function pillById(id: string | null | undefined): PillTopic {
  return PILL_TOPICS.find((topic) => topic.id === id) ?? PILL_TOPICS[0]!
}

export function isMeetingTopic(topic: PillTopic): topic is PillTopic & { topicId: number } {
  return topic.mode === 'meetings' && typeof topic.topicId === 'number'
}
