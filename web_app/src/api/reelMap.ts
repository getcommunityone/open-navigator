// The Topic map of Reels (#5525): one meeting's clips with their themes, places and officials, and every town's counts.
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type MeetingMap = components['schemas']['MeetingMap']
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

export async function fetchReelsOverview(): Promise<ReelsOverview> {
  const { data } = await api.get<ReelsOverview>('/reels/overview')
  return data
}
