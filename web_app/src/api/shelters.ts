// Shelter locations for the homelessness story map (#2675): GET /api/homeless-resources/shelter-points.
// Domestic violence shelters are never in the response. No rows means nothing mapped, never stand-in points.
import type { components } from '../lib/api.types'
import api from '../lib/api'

export type ShelterPoints = components['schemas']['ShelterPoints']

/** Every mapped shelter, lean. No `state`: the whole country. */
export async function fetchShelterPoints(params: { state?: string } = {}): Promise<ShelterPoints> {
  const res = await api.get<ShelterPoints>('/homeless-resources/shelter-points', { params: params.state ? { state: params.state } : {} })
  return res.data
}

export type ShelterStates = components['schemas']['ShelterStates']

/** How many shelters are mapped in each state: the points above, counted. */
export async function fetchShelterStates(): Promise<ShelterStates> {
  const res = await api.get<ShelterStates>('/homeless-resources/shelter-states')
  return res.data
}
