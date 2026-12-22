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

export interface PublicSafetyNewsItem {
  news_item_id: string
  topic_slug: string
  title: string
  url: string
  publisher: string | null
  story_at: string | null
  topic_confidence?: number | null
  is_serious_public_safety_p?: number | null
  is_policy_or_budget_p?: number | null
  severity_score?: number | null
  source_layer: string
}

export interface PublicSafetyNewsResponse {
  items: PublicSafetyNewsItem[]
  total: number
  withheld_private_names: number
}

/** Public-safety news (including Jev-classified crime and fire items with private names withheld, #5009). */
export async function fetchPlacePublicSafetyNews(jurisdictionId: string, limit = 16): Promise<PublicSafetyNewsResponse> {
  return withSpan(
    'places.public_safety_news',
    async () => (await api.get<PublicSafetyNewsResponse>(`${at(jurisdictionId)}-news`, { params: { limit } })).data,
    { 'place.id': jurisdictionId },
  )
}
