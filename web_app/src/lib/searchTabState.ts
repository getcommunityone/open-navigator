/**
 * Which result tabs the search page shows, and what an empty list means (#4162).
 *
 * A count the API could not finish (it took too long) is left out of `type_totals`. That is "unavailable", not 0:
 * the type's tab stays, with "—" in place of a number, as the "Search in" picker shows it. A real count of 0 still
 * hides the tab. When a type's LIST timed out the API names it in `timed_out_types`, and the page says it took too
 * long and offers to try again, never "no results". Doc: web_docs/docs/development/search-cache-and-query-budget.md.
 */

/** Browse tabs with their own API: always shown, never counted by /api/search. */
const ALWAYS_SHOWN = new Set(['legislation'])

export interface ResultTabs<T extends { key: string }> {
  tabs: T[]
  /** A real total for each shown tab, or null when the type has no count (shown as "—"). */
  counts: Record<string, number | null>
}

/**
 * The tabs to show, in `allTabs` order. `countsLoaded` is false before the counts call answers: then only the
 * always-shown browse tabs appear.
 */
export function buildResultTabs<T extends { key: string }>(
  allTabs: readonly T[],
  selectedTypes: readonly string[],
  typeTotals: Record<string, number | undefined> | undefined,
  countsLoaded = true,
): ResultTabs<T> {
  const counts: Record<string, number | null> = {}
  const tabs = allTabs.filter((t) => {
    if (ALWAYS_SHOWN.has(t.key)) return true
    if (!countsLoaded || !selectedTypes.includes(t.key)) return false
    const total = typeTotals?.[t.key]
    if (typeof total !== 'number') {
      // Asked for, but the count didn't come back: keep the tab, with no number.
      counts[t.key] = null
      return true
    }
    if (total > 0) {
      counts[t.key] = total
      return true
    }
    return false
  })
  return { tabs, counts }
}

/** A tab's count as shown: the real number, or "—" when there is none. */
export function formatTabCount(count: number | null | undefined): string {
  return typeof count === 'number' ? count.toLocaleString() : '—'
}

/** True when a type asked for has no count, so a zero grand total does not mean "no results". */
export function hasUncountedType(
  selectedTypes: readonly string[],
  typeTotals: Record<string, number | undefined> | undefined,
): boolean {
  return selectedTypes.some((t) => !ALWAYS_SHOWN.has(t) && typeof typeTotals?.[t] !== 'number')
}

/** What one result of each tab is called, singular and plural, for the headline (#4567). */
export const TAB_NOUNS: Record<string, readonly [string, string]> = {
  decisions: ['decision', 'decisions'],
  leaders: ['official', 'officials'],
  persons: ['person', 'people'],
  organizations: ['organization', 'organizations'],
  causes: ['cause', 'causes'],
  meetings: ['meeting', 'meetings'],
  documents: ['transcript passage', 'transcript passages'],
  meeting_documents: ['agenda or minutes document', 'agenda and minutes documents'],
  bills: ['bill', 'bills'],
  legislation: ['local law', 'local laws'],
  topics: ['topic', 'topics'],
  questions: ['question', 'questions'],
  grants: ['grant', 'grants'],
  grant_opportunities: ['grant opportunity', 'grant opportunities'],
  news: ['news story', 'news stories'],
  newsletters: ['newsletter', 'newsletters'],
  public_help: ['place to get help', 'places to get help'],
  events: ['upcoming event', 'upcoming events'],
  jurisdictions: ['place', 'places'],
}

/** The noun pair for a tab; "result(s)" for a tab with none listed. */
export function tabNoun(key: string): readonly [string, string] {
  return TAB_NOUNS[key] ?? ['result', 'results']
}

/**
 * The headline's total: the ACTIVE tab's own count, named for what it counts ("124,105 transcript passages"). It is
 * never a sum across types, which would count the same meeting as a meeting and as a transcript (#4567). With the
 * count unfinished the number is a floor, so it says "At least"; a floor of 0 says nothing, so there is no number at
 * all, never "0 results".
 */
export function totalLabel(total: number, uncounted: boolean, noun: readonly [string, string] = ['result', 'results']): string {
  if (uncounted && total === 0) return 'Results'
  const n = `${total.toLocaleString()} ${total === 1 ? noun[0] : noun[1]}`
  return uncounted ? `At least ${n}` : n
}

