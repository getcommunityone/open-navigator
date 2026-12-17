import type { TopicUpcomingResponse, UpcomingItem } from '../api/topicUpcoming'

/** The place as it reads inside a sentence: "in the country", never "in National" (#4355). */
export const sentencePlace = (scopeLabel: string): string => (scopeLabel === 'National' ? 'the country' : scopeLabel)

/**
 * The items an agenda, notice or host's page ties to the topic, which is what `total` counts. Places that only discussed it
 * before, with no agenda posted yet, are left out.
 */
export function onAgenda(data: Pick<TopicUpcomingResponse, 'items'> | null | undefined): UpcomingItem[] {
  return (data?.items ?? []).filter((i) => i.match_basis !== 'place_discussed_before')
}
