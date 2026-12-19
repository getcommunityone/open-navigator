// Every decided item recorded for a place (GET /api/places/{id}/decisions, #3354).
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type PlaceDecisionFilter = 'all' | 'close'
export type PlaceDecisionItem = components['schemas']['PlaceDecisionItem']
export type PlaceDecisionsResponse = components['schemas']['PlaceDecisionsResponse']

export async function fetchPlaceDecisions(
  jurisdictionId: string,
  filter: PlaceDecisionFilter = 'all',
  limit = 50,
): Promise<PlaceDecisionsResponse> {
  const { data } = await api.get<PlaceDecisionsResponse>(
    `/places/${encodeURIComponent(jurisdictionId)}/decisions`,
    { params: { filter, limit } },
  )
  return data
}
