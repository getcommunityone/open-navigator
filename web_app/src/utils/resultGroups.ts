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

/** A place name in plain letters, as the API compares them: "O’Fallon", "Cañon City", "Ft Worth", "Saint Louis". */
const plain = (name: string) =>
  name.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replace(/-/g, ' ').replace(/[.,'’‘`]/g, '').trim()
    .replace(/\bsaint /g, 'st ').replace(/\bmt /g, 'mount ').replace(/\bft /g, 'fort ')

/** The everyday part of a merged city's name: "Nashville (Metro Nashville and Davidson County)", "Lexington-Fayette urban county". */
const everyday = (title: string, type: unknown) =>
  type === 'city' || type === 'town' ? title.split(/ \(|[/-]/)[0] : title.split(' (')[0]

/** A name without its spaces, compared only when it is long enough not to match by chance, as in the API (#5766). */
const RUN_TOGETHER_MIN = 6
const joined = (name: string) => plain(name).replace(/ /g, '')

/**
 * Whether the words are the place's whole name ("Nashville", "Nashville TN"), with or without its spaces ("mountainbrook"),
 * its nickname or a ZIP in it, so it leads the results.
 */
export function namesAPlace(
  place: { title: string; metadata?: Record<string, unknown> | null } | undefined,
  query: string,
): boolean {
  if (!place) return false
  if (place.metadata?.zip_code) return true
  const words = plain(query)
  if (words === '') return false
  const { nickname, state_code, state, type } = place.metadata ?? {}
  const names = [place.title, everyday(place.title, type)]
  const inState = names.flatMap((n) => [state_code, state].filter(Boolean).map((s) => `${n} ${s}`))
  if ([...names, ...inState, nickname].some((n) => typeof n === 'string' && plain(n) === words)) return true
  const typed = joined(query)
  return typed.length >= RUN_TOGETHER_MIN && [...names, ...inState].some((n) => joined(n) === typed)
}
