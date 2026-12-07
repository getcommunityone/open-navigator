import api from '../lib/api'

/**
 * License plate reader cameras (#2229): DeFlock on OpenStreetMap (ODbL), from `GET /api/alpr-cameras/points`.
 * Parallel arrays keep the national set (about 148,000 cameras) small: `brand` and `operator` index into
 * `brands` / `operators`, -1 where the camera isn't tagged.
 */
export interface AlprCameraPoints {
  state_code: string | null
  available: boolean
  total: number
  attribution: string
  source_url: string
  license: string
  brands: string[]
  operators: string[]
  ids: string[]
  lat: number[]
  lon: number[]
  brand: number[]
  operator: number[]
}

/** Every listed camera, or one state's. */
export async function fetchAlprCameraPoints(params: { state?: string } = {}): Promise<AlprCameraPoints> {
  const res = await api.get<AlprCameraPoints>('/alpr-cameras/points', { params: params.state ? { state: params.state } : {} })
  return res.data
}

/** Listed cameras per state, with their mean position: the national map's numbered bubbles (#2229). */
export interface AlprCameraStates {
  available: boolean
  total: number
  attribution: string
  states: { state_code: string; state: string | null; cameras: number; latitude: number; longitude: number }[]
}

export async function fetchAlprCameraStates(): Promise<AlprCameraStates> {
  const res = await api.get<AlprCameraStates>('/alpr-cameras/states')
  return res.data
}