/**
 * The tab a search opens on (#4567): the first tab, in display order (Decisions first), that has results. Not the
 * largest tab, which was nearly always transcript passages. With no counted results, the first tab.
 */
export function defaultTab(availableTabKeys: readonly string[], counts: Record<string, number | null | undefined>): string {
  return availableTabKeys.find((k) => (counts[k] ?? 0) > 0) ?? availableTabKeys[0] ?? ''
}

export interface OpenView {
  /** The kind whose list opens; '' when there is none to open yet. */
  tab: string
  /** Every kind together, a few of each. */
  all: boolean
  /** The kind was picked and its list opens now, before the other kinds are counted. */
  early: boolean
}

/**
 * What a search opens (#5568): the kind the reader picked, or every kind together.
 *
 * A picked kind (the header's list, a link with `tab=` or `type=`) opens straight away. Its own list is quick and brings
 * its own total; counting all the other kinds can take seconds, and nobody who asked for towns should wait for them.
 * `countsCurrent` is false until the counts of these very words are in, so the last search's counts never decide.
 */
export function openView({ requested, selectedTypes, shownKeys, counts, countsCurrent }: {
  requested: string
  selectedTypes: readonly string[]
  shownKeys: readonly string[]
  counts: Record<string, number | null | undefined>
  countsCurrent: boolean
}): OpenView {
  if (shownKeys.includes(requested)) return { tab: requested, all: false, early: false }
  if (!countsCurrent && selectedTypes.includes(requested) && !ALWAYS_SHOWN.has(requested)) {
    return { tab: requested, all: false, early: true }
  }
  const searched = shownKeys.filter((k) => !ALWAYS_SHOWN.has(k))
  return { tab: defaultTab(shownKeys, counts), all: searched.length > 1, early: false }
}

export type ResultListState = 'unserved' | 'timed_out' | 'empty' | 'results'

/** What the active tab's list shows: not available yet, a "took too long, try again" note, "no results", or its rows. */
export function resultListState(
  response: {
    total_results?: number
    timed_out_types?: readonly string[] | null
    unserved_types?: readonly string[] | null
  },
  tab: string,
): ResultListState {
  if (response.unserved_types?.includes(tab)) return 'unserved'
  if (response.timed_out_types?.includes(tab)) return 'timed_out'
  return (response.total_results ?? 0) === 0 ? 'empty' : 'results'
}

/** Plain explanation shown when a search tab isn't available on this site yet (#4330). */
export function unservedTabMessage(tab: string): string {
  if (tab === 'organizations') {
    return "Organizations aren't available on this site yet, so there are no results to show here."
  }
  if (tab === 'grants') {
    return "Grants aren't available on this site yet, so there are no results to show here."
  }
  if (tab === 'persons') {
    return "People aren't available on this site yet, so there are no results to show here."
  }
  return "This type of record isn't available on this site yet, so there are no results to show here."
}

export interface SortOption {
  value: string
  label: string
}

const DATED_TAB_KEYS = new Set([
  'meetings',
  'decisions',
  'documents',
  'meeting_documents',
  'bills',
  'news',
  'newsletters',
])

/**
 * Visible sort options tailored to the active result tab.
 * Every advertised option is backed by the API's sort handling for that tab.
 */
export function sortOptionsForTab(tab: string): SortOption[] {
  const options: SortOption[] = [{ value: 'relevance', label: 'Relevance' }]
  if (DATED_TAB_KEYS.has(tab)) {
    options.push(
      { value: 'date_desc', label: 'Newest first' },
      { value: 'date_asc', label: 'Oldest first' },
    )
  }
  // Events are all still to come, so the only date order that helps is the next one first (#5252).
  if (tab === 'events') options.push({ value: 'date_asc', label: 'Soonest first' })
  if (tab === 'decisions') {
    options.push(
      { value: 'theme', label: 'Theme (A–Z)' },
      { value: 'outcome', label: 'Outcome (A–Z)' },
    )
  }
  if (tab === 'organizations') {
    options.push(
      { value: 'name-asc', label: 'Name (A–Z)' },
      { value: 'name-desc', label: 'Name (Z–A)' },
      { value: 'revenue-desc', label: 'Revenue (High to Low)' },
      { value: 'revenue-asc', label: 'Revenue (Low to High)' },
      { value: 'assets-desc', label: 'Assets (High to Low)' },
      { value: 'assets-asc', label: 'Assets (Low to High)' },
    )
  }
  return options
}
