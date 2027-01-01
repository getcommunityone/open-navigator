/**
 * The neighborhood a signed-in reader follows (#4216): `/me/neighborhood` (`api/routes/my_neighborhood.py`).
 *
 * The only thing sent or saved is the Census block group `POST /near-home` gave back. The location is never sent here.
 */
import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { track } from './analytics'
import api from './api'
import type { components } from './api.types'

export type Neighborhood = components['schemas']['Neighborhood']

export const NEIGHBORHOOD_URL = '/me/neighborhood'
/** `userId` keeps one reader's area from another who signs in on the same page. */
export const neighborhoodKey = (userId: number | null | undefined, kinds?: 'decision' | 'none') =>
  ['me', 'neighborhood', userId ?? null, ...(kinds ? [kinds] : [])] as const

export function useMyNeighborhood(userId: number | null | undefined, kinds?: 'decision' | 'none') {
  return useQuery({
    queryKey: neighborhoodKey(userId, kinds),
    queryFn: async () =>
      (await api.get<Neighborhood>(kinds ? `${NEIGHBORHOOD_URL}?kinds=${kinds}` : NEIGHBORHOOD_URL)).data,
    enabled: userId != null,
    retry: false,
    staleTime: 5 * 60_000,
  })
}

/**
 * Home reads two copies of its own: the area alone, and the area's decisions. Forget both, so Home never shows the old area
 * while the new one loads.
 */
export const forgetDecisions = (qc: QueryClient, userId: number | null | undefined) => {
  for (const kinds of ['none', 'decision'] as const) qc.removeQueries({ queryKey: neighborhoodKey(userId, kinds) })
}

/** Follow the area. `follow` is counted only once the server has saved it, with the kind and never the area. */
export function useFollowNeighborhood(userId: number | null | undefined) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async (block_group_geoid: string) => (await api.put<Neighborhood>(NEIGHBORHOOD_URL, { block_group_geoid })).data,
    onSuccess: (saved) => {
      track('follow', { content_type: 'neighborhood' })
      qc.setQueryData(neighborhoodKey(userId), saved)
      forgetDecisions(qc, userId)
      // The save doesn't list what is near, so read that now, ready for the next visit to the page.
      void qc.invalidateQueries({ queryKey: neighborhoodKey(userId) })
    },
  })
}

export function useStopNeighborhood(userId: number | null | undefined) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async () => (await api.post<Neighborhood>(`${NEIGHBORHOOD_URL}/stop`)).data,
    onSuccess: (gone) => {
      qc.setQueryData(neighborhoodKey(userId), gone)
      forgetDecisions(qc, userId)
      void qc.invalidateQueries({ queryKey: neighborhoodKey(userId) })
    },
  })
}
