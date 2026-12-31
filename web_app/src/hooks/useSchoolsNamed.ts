// The public schools a search names (#5832), asked once for the cards over the results and for the words under them.
import { useQuery } from '@tanstack/react-query'
import { useSavedLocation } from '../contexts/LocationContext'
import { fetchSchools, mayNameSchool, SCHOOLS_OFFERED } from '../utils/schoolLookup'

/** `state` and `city`: the place the search is held to; without one, the reader's own place is only listed first. */
export function useSchoolsNamed({ q, state, city, limit = SCHOOLS_OFFERED }: { q: string; state?: string; city?: string; limit?: number }) {
  const reader = useSavedLocation()
  const asked = `${q.trim().toLowerCase()}|${state ?? ''}`
  const nearState = state || reader?.state
  const nearCity = city || (nearState === reader?.state ? reader?.city : undefined)
  return useQuery({
    queryKey: ['search-schools', asked, nearState ?? '', nearCity ?? '', limit],
    queryFn: () => fetchSchools({ q, state, nearState, nearCity, limit }),
    enabled: mayNameSchool(q),
    staleTime: 5 * 60_000,
    // Only the same search's shorter list stays while the longer one loads.
    placeholderData: (previous, query) => (query?.queryKey[1] === asked ? previous : undefined),
  })
}
