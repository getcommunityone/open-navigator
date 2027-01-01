// Why a place's land-use requests get approved or denied (GET /api/places/{id}/request-arguments, #6019).
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type RequestArgumentsResponse = components['schemas']['RequestArgumentsResponse']
export type RequestArgument = components['schemas']['RequestArgument']

export async function fetchRequestArguments(jurisdictionId: string): Promise<RequestArgumentsResponse> {
  const { data } = await api.get<RequestArgumentsResponse>(`/places/${encodeURIComponent(jurisdictionId)}/request-arguments`)
  return data
}
