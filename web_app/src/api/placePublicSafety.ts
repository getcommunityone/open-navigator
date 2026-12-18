// A town's fire and EMS and police stations (GET /api/places/{id}/public-safety, #4225).
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import type { components } from '../lib/api.types'

export type PlacePublicSafety = components['schemas']['PlacePublicSafety']
export type SafetyStation = components['schemas']['SafetyStation']

const at = (jurisdictionId: string) => `/places/${encodeURIComponent(jurisdictionId)}/public-safety`

export async function fetchPlacePublicSafety(jurisdictionId: string): Promise<PlacePublicSafety> {
  return withSpan('places.public_safety', async () => (await api.get<PlacePublicSafety>(at(jurisdictionId))).data, {
    'place.id': jurisdictionId,
  })
}

/** How many stations we hold for the place, without the list. */
export async function fetchPublicSafetyCount(jurisdictionId: string): Promise<number> {
  return (await api.get<PlacePublicSafety>(at(jurisdictionId), { params: { summary: true } })).data.total ?? 0
}
