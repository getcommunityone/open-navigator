// How a place's officials voted, from the government's own record (GET /api/places/{id}/official-votes, #5632).
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type OfficialVoteItem = components['schemas']['OfficialVoteItem']
export type OfficialVotesResponse = components['schemas']['OfficialVotesResponse']

export async function fetchOfficialVotes(jurisdictionId: string, topic: string | null, limit: number): Promise<OfficialVotesResponse> {
  const { data } = await api.get<OfficialVotesResponse>(`/places/${encodeURIComponent(jurisdictionId)}/official-votes`, {
    params: { limit, ...(topic ? { topic } : {}) },
  })
  return data
}
