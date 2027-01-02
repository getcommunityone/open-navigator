// Ready-to-play clips of meeting decisions (GET /api/reels, #5432).
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type ReelClip = components['schemas']['ReelClip']
export type ReelList = components['schemas']['ReelList']
export type ReelTopic = components['schemas']['ReelTopic']

/** The kinds of clip our pages ask for. Home, Reels and the Topic map all send these, so they count the same clips (#5698, #5959). */
export const REEL_KINDS: readonly ReelClip['kind'][] = ['decision', 'topic', 'viral', 'side']

export interface ReelQuery {
  /** Override the clip kinds asked for (e.g. ['viral']). */
  kinds?: readonly ReelClip['kind'][]
  /** Optional viral discovery category slug (#5959). */
  viralCategory?: string
  limit?: number
  offset?: number
  /** A topic slug. An unknown one answers 404. */
  topic?: string
  /** A place's jurisdiction_id, or several: the clips of any of them. */
  place?: string | readonly string[]
  /** A theme as `GET /api/reels/overview` lists it. */
  theme?: string
  /** Two capital letters. */
  state?: string
  /** An event_meeting_id: that meeting's clips, in the order they happened. */
  meeting?: number
  /** A pair_id: the two sides of one decision (#6095). */
  pair?: string
  /** A first meeting date, YYYY-MM-DD: only meetings on or after it. */
  since?: string
  /** Words, 2 to 80 characters: every one is in the clips that come back. */
  q?: string
}

/** `level`: the area the clips are from, null when no area has one. `levels`: those that can be asked for, narrowest first. */
export type NearReelList = components['schemas']['ReelsNear']
export type NearReelQuery = Partial<components['schemas']['ReelsNearRequest']>
export type ReelLevelTotal = NonNullable<NearReelList['levels']>[number]
/** "block_group" is never a word on the page: it is part of the reader's neighborhood. */
export type ReelLevel = ReelLevelTotal['level']

/** Clips near the reader's saved area (#5841). The area is in the body, never the address or a log. */
export async function fetchReelsNear(near: NearReelQuery): Promise<NearReelList> {
  const { data } = await api.post<NearReelList>('/reels/near', near)
  return data
}

export async function fetchReels({
  kinds: askedKinds,
  viralCategory,
  limit,
  offset,
  topic,
  place,
  theme,
  state,
  meeting,
  pair,
  since,
  q,
}: ReelQuery = {}): Promise<ReelList> {
  // One meeting's list is its decisions, as its Topic map counts them, so "Play all" plays the number it says.
  const kinds = (askedKinds ?? (meeting === undefined ? REEL_KINDS : ['decision'])).join()
  const { data } = await api.get<ReelList>('/reels', {
    params: { kinds, viral_category: viralCategory, limit, offset, topic, place, theme, state, meeting, pair, since, q },
  })
  return data
}

/** One clip by its id (#5998). Null when we don't serve it, or the address holds no clip's id; a failed load throws. */
export async function fetchReel(id: string): Promise<ReelClip | null> {
  try {
    const { data } = await api.get<ReelClip>(`/reels/${encodeURIComponent(id)}`)
    return data
  } catch (error) {
    const status = (error as { response?: { status?: number } }).response?.status
    if (status === 404 || status === 422) return null
    throw error
  }
}
