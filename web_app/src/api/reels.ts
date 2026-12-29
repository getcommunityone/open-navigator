// Ready-to-play clips of meeting decisions (GET /api/reels, #5432).
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type ReelClip = components['schemas']['ReelClip']
export type ReelList = components['schemas']['ReelList']

export interface ReelQuery {
  limit?: number
  offset?: number
  /** A topic slug. An unknown one answers 404. */
  topic?: string
  /** A place's jurisdiction_id. */
  place?: string
  /** A theme as `GET /api/reels/overview` lists it. */
  theme?: string
  /** Two capital letters. */
  state?: string
  /** An event_meeting_id: that meeting's clips, in the order they happened. */
  meeting?: number
  /** Words, 2 to 80 characters: every one is in the clips that come back. */
  q?: string
}

export async function fetchReels({ limit, offset, topic, place, theme, state, meeting, q }: ReelQuery = {}): Promise<ReelList> {
  const { data } = await api.get<ReelList>('/reels', { params: { limit, offset, topic, place, theme, state, meeting, q } })
  return data
}
