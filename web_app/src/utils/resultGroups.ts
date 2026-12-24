/** Search's result types under plain headings (#4267), in the order the list shows them. Each type is in one group. */
export const RESULT_GROUPS: { heading: string; types: string[] }[] = [
  { heading: 'Meetings and decisions', types: ['decisions', 'meetings', 'documents', 'meeting_documents'] },
  { heading: 'Officials and people', types: ['leaders', 'persons'] },
  { heading: 'Organizations', types: ['organizations', 'causes'] },
  { heading: 'Laws', types: ['bills', 'legislation'] },
  { heading: 'Grants and spending', types: ['grants', 'grant_opportunities'] },
  { heading: 'Help and events', types: ['public_help', 'events'] },
  { heading: 'Places', types: ['jurisdictions'] },
  { heading: 'Topics and questions', types: ['topics', 'questions'] },
  { heading: 'News', types: ['news', 'newsletters'] },
]

/** The groups that hold any of these items, each with its own items, in order. */
export function grouped<T>(items: readonly T[], typeOf: (item: T) => string): { heading: string; items: T[] }[] {
  return RESULT_GROUPS.map((g) => ({
    heading: g.heading,
    items: g.types.flatMap((t) => items.filter((i) => typeOf(i) === t)),
  })).filter((g) => g.items.length > 0)
}
