// The Places page's filters (#4145). The URL is the only place they are kept, so the filter chips, the list, the count and
// the page can't disagree, and a link or the back button restores them all.

export const PLACE_LEVEL_IDS = ['city', 'county', 'state', 'school_district', 'special_district', 'town', 'village'] as const

/** The minimum population choices. Any other `?min_population=` is ignored. */
export const MIN_POPULATIONS = [10_000, 50_000, 100_000, 500_000, 1_000_000] as const

export interface PlacesFilters {
  q: string
  state: string
  city: string
  county: string
  geoid: string
  levels: string[]
  /** #2873: Census special-district function code, only with the Special Districts level. */
  districtFunction: string
  /** #2927: a county's jurisdiction_id, only with the Special Districts level. */
  districtCounty: string
  /** 0 = any size. */
  minPopulation: number
  hasWebsite: boolean
  page: number
}

export const NO_PLACES_FILTERS: PlacesFilters = {
  q: '',
  state: '',
  city: '',
  county: '',
  geoid: '',
  levels: [],
  districtFunction: '',
  districtCounty: '',
  minPopulation: 0,
  hasWebsite: false,
  page: 1,
}

export function readPlacesFilters(p: URLSearchParams): PlacesFilters {
  const levels = (p.get('levels') ?? '').split(',').filter((l) => (PLACE_LEVEL_IDS as readonly string[]).includes(l))
  const min = Number(p.get('min_population'))
  const page = Number.parseInt(p.get('page') ?? '1', 10)
  return {
    q: p.get('q') ?? '',
    state: p.get('state') ?? '',
    city: p.get('city') ?? '',
    county: p.get('county') ?? '',
    geoid: p.get('geoid') ?? '',
    levels,
    districtFunction: p.get('function') ?? '',
    districtCounty: p.get('district_county') ?? '',
    minPopulation: (MIN_POPULATIONS as readonly number[]).includes(min) ? min : 0,
    hasWebsite: p.get('has_website') === 'true',
    page: page > 0 ? page : 1,
  }
}

/** The URL for a set of filters; a filter that is off is left out. District filters go when Special Districts goes. */
export function writePlacesFilters(f: PlacesFilters): URLSearchParams {
  const p = new URLSearchParams()
  const districts = f.levels.includes('special_district')
  if (f.q.trim()) p.set('q', f.q)
  if (f.state) p.set('state', f.state)
  if (f.city) p.set('city', f.city)
  if (f.county) p.set('county', f.county)
  if (f.geoid) p.set('geoid', f.geoid)
  if (f.levels.length) p.set('levels', f.levels.join(','))
  if (f.districtFunction && districts) p.set('function', f.districtFunction)
  if (f.districtCounty && districts) p.set('district_county', f.districtCounty)
  if (f.minPopulation) p.set('min_population', String(f.minPopulation))
  if (f.hasWebsite) p.set('has_website', 'true')
  if (f.page > 1) p.set('page', String(f.page))
  return p
}

/** True when any filter narrows the list (the search text is not a filter). */
export function hasPlacesFilter(f: PlacesFilters): boolean {
  return Boolean(f.state || f.city || f.county || f.geoid || f.levels.length || f.minPopulation || f.hasWebsite)
}

/** The page numbers to show: at most 5, around the current page. */
export function pageWindow(current: number, totalPages: number): number[] {
  const size = Math.min(5, totalPages)
  const first = Math.max(1, Math.min(current - 2, totalPages - size + 1))
  return Array.from({ length: size }, (_, i) => first + i)
}
