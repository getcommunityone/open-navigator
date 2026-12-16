import api from '../lib/api'

/**
 * Music venues, arenas and parks (#3978) from OpenStreetMap, grouped on the server by kind like the camera and health
 * center layers. `GET /api/entertainment/locations` answers the visible box at a zoom: per grid cell and kind, a count and
 * mean position, or, for a cell holding one place, its name, kind, town and OpenStreetMap link. Until the mart is
 * published it answers `available: false` with no places, never a stand-in dot.
 */
export type LocationKind = 'music_venue' | 'arena_or_stadium' | 'park'

export interface LocationCluster {
  location_kind: LocationKind
  lat: number
  lon: number
  count: number
}

export interface LocationPoint {
  entertainment_location_id: string
  name: string
  location_kind: LocationKind
  kind_label: string
  town: string | null
  state_code: string | null
  source_url: string | null
  lat: number
  lon: number
}

export interface EntertainmentLocations {
  available: boolean
  state_code: string | null
  zoom: number
  total: number
  attribution: string
  attribution_url: string
  coverage_note: string
  clusters: LocationCluster[]
  points: LocationPoint[]
}

/** `bbox` is [west, south, east, north] in degrees. */
export async function fetchEntertainmentLocations(params: { bbox: readonly [number, number, number, number]; zoom: number; state?: string | null }): Promise<EntertainmentLocations> {
  const res = await api.get<EntertainmentLocations>('/entertainment/locations', {
    params: { bbox: params.bbox.join(','), zoom: params.zoom, ...(params.state ? { state: params.state } : {}) },
  })
  return res.data
}
