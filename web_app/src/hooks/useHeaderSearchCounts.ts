// Live scoped counts for the "Search by type" chips in HeaderSearch (#5884).
// Reads only GET /api/search?counts_only=true (never invents a number; missing/timed-out counts stay omitted).
import { useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import type { LookingFor } from '../components/HeaderSearch'
import type { SearchPlace } from '../utils/searchSection'

export type KindCounts = Partial<Record<Exclude<LookingFor, 'all'>, number>>

interface CountsOnlyResponse {
  type_totals?: Record<string, number | undefined>
  org_type_totals?: Record<string, number | undefined> | null
}

const finiteCount = (value: unknown): number | undefined =>
  typeof value === 'number' && Number.isFinite(value) ? value : undefined

/** Map `/api/search?counts_only=true` payloads onto the 7 HeaderSearch chip ids. */
export function kindCountsFromResponses(
  mainTotals?: Record<string, number | undefined>,
  orgTypeTotals?: Record<string, number | undefined> | null,
  townsTotal?: number,
): KindCounts {
  const out: KindCounts = {}
  const entries: ReadonlyArray<readonly [Exclude<LookingFor, 'all'>, unknown]> = [
    ['officials', mainTotals?.leaders],
    ['meetings', mainTotals?.meetings],
    ['events', mainTotals?.events],
    ['decisions', mainTotals?.decisions],
    ['towns', townsTotal ?? mainTotals?.jurisdictions],
    ['topics', mainTotals?.topics],
    ['nonprofits', orgTypeTotals?.nonprofit],
  ]
  for (const [id, raw] of entries) {
    const n = finiteCount(raw)
    if (n !== undefined) out[id] = n
  }
  return out
}

/** Format a real count for display on a chip, or null when unavailable. */
export function formatKindCount(count?: number): string | null {
  const n = finiteCount(count)
  return n === undefined ? null : n.toLocaleString('en-US')
}

const STALE_MS = 10 * 60_000

async function fetchCounts(params: Record<string, string>, signal?: AbortSignal): Promise<CountsOnlyResponse | null> {
  return (
    await api.get<CountsOnlyResponse>('/search', {
      params: { ...params, limit: '1', counts_only: 'true' },
      signal,
    })
  ).data ?? null
}

/**
 * Fetch real counts for the "Search by type" chips while the search panel is open.
 * `Towns` always uses the unscoped nationwide total so it matches `/search?types=jurisdictions`.
 */
export function useHeaderSearchCounts({ place, enabled }: { place: Partial<SearchPlace>; enabled: boolean }): KindCounts {
  const { stateCode, city, countyFips } = place
  const hasPlace = Boolean(stateCode || city || countyFips)
  const scopeParams: Record<string, string> = {}
  if (stateCode) scopeParams.state = stateCode
  if (countyFips) scopeParams.county_fips = countyFips
  else if (city) scopeParams.city = city
  const scopeKey = [stateCode ?? '', countyFips ?? '', countyFips ? '' : (city ?? '')]

  const main = useQuery({
    queryKey: ['header-search-counts', 'main', ...scopeKey],
    queryFn: ({ signal }) =>
      fetchCounts(
        {
          types: hasPlace
            ? 'leaders,meetings,events,decisions,topics'
            : 'leaders,meetings,events,decisions,jurisdictions,topics',
          ...scopeParams,
        },
        signal,
      ),
    enabled,
    staleTime: STALE_MS,
    retry: 0,
  })

  // Towns always searches nationwide (HeaderSearch ignores place scope for 'towns').
  const towns = useQuery({
    queryKey: ['header-search-counts', 'towns'],
    queryFn: ({ signal }) => fetchCounts({ types: 'jurisdictions' }, signal),
    enabled: enabled && hasPlace,
    staleTime: STALE_MS,
    retry: 0,
  })

  const orgs = useQuery({
    queryKey: ['header-search-counts', 'nonprofits', ...scopeKey],
    queryFn: ({ signal }) => fetchCounts({ types: 'organizations', facets: 'org_type', ...scopeParams }, signal),
    enabled,
    staleTime: STALE_MS,
    retry: 0,
  })

  return kindCountsFromResponses(
    main.data?.type_totals,
    orgs.data?.org_type_totals,
    hasPlace ? towns.data?.type_totals?.jurisdictions : undefined,
  )
}
