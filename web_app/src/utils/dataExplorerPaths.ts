import { MAP_STATE_PARAM, mapCounty, withMapCounty } from './mapDrill'
import { MEETING_PARAM, MEETING_TOPICS } from './meetingTopics'
import { STATE_FIPS_TO_CODE } from './stateFips'

/** Base path for the choropleth map under Data explorer (ACS 5-year static bundle). */
export const DATA_EXPLORER_MAP_BASE = '/data-explorer/map'

/** Scorecard tab (trends + benchmarks). */
export const DATA_EXPLORER_SCORECARD = '/data-explorer/scorecard'

/** Matrix map tab (state tiles + pivot table). */
export const DATA_EXPLORER_MATRIX = '/data-explorer/matrix'

/** Latest Lighthouse scores from bronze (paired with accessibility batches). */
export const DATA_EXPLORER_LIGHTHOUSE_REPORT = '/data-explorer/lighthouse-report'

/** YouTube caption / policy pipeline batch job progress (live from API). */
export const DATA_EXPLORER_BATCH_JOBS = '/data-explorer/batch-jobs'

export function mapPathUs(prefix: string, vintage: string, metric: string, search?: string) {
  const q = search && search.length > 0 ? (search.startsWith('?') ? search : `?${search}`) : ''
  return `${prefix}/us/${vintage}/${metric}${q}`
}

export function mapPathState(prefix: string, stateFips: string, vintage: string, metric: string, search?: string) {
  const q = search && search.length > 0 ? (search.startsWith('?') ? search : `?${search}`) : ''
  return `${prefix}/state/${stateFips}/${vintage}/${metric}${q}`
}

export function mapPathPlace(prefix: string, stateFips: string, vintage: string, metric: string, search?: string) {
  const q = search && search.length > 0 ? (search.startsWith('?') ? search : `?${search}`) : ''
  return `${prefix}/place/${stateFips}/${vintage}/${metric}${q}`
}

/**
 * Rewrite retired `/data-explorer/map-legacy/...` bookmarks to the live `/data-explorer/map/...` routes (#1942).
 * Old `state` and `place` drilldown URLs redirect directly to `/data-explorer/map/us/{vintage}/{metric}` in one hop.
 */
export function resolveMapLegacyRedirect(pathname: string, search = ''): string {
  const q = search && search.length > 0 ? (search.startsWith('?') ? search : `?${search}`) : ''
  const drilldown = pathname.match(/^\/data-explorer\/map-legacy\/(?:state|place)\/[^/]+\/([^/]+)\/([^/]+)\/?$/i)
  if (drilldown) {
    const [, vintage, metric] = drilldown
    return `${DATA_EXPLORER_MAP_BASE}/us/${vintage}/${metric}${q}`
  }
  const rest = pathname.replace(/^\/data-explorer\/map-legacy\/?/i, '').replace(/\/+$/, '')
  return rest ? `${DATA_EXPLORER_MAP_BASE}/${rest}${q}` : `${DATA_EXPLORER_MAP_BASE}${q}`
}

/** Where a plain "explore the map" link opens: household income by county, nationwide. */
export const DATA_EXPLORER_ENTRY = `${DATA_EXPLORER_MAP_BASE}/us/2024/median_household_income`

/**
 * Where "Maps" opens for this reader: local issues first (#5633), what people said at local meetings about the first topic of
 * the list, on their saved place's state (#5597). With none saved, the whole country. The census map is one press away.
 */
export function mapsEntryHref(savedPlace: { state?: string | null } | null | undefined): string {
  const code = (savedPlace?.state ?? '').trim().toUpperCase()
  const local = `${DATA_EXPLORER_ENTRY}?${MEETING_PARAM}=${MEETING_TOPICS[0]!.slug}`
  return Object.values(STATE_FIPS_TO_CODE).includes(code) ? `${local}&${MAP_STATE_PARAM}=${code}` : local
}

/** The same map opened on a town's own county (#5595). A town with no county on record opens on its state. */
export function townMapHref(place: { state_code?: string | null; county_geoid?: string | null }): string {
  const [path, query] = mapsEntryHref({ state: place.state_code }).split('?') as [string, string]
  const params = new URLSearchParams(query)
  const county = mapCounty(new URLSearchParams({ county: place.county_geoid ?? '' }), params.get(MAP_STATE_PARAM))
  return `${path}?${withMapCounty(params, county)}`
}
