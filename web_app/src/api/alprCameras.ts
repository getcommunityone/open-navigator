import api from '../lib/api'

/**
 * License plate reader cameras (#2229): DeFlock on OpenStreetMap (ODbL), clustered on the server (#2308).
 * `GET /api/alpr-cameras/clusters` answers the visible box at a zoom with one feature per grid cell (about 60 px): its
 * camera count and mean position, and, for a cell holding one camera, that camera's id and tags.
 */
export interface AlprCameraCluster {
  lat: number
  lon: number
  count: number
  id: string | null
  brand: string | null
  operator: string | null
  /** Every way a single camera faces, whole degrees from north, as mapped (#2954); null when unmapped or a group. */
  facing?: number[] | null
  mount_type?: string | null
  place_name?: string | null
  county_name?: string | null
  state_code?: string | null
  /** ISO date of DeFlock's newest file that listed it. */
  last_seen?: string | null
  /** #3492: a group's bounds, so a click fits its cameras; null for one camera. */
  west?: number | null
  south?: number | null
  east?: number | null
  north?: number | null
}

export interface AlprCameraClusters {
  state_code: string | null
  available: boolean
  zoom: number
  /** #3492: every camera came back on its own (street level, or few enough cameras in the view). */
  individual?: boolean
  /** #2413: the API's street-level zoom (`INDIVIDUAL_ZOOM` in the route): from here every camera comes back on its own. */
  individual_zoom: number
  total: number
  attribution: string
  source_url: string
  license: string
  clusters: AlprCameraCluster[]
}

/** `bbox` is [west, south, east, north] in degrees. */
export async function fetchAlprCameraClusters(params: { bbox: readonly [number, number, number, number]; zoom: number; state?: string | null }): Promise<AlprCameraClusters> {
  const res = await api.get<AlprCameraClusters>('/alpr-cameras/clusters', {
    params: { bbox: params.bbox.join(','), zoom: params.zoom, ...(params.state ? { state: params.state } : {}) },
  })
  return res.data
}

/** Listed cameras per state, with their mean position and bounds: a state's map opens fitted to its cameras. */
export interface AlprCameraStates {
  available: boolean
  total: number
  attribution: string
  states: { state_code: string; state: string | null; cameras: number; latitude: number; longitude: number; west: number; south: number; east: number; north: number }[]
}

export async function fetchAlprCameraStates(): Promise<AlprCameraStates> {
  const res = await api.get<AlprCameraStates>('/alpr-cameras/states')
  return res.data
}

/** #3492: one row per county in a state: its listed cameras, centre and bounds, for the state map's county bubbles. */
export interface AlprCameraCounty {
  county_geoid: string
  county_name: string | null
  cameras: number
  latitude: number
  longitude: number
  west: number
  south: number
  east: number
  north: number
}

export interface AlprCameraCounties {
  state_code: string | null
  available: boolean
  total: number
  attribution: string
  counties: AlprCameraCounty[]
}

export async function fetchAlprCameraCounties(state: string): Promise<AlprCameraCounties> {
  const res = await api.get<AlprCameraCounties>('/alpr-cameras/counties', { params: { state } })
  return res.data
}
