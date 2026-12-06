/** Base path for the choropleth map under Data explorer (ACS 5-year static bundle). */
export const DATA_EXPLORER_MAP_BASE = '/data-explorer/map'

/** Scorecard tab (trends + benchmarks). */
export const DATA_EXPLORER_SCORECARD = '/data-explorer/scorecard'

/** Matrix map tab (state tiles + pivot table). */
export const DATA_EXPLORER_MATRIX = '/data-explorer/matrix'

/** Jurisdiction website mapping coverage (NACo / USCM / NCES / GSA + exports). */
export const DATA_EXPLORER_JURISDICTION_QUALITY = '/data-explorer/jurisdiction-quality'

/** Story screens left out because the record is missing or all one clear outcome (#1509). */
export const DATA_EXPLORER_STORY_QUALITY = '/data-explorer/story-quality'

/** Latest Lighthouse scores from bronze (paired with accessibility batches). */
export const DATA_EXPLORER_LIGHTHOUSE_REPORT = '/data-explorer/lighthouse-report'

/** YouTube caption / policy pipeline batch job progress (live from API). */
export const DATA_EXPLORER_BATCH_JOBS = '/data-explorer/batch-jobs'

/** Prefer new prefix; support legacy `/census-map` URLs until removed. */
export function censusMapPathPrefix(pathname: string): string {
  if (pathname.includes(`${DATA_EXPLORER_MAP_BASE}/`) || pathname === DATA_EXPLORER_MAP_BASE) {
    return DATA_EXPLORER_MAP_BASE
  }
  if (pathname.includes('/census-map/') || pathname === '/census-map') {
    return '/census-map'
  }
  return DATA_EXPLORER_MAP_BASE
}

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
