/**
 * Search query budget (#4139): the tab bar's counts, and the typing preview's types.
 *
 * The tab-counts call used to ask `/api/search` for every selected type with `limit=1` but without `counts_only`,
 * so the API ran every row search (with snippets) as well as every count. It now sends `counts_only=true`, which
 * runs the count queries only and returns the same real totals.
 *
 * `counts_only` leaves out a type it has no count query for (grants with no place; persons with no query or
 * place; leaders is counted unscoped in counts_only mode, #5884) and a count that failed or timed out, rather than estimate it (#1225). For just
 * those types a second, small call without `counts_only` gets the total the old call reported. Organizations are asked
 * for with their facets again: without them the API reports how many rows it fetched (101), not how many match (#5568).
 * The number beside a kind is the number its own list shows, or "—". Doc: web_docs/docs/development/search-cache-and-query-budget.md.
 */

/** The typing preview asks for at most these four types (was nine). */
export const PREVIEW_TYPES = ['meetings', 'decisions', 'leaders', 'bills'] as const

/** Types the tab bar never asks the search API to count (browse tabs with their own API). */
const NOT_SEARCH_TYPES = new Set(['legislation'])

export interface TabCountsResponse {
  type_totals?: Record<string, number | undefined>
  unserved_types?: string[]
  total_results?: number
  [key: string]: unknown
}

export type SearchGet = (params: Record<string, unknown>) => Promise<TabCountsResponse>

/**
 * Fetch the tab bar's counts with as few queries as the API allows.
 *
 * `baseParams` are the shared search params (query and filters). The first call is `counts_only`; a second call,
 * only for the selected types the first left out (and not unserved), uses the old `limit=1` form. Every number is a
 * real total from the API; a type neither call could total stays out of `type_totals` (its tab shows "—", #4162),
 * never a made-up zero.
 */
export async function fetchTabCounts(
  get: SearchGet,
  baseParams: Record<string, unknown>,
  selectedTypes: string[],
  extraParams: Record<string, unknown> = {},
): Promise<TabCountsResponse> {
  const types = selectedTypes.filter((t) => !NOT_SEARCH_TYPES.has(t))
  // Nothing to count (only a browse tab is selected): an empty `types` would make the API count every type.
  if (types.length === 0) return { type_totals: {}, total_results: 0 }
  const first = await get({ ...baseParams, ...extraParams, types: types.join(','), limit: 1, page: 1, counts_only: 'true' })
  const totals: Record<string, number | undefined> = { ...(first.type_totals ?? {}) }
  const unserved = new Set(Array.isArray(first.unserved_types) ? first.unserved_types : [])
  const hasPlaceScope = Boolean(baseParams.state || baseParams.city || baseParams.jurisdiction_id)
  // Unscoped `grants` intentionally has no count query (6.7M-row table); never fire a
  // slow fallback limit=1 row fetch just to have the backend omit the total anyway.
  const missing = types.filter(
    (t) => typeof totals[t] !== 'number' && !unserved.has(t) && (t !== 'grants' || hasPlaceScope),
  )
  if (missing.length > 0) {
    try {
      const facets = missing.includes('organizations') ? extraParams : {}
      const second = await get({ ...baseParams, ...facets, types: missing.join(','), limit: 1, page: 1 })
      for (const t of missing) {
        const v = second.type_totals?.[t]
        if (typeof v === 'number') totals[t] = v
      }
    } catch {
      // The counted types still show; the missing ones stay out of type_totals (their tabs show "—", #4162).
    }
  }
  const total_results = Object.values(totals).reduce<number>((sum, v) => sum + (typeof v === 'number' ? v : 0), 0)
  return { ...first, type_totals: totals, total_results }
}
