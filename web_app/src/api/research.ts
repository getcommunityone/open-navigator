// The research we use or cite (#4762): GET /api/research. Types are the generated API types.
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type ResearchCatalogue = components['schemas']['ResearchCatalogue']
export type ResearchWork = components['schemas']['ResearchWork']

export async function fetchResearch(): Promise<ResearchCatalogue> {
  return (await api.get<ResearchCatalogue>('/research')).data
}
