/**
 * #2721 (owner, 8 Dec 2026: "it flashes and looks jittery when [I] change [a] drop down"): React Query `placeholderData` for a
 * story's county map. A new question, side or compare is the same map in new colours, so the last reading stays on screen
 * (dimmed) while the new one loads, instead of a skeleton of another height. Another topic or state is a different map:
 * nothing is kept, and the skeleton shows.
 *
 * Query keys are `['topic-story', topicId, <part>, stateCode, ...]`.
 */
export function keepSameMap(topicId: number, stateCode: string) {
  return <T>(prev: T | undefined, prevQuery: { queryKey: readonly unknown[] } | undefined): T | undefined =>
    prevQuery?.queryKey[1] === topicId && prevQuery?.queryKey[3] === stateCode ? prev : undefined
}
