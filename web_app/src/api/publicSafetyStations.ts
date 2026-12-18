import api from '../lib/api'
import type { components } from '../lib/api.types'

/**
 * Fire and EMS stations and police stations from the USGS National Structures Dataset (#4220), clustered on the server like
 * the health center layer. `GET /api/public-safety/station-clusters` answers the visible box at a zoom; a cell of one
 * station carries that station's name, address and the date USGS last updated it. The source has no phone numbers.
 */
export type StationKind = 'fire_ems' | 'police'
export type StationClusters = components['schemas']['StationClusters']
export type StationPoint = components['schemas']['StationPoint']
export type StationStateCounts = components['schemas']['StationStateCounts']

/** `bbox` is [west, south, east, north] in degrees. */
export async function fetchStationClusters(params: { kind: StationKind; bbox: readonly [number, number, number, number]; zoom: number; state?: string | null }): Promise<StationClusters> {
  const res = await api.get<StationClusters>('/public-safety/station-clusters', {
    params: { kind: params.kind, bbox: params.bbox.join(','), zoom: params.zoom, ...(params.state ? { state: params.state } : {}) },
  })
  return res.data
}

/** Mapped stations per state with their bounds: a state's map opens fitted to its stations. */
export async function fetchStationStates(kind: StationKind): Promise<StationStateCounts> {
  const res = await api.get<StationStateCounts>('/public-safety/station-states', { params: { kind } })
  return res.data
}
