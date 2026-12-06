import { feature } from 'topojson-client'
import { geoCentroid, geoContains } from 'd3-geo'
import type { Feature, FeatureCollection, Geometry } from 'geojson'
import { STATE_FIPS_TO_CODE } from '../../../utils/stateFips'
import { mentionsPlace } from './quotes'

export const CODE_TO_FIPS: Record<string, string> = Object.fromEntries(
  Object.entries(STATE_FIPS_TO_CODE).map(([fips, code]) => [code, fips]),
)

export const STATE_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/states-10m.json'
export const COUNTY_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/counties-10m.json'

export interface CensusMetric {
  slug: string
  label: string
  format: string
}

export interface CensusManifest {
  vintage: string
  state_topo_cdn?: string
  county_topo_cdn: string
  metrics: CensusMetric[]
  paths: { place_geojson: string }
}

export interface TrendFile {
  vintages?: string[]
  by_state?: Record<string, Record<string, unknown>>
  byGeoid?: Record<string, Record<string, unknown>>
}

type TopologyLike = { objects: Record<string, object> }

export function fipsOf(stateCode: string | null): string | null {
  if (!stateCode) return null
  return CODE_TO_FIPS[stateCode] ?? null
}

export function seriesValue(row: Record<string, unknown> | undefined, slug: string, year: string): number | null {
  if (!row) return null
  const series = row[slug]
  if (!series || typeof series !== 'object' || Array.isArray(series)) return null
  const raw = (series as Record<string, unknown>)[year]
  const n = typeof raw === 'number' ? raw : typeof raw === 'string' ? Number(raw) : NaN
  return Number.isFinite(n) ? n : null
}

export function rowName(row: Record<string, unknown> | undefined): string {
  const name = row?.NAME
  return typeof name === 'string' ? name : ''
}

/** "Tuscaloosa city, Alabama" → "Tuscaloosa". */
export function shortPlaceName(name: string): string {
  return name.replace(/,.*$/, '').replace(/\s+(city|town|village|borough|cdp)$/i, '').trim()
}

export function featuresFromTopo(topo: TopologyLike, objectName: string): Feature<Geometry>[] {
  const obj = topo.objects[objectName]
  if (!obj) return []
  const collection = feature(topo as never, obj as never) as unknown as FeatureCollection
  return collection.features ?? []
}

const CITY_YEARS = ['2009', '2010', '2011', '2012', '2022']

/** City estimates exist only for those years. Returns the year actually drawn. */
export function cityShownYear(chosen: string, yearsWithValues: string[]): { year: string; note: string | null } {
  const present = CITY_YEARS.filter((year) => yearsWithValues.includes(year))
  if (present.includes(chosen)) return { year: chosen, note: null }
  if (!present.length) return { year: chosen, note: 'No city figure is on record for this measure.' }
  const target = Number(chosen)
  let best = present[0]!
  let distance = Infinity
  for (const year of present) {
    const gap = Math.abs(Number(year) - target)
    if (gap < distance) {
      distance = gap
      best = year
    }
  }
  return {
    year: best,
    note: `City figures exist for 2009–2012 and 2022, so this shows ${best}.`,
  }
}

export function median(values: number[]): number | null {
  if (!values.length) return null
  const sorted = [...values].sort((a, b) => a - b)
  const mid = Math.floor(sorted.length / 2)
  if (sorted.length % 2 === 1) return sorted[mid]!
  return (sorted[mid - 1]! + sorted[mid]!) / 2
}

/**
 * County for an address: the city shape that contains the point (or matches the
 * city name), then the county whose outline contains that city's center.
 * The street address is not returned or stored.
 */
export async function countyForAddress(
  stateCode: string,
  city: string | null,
  lon: number,
  lat: number,
  vintage = '2022',
): Promise<string | null> {
  const fips = fipsOf(stateCode)
  if (!fips || !Number.isFinite(lon) || !Number.isFinite(lat)) return null
  const [placesRes, countiesRes] = await Promise.all([
    fetch(`/data/census-map/${vintage}/place_${fips}.geojson`),
    fetch(COUNTY_TOPO),
  ])
  if (!countiesRes.ok) return null
  const counties = featuresFromTopo((await countiesRes.json()) as TopologyLike, 'counties').filter((item) =>
    String(item.id ?? '').padStart(5, '0').startsWith(fips),
  )
  let point: [number, number] = [lon, lat]
  if (placesRes.ok) {
    const collection = (await placesRes.json()) as FeatureCollection
    const named = city
      ? collection.features.find((item) => mentionsPlace(shortPlaceName(String(item.properties?.NAME ?? item.properties?.name ?? '')), city))
      : undefined
    const containing = collection.features.find((item) => geoContains(item as never, [lon, lat]))
    const placeFeature = containing ?? named
    if (placeFeature) {
      const center = geoCentroid(placeFeature as never)
      if (Number.isFinite(center[0]) && Number.isFinite(center[1])) point = [center[0]!, center[1]!]
    }
  }
  const hit = counties.find((item) => geoContains(item as never, point))
  return hit ? String(hit.id).padStart(5, '0') : null
}
