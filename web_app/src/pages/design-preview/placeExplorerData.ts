// Census numbers for the place explorer (#2034), read from the same static files as the data explorer
// (/data-explorer/map/us/{year}/{metric}): every value is an American Community Survey 5-year estimate.
//   /data/census-map/manifest.json              metric labels and formats, the geometry vintage, the national values
//   /data/census-map/state_trends.json          every state, every metric, 2009 onward
//   /data/census-map/county_trends_{fips}.json  one state's counties
//   /data/census-map/place_trends_{fips}.json   one state's cities and towns
//   /data/census-map/{vintage}/place_{fips}.geojson  city shapes, used only to tell which county a city sits in
// Nothing here is estimated or filled in: a missing value stays missing and the panel says so.
import { useQuery } from '@tanstack/react-query'
import { fetchStaticJson } from '../../utils/fetchStaticJson'
import type { CensusMetricFormatRow } from '../../utils/censusMapTransforms'

export interface CensusManifest {
  vintage: string
  vintages: string[]
  county_topo_cdn: string
  state_topo_cdn: string
  place_states?: string[]
  metrics: (CensusMetricFormatRow & { slug: string; label: string; format?: string })[]
  national_ref?: Record<string, Record<string, { us?: number | null }>>
}

type Series = Record<string, number | null>
export interface TrendRow {
  NAME: string
  GEOID?: string
  [metric: string]: Series | string | undefined
}

export interface StateTrends {
  vintages: string[]
  by_state: Record<string, TrendRow>
}
export interface AreaTrends {
  vintages: string[]
  byGeoid: Record<string, TrendRow>
}

const STALE = 30 * 60_000

export function useCensusManifest() {
  return useQuery({ queryKey: ['c1-census', 'manifest'], queryFn: () => fetchStaticJson<CensusManifest>('/data/census-map/manifest.json'), staleTime: STALE, retry: 1 })
}
export function useStateTrends() {
  return useQuery({ queryKey: ['c1-census', 'state-trends'], queryFn: () => fetchStaticJson<StateTrends>('/data/census-map/state_trends.json'), staleTime: STALE, retry: 1 })
}
export function useCountyTrends(fips: string | null) {
  return useQuery({
    queryKey: ['c1-census', 'county-trends', fips],
    queryFn: () => fetchStaticJson<AreaTrends>(`/data/census-map/county_trends_${fips}.json`),
    enabled: Boolean(fips),
    staleTime: STALE,
    retry: 1,
  })
}
export function usePlaceTrends(fips: string | null) {
  return useQuery({
    queryKey: ['c1-census', 'place-trends', fips],
    queryFn: () => fetchStaticJson<AreaTrends>(`/data/census-map/place_trends_${fips}.json`),
    enabled: Boolean(fips),
    staleTime: STALE,
    retry: 1,
  })
}
export function useCountyTopology(url: string | undefined, enabled: boolean) {
  return useQuery({
    queryKey: ['c1-census', 'county-topo', url],
    queryFn: async () => {
      const r = await fetch(url!)
      if (!r.ok) throw new Error(`topology ${r.status}`)
      return r.json()
    },
    enabled: Boolean(url) && enabled,
    staleTime: Infinity,
    retry: 1,
  })
}
interface PlaceGeo {
  features: { id?: string; properties: { GEOID: string; NAME: string }; geometry: unknown }[]
}
export function usePlaceShapes(vintage: string | undefined, fips: string | null, enabled: boolean) {
  return useQuery({
    queryKey: ['c1-census', 'place-geo', vintage, fips],
    queryFn: () => fetchStaticJson<PlaceGeo>(`/data/census-map/${vintage}/place_${fips}.geojson`),
    enabled: Boolean(vintage && fips) && enabled,
    staleTime: STALE,
    retry: 1,
  })
}

/** One area's value for a metric and year; null when the survey has none (never interpolated). */
export function valueOf(row: TrendRow | undefined, metric: string, year: string): number | null {
  const s = row?.[metric]
  if (!s || typeof s !== 'object') return null
  const v = (s as Series)[year]
  return typeof v === 'number' && Number.isFinite(v) ? v : null
}

/** The series as [year, value] pairs, skipping years without a value. */
export function seriesOf(row: TrendRow | undefined, metric: string, years: string[]): [string, number][] {
  return years.map((y) => [y, valueOf(row, metric, y)] as [string, number | null]).filter((p): p is [string, number] => p[1] != null)
}

/** 1-based rank (highest first) among the peers that have a value, or null. */
export function rankOf(target: number | null, peers: (number | null)[]): { rank: number; of: number } | null {
  if (target == null) return null
  const vals = peers.filter((v): v is number => v != null)
  return { rank: vals.filter((v) => v > target).length + 1, of: vals.length }
}

export const ordinal = (n: number) => {
  const s = ['th', 'st', 'nd', 'rd']
  const v = n % 100
  return `${n}${s[(v - 20) % 10] || s[v] || s[0]}`
}

/** Strip the Census suffix for display and for matching a geocoded city ("Tuscaloosa city, Alabama" → "Tuscaloosa"). */
export function shortPlaceName(name: string): string {
  return name
    .replace(/,\s*[^,]+$/, '')
    .replace(/\s+(city|town|village|borough|CDP|municipality|city and borough|consolidated government.*|metro government.*|unified government.*)$/i, '')
    .trim()
}

/** The survey year to show for a set of areas: the latest year at or before `year` with any value, else the
 *  earliest after it. City estimates in the served files cover fewer years than states and counties. */
export function nearestYear(rows: (TrendRow | undefined)[], metric: string, year: string): { year: string | null; available: string[] } {
  const ys = new Set<string>()
  for (const r of rows) {
    const s = r?.[metric]
    if (s && typeof s === 'object') for (const [y, v] of Object.entries(s as Series)) if (typeof v === 'number') ys.add(y)
  }
  const available = [...ys].sort()
  const before = available.filter((y) => Number(y) <= Number(year))
  return { year: before.length ? before[before.length - 1]! : available[0] ?? null, available }
}

/** The middle value of a list (for the national view when the national figure isn't published for the year). */
export function median(values: (number | null)[]): number | null {
  const v = values.filter((x): x is number => x != null).sort((a, b) => a - b)
  if (!v.length) return null
  const m = Math.floor(v.length / 2)
  return v.length % 2 ? v[m]! : (v[m - 1]! + v[m]!) / 2
}
