import { useQuery } from '@tanstack/react-query'
import { fetchPlaceEvents } from '../api/localEvents'

/** One place's upcoming events. The town's tabs, front page and Events tab share this one request. */
export function usePlaceEvents(jurisdictionId: string | undefined) {
  return useQuery({
    queryKey: ['town', 'events', jurisdictionId],
    queryFn: () => fetchPlaceEvents(jurisdictionId!),
    enabled: Boolean(jurisdictionId),
    staleTime: 30 * 60_000,
    retry: 1,
  })
}
