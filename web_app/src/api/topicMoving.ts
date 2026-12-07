// Where a topic is moving (#2182): GET /api/topics/{topic}/moving.
import api from '../lib/api'

/** Strongest first: a body acted, the public spoke on both sides, it was on an agenda, or it only came up. */
export type MovingStatus = 'acted' | 'active_debate' | 'moving' | 'came_up'

export interface MovingPlace {
  jurisdiction_name: string
  state_code: string | null
  state: string | null
  status: MovingStatus
  /** What the status rests on, in words, with the date. */
  status_basis: string
  meetings: number
  /** ISO date of the latest meeting in the window. */
  latest_date: string | null
  title: string | null
  /** The latest meeting's passage with the topic's words in <mark> (render with highlightSnippet). */
  evidence_passage: string | null
  source_url: string | null
}

export interface TopicMovingResponse {
  topic_id: number | null
  topic_slug: string
  state_code: string | null
  state: string | null
  days: number
  available: boolean
  total_places: number
  counts: Record<MovingStatus, number>
  places: MovingPlace[]
}

export async function fetchTopicMoving(topic: string, stateCode?: string | null, limit = 12): Promise<TopicMovingResponse> {
  const params: Record<string, string | number> = { limit }
  if (stateCode) params.state = stateCode
  const { data } = await api.get<TopicMovingResponse>(`/topics/${encodeURIComponent(topic)}/moving`, { params })
  return data
}
