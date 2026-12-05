import { useQueries } from '@tanstack/react-query'
import { fetchRecordedCoverage } from '../api/sitesTimeline'

/**
 * Recorded meetings per state (#1693), from GET /api/coverage/recorded-meetings?state=XX, one call per state asked for
 * (the endpoint has no by-state breakdown). Asked only for the states with no meeting on the topic. The query key is the one
 * CoverageLine uses, so a state read twice is fetched once. A state whose count isn't served (or hasn't arrived) is absent
 * from the map: it is drawn as before, never as "no recordings".
 */
export function useStateCoverage(codes: readonly string[], enabled = true): Map<string, number> {
  const results = useQueries({
    queries: codes.map((code) => ({
      queryKey: ['coverage', 'recorded-meetings', code, ''],
      queryFn: () => fetchRecordedCoverage(code, null),
      staleTime: 30 * 60_000,
      retry: 1,
      enabled,
    })),
  })
  const out = new Map<string, number>()
  results.forEach((r, i) => {
    const d = r.data
    if (d && d.available && d.meetings != null) out.set(codes[i]!, d.meetings)
  })
  return out
}
