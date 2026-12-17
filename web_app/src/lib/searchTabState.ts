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

/**
 * The headline's total. With a type left uncounted the sum is a floor, so it says "At least"; a floor of 0 says nothing,
 * so there is no number at all, never "0 results".
 */
export function totalLabel(total: number, uncounted: boolean): string {
  if (uncounted && total === 0) return 'Results'
  const n = `${total.toLocaleString()} ${total === 1 ? 'result' : 'results'}`
  return uncounted ? `At least ${n}` : n
}

export type ResultListState = 'timed_out' | 'empty' | 'results'

/** What the active tab's list shows: a "took too long, try again" note, "no results", or its rows. */
export function resultListState(
  response: { total_results?: number; timed_out_types?: readonly string[] | null },
  tab: string,
): ResultListState {
  if (response.timed_out_types?.includes(tab)) return 'timed_out'
  return (response.total_results ?? 0) === 0 ? 'empty' : 'results'
}
