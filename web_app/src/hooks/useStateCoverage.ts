import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchRecordedCoverageByState } from '../api/sitesTimeline'

/**
 * Recorded meetings per state (#1693), from one request: GET /api/coverage/recorded-meetings/by-state. Returns a count for
 * each code asked for: the served count, or 0 when the served list (which holds every state with a recorded meeting) has no
 * row for it. When coverage can't be read (request pending or failed, or `available: false`), the map is empty: a state with
 * no count is drawn as before, never as "no recordings".
 */
export function useStateCoverage(codes: readonly string[], enabled = true): Map<string, number> {
  const q = useQuery({
    queryKey: ['coverage', 'recorded-meetings', 'by-state'],
    queryFn: fetchRecordedCoverageByState,
    staleTime: 30 * 60_000,
    retry: 1,
    enabled: enabled && codes.length > 0,
  })
  const key = codes.join(',')
  return useMemo(() => {
    const out = new Map<string, number>()
    const d = q.data
    if (!d || !d.available) return out
    const byCode = new Map(d.states.map((s) => [s.state_code, s.meetings]))
    for (const code of codes) out.set(code, byCode.get(code) ?? 0)
    return out
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q.data, key])
}
