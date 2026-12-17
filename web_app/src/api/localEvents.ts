// Things to go to in a place (GET /api/events and /api/places/{id}/events, #4223).
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import type { components } from '../lib/api.types'

export type LocalEvent = components['schemas']['LocalEvent']
export type LocalEvents = components['schemas']['LocalEvents']

/** One place's upcoming events, soonest first. Empty means we hold none, not that none are happening. */
export async function fetchPlaceEvents(jurisdictionId: string): Promise<LocalEvents> {
  return withSpan(
    'local_events.place',
    async () => (await api.get<LocalEvents>(`/places/${encodeURIComponent(jurisdictionId)}/events`)).data,
    { 'place.id': jurisdictionId },
  )
}

/** Upcoming events in a town, a state, or everywhere we hold them. */
export async function fetchEvents(scope: { state?: string | null; city?: string | null } = {}): Promise<LocalEvents> {
  const params = { state: scope.state ?? undefined, city: scope.city ?? undefined, limit: 200 }
  return withSpan('local_events.list', async () => (await api.get<LocalEvents>('/events', { params })).data, {
    'place.state': scope.state ?? '',
  })
}
