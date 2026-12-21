import { useQuery } from '@tanstack/react-query'
import {
  fetchPlacePublicSafety,
  fetchPlacePublicSafetyNews,
  fetchPublicSafetyCount,
} from '../api/placePublicSafety'

/** Whether a place's pages get a Public Safety tab (#4225): a count only. */
export function usePublicSafetyCount(jurisdictionId: string | undefined) {
  return useQuery({
    queryKey: ['town', 'public-safety-count', jurisdictionId],
    queryFn: () => fetchPublicSafetyCount(jurisdictionId!),
    enabled: Boolean(jurisdictionId),
    staleTime: 60 * 60_000,
    retry: 1,
  })
}

/** One place's fire and EMS and police stations. */
export function usePlacePublicSafety(jurisdictionId: string | undefined) {
  return useQuery({
    queryKey: ['town', 'public-safety', jurisdictionId],
    queryFn: () => fetchPlacePublicSafety(jurisdictionId!),
    enabled: Boolean(jurisdictionId),
    staleTime: 60 * 60_000,
    retry: 1,
  })
}

/** One place's public-safety news including Jev-classified crime and fire stories (private names withheld, #5009). */
export function usePlacePublicSafetyNews(jurisdictionId: string | undefined) {
  return useQuery({
    queryKey: ['town', 'public-safety-news-v2', jurisdictionId],
    queryFn: () => fetchPlacePublicSafetyNews(jurisdictionId!),
    enabled: Boolean(jurisdictionId),
    staleTime: 30 * 60_000,
    retry: 1,
  })
}
