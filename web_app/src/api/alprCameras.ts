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
