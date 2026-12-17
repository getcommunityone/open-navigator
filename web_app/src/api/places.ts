// Which government a page is about (GET /api/places/lookup, #4204).
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import type { components } from '../lib/api.types'

export type PlaceIdentity = components['schemas']['PlaceIdentity']

/** The place an id (or census geoid) or a state and city name, or null when none matches. */
export async function fetchPlace(by: { jurisdictionId: string } | { state: string; city: string }): Promise<PlaceIdentity | null> {
  const params = 'jurisdictionId' in by ? { jurisdiction_id: by.jurisdictionId } : { state: by.state, city: by.city }
  return withSpan(
    'places.lookup',
    async () => {
      try {
        return (await api.get<PlaceIdentity>('/places/lookup', { params })).data
      } catch (err) {
        if ((err as { response?: { status?: number } })?.response?.status === 404) return null
        throw err
      }
    },
    { 'place.by': 'jurisdictionId' in by ? 'id' : 'name' },
  )
}
