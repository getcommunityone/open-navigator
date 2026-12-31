// The Topic map of Reels (#5525): one meeting's clips with their themes, places and officials, and every town's counts.
import api from '../lib/api'
import type { components } from '../lib/api.types'
import { REEL_KINDS } from './reels'

export type MeetingMap = components['schemas']['MeetingMap']
export type TownMap = components['schemas']['TownMap']
export type Moment = components['schemas']['Moment']
export type MapOfficial = components['schemas']['MapOfficial']
export type TownCount = components['schemas']['TownCount']
export type ReelsOverview = components['schemas']['ReelsOverview']

/** Null when the meeting has no clip that can be played (404); any other failure throws. */
export async function fetchMeetingMap(meetingId: number): Promise<MeetingMap | null> {
  try {
    const { data } = await api.get<MeetingMap>(`/reels/meetings/${meetingId}`)
    return data
  } catch (error) {
    if ((error as { response?: { status?: number } }).response?.status === 404) return null
    throw error
  }
}

/** One town's decision clips from every meeting (#5710). Null when it has none in these dates (404); any other failure throws. */
export async function fetchTownMap(jurisdictionId: string, since?: string): Promise<TownMap | null> {
  try {
    const { data } = await api.get<TownMap>(`/reels/towns/${encodeURIComponent(jurisdictionId)}`, { params: { since } })
    return data
  } catch (error) {
    if ((error as { response?: { status?: number } }).response?.status === 404) return null
    throw error
  }
}

/** `theme` narrows the total and the towns; `since` (YYYY-MM-DD) and `places` (their ids; none is every town) narrow everything. */
export async function fetchReelsOverview({ theme, since, places = [] }: { theme?: string; since?: string; places?: readonly string[] } = {}): Promise<ReelsOverview> {
  const { data } = await api.get<ReelsOverview>('/reels/overview', { params: { kinds: REEL_KINDS.join(), theme, since, place: places.length > 0 ? places : undefined } })
  return data
}
