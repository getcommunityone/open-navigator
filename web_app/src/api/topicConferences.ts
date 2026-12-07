// Conferences on a topic (#2189): GET /api/topics/{topic}/conferences.
import api from '../lib/api'

export interface Conference {
  conference_id: string
  conference_name: string
  organizer_name: string | null
  /** ISO dates. */
  start_date: string | null
  end_date: string | null
  venue_name: string | null
  city: string | null
  state_code: string | null
  state: string | null
  /** 'national' or 'state'. */
  scope: string | null
  latitude: number | null
  longitude: number | null
  /** The organizer's own page. */
  website_url: string | null
  /** The list it was read from (CoC Alliance), credited on every row. */
  source_url: string
  source_name: string
}

export interface TopicConferencesResponse {
  topic_id: number | null
  topic_slug: string
  state_code: string | null
  state: string | null
  available: boolean
  total: number
  /** Names of conferences with no coordinates (city not posted). */
  unmapped: string[]
  conferences: Conference[]
  source_name: string | null
  source_url: string | null
  last_updated: string | null
}

export async function fetchTopicConferences(topic: string, stateCode?: string | null): Promise<TopicConferencesResponse> {
  const params: Record<string, string> = {}
  if (stateCode) params.state = stateCode
  const { data } = await api.get<TopicConferencesResponse>(`/topics/${encodeURIComponent(topic)}/conferences`, { params })
  return data
}
