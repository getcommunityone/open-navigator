// Ready-to-play clips of meeting decisions (GET /api/reels, #5432).
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type ReelClip = components['schemas']['ReelClip']
export type ReelList = components['schemas']['ReelList']
export type ReelTopic = components['schemas']['ReelTopic']

/** The kinds of clip our pages ask for. Home, Reels and the Topic map all send these, so they count the same clips (#5698). */
export const REEL_KINDS: readonly ReelClip['kind'][] = ['decision', 'topic']

export interface ReelQuery {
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
  /** A first meeting date, YYYY-MM-DD: only meetings on or after it. */
  since?: string
  /** Words, 2 to 80 characters: every one is in the clips that come back. */
  q?: string
  /** A 15-digit 2020 Census block GEOID. */
  block?: string
  /** A 12-digit Census block group GEOID. */
  block_group?: string
  /** An 11-digit Census tract GEOID. */
  tract?: string
  /** Widen through parent Census areas (and place, if given) when narrower levels have no clips. */
  fallback?: boolean
}

export async function fetchReels({
  limit,
  offset,
  topic,
  place,
  theme,
  state,
  meeting,
  since,
  q,
  block,
  block_group,
  tract,
  fallback,
}: ReelQuery = {}): Promise<ReelList> {
  // One meeting's list is its decisions, as its Topic map counts them, so "Play all" plays the number it says.
  const kinds = (meeting === undefined ? REEL_KINDS : ['decision']).join()
  const { data } = await api.get<ReelList>('/reels', {
    params: { kinds, limit, offset, topic, place, theme, state, meeting, since, q, block, block_group, tract, fallback },
  })
  return data
}
