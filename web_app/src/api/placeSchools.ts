// A town's public schools and its older recordings (GET /api/places/{id}/schools and /recordings, #4221).
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import type { components } from '../lib/api.types'

export type PlaceSchools = components['schemas']['PlaceSchools']
export type School = components['schemas']['School']
export type SchoolDistrict = components['schemas']['SchoolDistrict']
export type PlaceRecordings = components['schemas']['PlaceRecordings']

const at = (jurisdictionId: string, what: string) => `/places/${encodeURIComponent(jurisdictionId)}/${what}`

export async function fetchPlaceSchools(jurisdictionId: string): Promise<PlaceSchools> {
  return withSpan('places.schools', async () => (await api.get<PlaceSchools>(at(jurisdictionId, 'schools'))).data, {
    'place.id': jurisdictionId,
  })
}

/** How many public schools we hold for the place, without the list. */
export async function fetchSchoolCount(jurisdictionId: string): Promise<number> {
  return (await api.get<PlaceSchools>(at(jurisdictionId, 'schools'), { params: { summary: true } })).data.total ?? 0
}

/** Every public meeting of the place we hold a recording of, newest first, however old. */
export async function fetchPlaceRecordings(jurisdictionId: string, limit = 20): Promise<PlaceRecordings> {
  return withSpan(
    'places.recordings',
    async () => (await api.get<PlaceRecordings>(at(jurisdictionId, 'recordings'), { params: { limit } })).data,
    { 'place.id': jurisdictionId },
  )
}
