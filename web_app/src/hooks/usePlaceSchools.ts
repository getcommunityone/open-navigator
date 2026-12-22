import { useQuery } from '@tanstack/react-query'
import { fetchPlaceRecordings, fetchPlaceSchools, fetchSchoolCount } from '../api/placeSchools'

/** Whether a place's pages get a Schools tab: a count, since a big county's list is long. */
export function useSchoolCount(jurisdictionId: string | undefined) {
  return useQuery({
    queryKey: ['town', 'school-count', jurisdictionId],
    queryFn: () => fetchSchoolCount(jurisdictionId!),
    enabled: Boolean(jurisdictionId),
    staleTime: 60 * 60_000,
    retry: 1,
  })
}

/** One place's schools and the districts that run them. */
export function usePlaceSchools(jurisdictionId: string | undefined) {
  return useQuery({
    queryKey: ['town', 'schools', jurisdictionId],
    queryFn: () => fetchPlaceSchools(jurisdictionId!),
    enabled: Boolean(jurisdictionId),
    staleTime: 60 * 60_000,
    retry: 1,
  })
}

/** Older recordings, asked for only when a place has no recent meetings to show. */
export function usePlaceRecordings(jurisdictionId: string, enabled: boolean, limit?: number) {
  return useQuery({
    queryKey: ['town', 'recordings', jurisdictionId, limit ?? null],
    queryFn: () => fetchPlaceRecordings(jurisdictionId, limit),
    enabled,
    staleTime: 10 * 60_000,
    retry: 1,
  })
}
