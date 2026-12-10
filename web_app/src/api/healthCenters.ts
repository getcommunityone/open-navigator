import api from '../lib/api'

/**
 * HRSA health center sites (#2960), clustered on the server like the camera layer (#2308).
 * `GET /api/health/center-clusters` answers the visible box at a zoom: a count and mean position per grid cell of
 * several sites, and, for a cell holding one site, that site's name, address, phone and website as HRSA publishes them.
 */
export interface HealthCenterCluster {
  lat: number
  lon: number
  count: number
}

export interface HealthCenterPoint {
  resource_id: string
  name: string
  address: string | null
  city: string | null
  state_code: string | null
  zip: string | null
  phone: string | null
  website_url: string | null
  lat: number
  lon: number
}

export interface HealthCenterClusters {
  state_code: string | null
  available: boolean
  zoom: number
  total: number
  attribution: string
  source_url: string
  clusters: HealthCenterCluster[]
  points: HealthCenterPoint[]
}

/** `bbox` is [west, south, east, north] in degrees. */
export async function fetchHealthCenterClusters(params: { bbox: readonly [number, number, number, number]; zoom: number; state?: string | null }): Promise<HealthCenterClusters> {
  const res = await api.get<HealthCenterClusters>('/health/center-clusters', {
    params: { bbox: params.bbox.join(','), zoom: params.zoom, ...(params.state ? { state: params.state } : {}) },
  })
  return res.data
}

/** Mapped sites per state with their bounds: a state's map opens fitted to its sites. */
export interface HealthCenterStates {
  available: boolean
  total: number
  attribution: string
  source_url: string
  states: { state_code: string; centers: number; west: number; south: number; east: number; north: number }[]
}

export async function fetchHealthCenterStates(): Promise<HealthCenterStates> {
  const res = await api.get<HealthCenterStates>('/health/center-states')
  return res.data
}
