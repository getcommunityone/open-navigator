import api from '../lib/api'
import type { components } from '../lib/api.types'

/**
 * Deadly road crashes (#4022) from NHTSA's Fatality Analysis Reporting System, clustered on the server like the health
 * center layer (#2960). `GET /api/traffic-safety/crash-clusters` answers the visible box at a zoom: a count and mean
 * position per grid cell of several crashes and, for a cell holding one, where it was, the month and year, and how many
 * people died. Nothing about who was in a crash is served.
 */
export interface CrashCluster {
  lat: number
  lon: number
  count: number
}

export interface CrashPoint {
  fatal_crash_id: string
  year: string
  month: number | null
  deaths: number
  involved_nonmotorist: boolean | null
  road_name: string | null
  city_name: string | null
  county_name: string | null
  state_code: string
  lat: number
  lon: number
}

export interface CrashClusters {
  state_code: string | null
  available: boolean
  zoom: number
  total: number
  attribution: string
  source_url: string
  clusters: CrashCluster[]
  points: CrashPoint[]
}

/** `bbox` is [west, south, east, north] in degrees. */
export async function fetchCrashClusters(params: { bbox: readonly [number, number, number, number]; zoom: number; state?: string | null }): Promise<CrashClusters> {
  const res = await api.get<CrashClusters>('/traffic-safety/crash-clusters', {
    params: { bbox: params.bbox.join(','), zoom: params.zoom, ...(params.state ? { state: params.state } : {}) },
  })
  return res.data
}

/** Mapped crashes per state, the people who died in them, and their bounds, with the years covered. */
export interface CrashStates {
  available: boolean
  crashes: number
  deaths: number
  first_year: string | null
  last_year: string | null
  /** NHTSA's newest year, while its numbers can still change. */
  provisional_year: string | null
  attribution: string
  source_url: string
  states: { state_code: string; crashes: number; deaths: number; west: number; south: number; east: number; north: number }[]
}

export async function fetchCrashStates(): Promise<CrashStates> {
  const res = await api.get<CrashStates>('/traffic-safety/crash-states')
  return res.data
}

/** One town's deadly crashes by road, for the topic site's "One street" page (#5260). */
export type StreetCrashes = components['schemas']['StreetCrashes']
export type StreetRoad = components['schemas']['StreetRoad']

export async function fetchCrashStreets(state: string, city: string): Promise<StreetCrashes> {
  const res = await api.get<StreetCrashes>('/traffic-safety/streets', { params: { state, city } })
  return res.data
}
