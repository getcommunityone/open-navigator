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

/**
 * The kinds of result in the order the All view and the tabs show them (#5568): what people search for most first, long
 * reference lists last.
 */
export const ALL_ORDER: readonly string[] = [
  'decisions', 'meetings', 'topics', 'leaders', 'jurisdictions', 'documents', 'meeting_documents', 'bills', 'legislation', 'news',
  'events', 'public_help', 'organizations', 'questions', 'newsletters', 'grants', 'grant_opportunities', 'causes', 'persons',
]

export function inAllOrder<T>(items: readonly T[], typeOf: (item: T) => string): T[] {
  const at = (item: T) => {
    const i = ALL_ORDER.indexOf(typeOf(item))
    return i < 0 ? ALL_ORDER.length : i
  }
  return [...items].sort((a, b) => at(a) - at(b))
}

const plain = (name: string) => name.toLowerCase().replace(/-/g, ' ').replace(/[.,']/g, '').trim()

/** Whether the words are the place's whole name, its nickname or a ZIP in it, so it leads the results. */
export function namesAPlace(
  place: { title: string; metadata?: Record<string, unknown> | null } | undefined,
  query: string,
): boolean {
  if (!place) return false
  if (place.metadata?.zip_code) return true
  const words = plain(query)
  return words !== '' && [place.title, place.metadata?.nickname].some((n) => typeof n === 'string' && plain(n) === words)
}
