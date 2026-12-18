import api from '../lib/api'

/**
 * Care locations (#3128): HRSA health center sites (#2960) and HIFLD hospitals, clustered on the server like the camera
 * layer (#2308). `GET /api/health/center-clusters` answers the visible box at a zoom, for the kinds asked: a count and
 * mean position per grid cell of several sites of one kind, and, for a cell holding one site, that site's name, address,
 * phone and website as its source publishes them.
 */
export type CareKind = 'health_center' | 'hospital'
/** The kinds the Care locations layer draws, in legend order. */
export const CARE_KINDS: readonly CareKind[] = ['health_center', 'hospital']

export interface HealthCenterCluster {
  kind?: CareKind
  lat: number
  lon: number
  count: number
}

export interface HealthCenterPoint {
  resource_id: string
  kind?: CareKind
  source?: string | null
  name: string
  address: string | null
  city: string | null
  state_code: string | null
  zip: string | null
  phone: string | null
  website_url: string | null
  lat: number
  lon: number
  /** Hospitals only (#3136): CMS OP-18b, the median minutes in the emergency department before going home, over the
   *  period named. Null or absent when CMS reports no figure: never shown as zero. */
  ed_median_minutes?: number | null
  ed_period_start?: string | null
  ed_period_end?: string | null
}

export interface HealthCenterClusters {
  state_code: string | null
  available: boolean
  zoom: number
  total: number
  attribution: string
  source_url: string
  kinds?: CareKind[]
  ed_attribution?: string | null
  ed_source_url?: string | null
  clusters: HealthCenterCluster[]
  points: HealthCenterPoint[]
}

/** `bbox` is [west, south, east, north] in degrees. */
export async function fetchHealthCenterClusters(params: { bbox: readonly [number, number, number, number]; zoom: number; state?: string | null; kinds?: readonly CareKind[] }): Promise<HealthCenterClusters> {
  const res = await api.get<HealthCenterClusters>('/health/center-clusters', {
    params: { bbox: params.bbox.join(','), zoom: params.zoom, ...(params.state ? { state: params.state } : {}), ...(params.kinds?.length ? { kinds: params.kinds.join(',') } : {}) },
  })
  return res.data
}

/** Mapped health centers and hospitals per state with their bounds: a state's map opens fitted to its sites. */
export interface HealthCenterStates {
  available: boolean
  total: number
  /** Absent or 0 before the server publishes care locations (#3128). */
  hospitals_total?: number
  attribution: string
  source_url: string
  states: { state_code: string; centers: number; hospitals?: number; west: number; south: number; east: number; north: number }[]
}

export async function fetchHealthCenterStates(): Promise<HealthCenterStates> {
  const res = await api.get<HealthCenterStates>('/health/center-states')
  return res.data
}
