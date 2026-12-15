/**
 * Search ↔ Places handoff (#646): the Places browser link, and when unified search offers it.
 * Design: web_docs/docs/development/search-places-handoff.md. Never an automatic redirect: these only build links.
 */

export interface PlacesBrowseParams {
  q?: string | null
  state?: string | null
  /** Comma list in the API's vocabulary (city, county, state, school_district, ...). Sent to Places as `levels`. */
  jurisdiction_levels?: string | null
}

/** `/jurisdictions` with only the non-empty params; `jurisdiction_levels` goes out as `levels`, the name Places reads. */
export function placesBrowseUrl({ q, state, jurisdiction_levels }: PlacesBrowseParams = {}): string {
  const params = new URLSearchParams()
  const query = (q ?? '').trim()
  const st = (state ?? '').trim()
  const levels = (jurisdiction_levels ?? '')
    .split(',')
    .map((l) => l.trim())
    .filter(Boolean)
    .join(',')
  if (query) params.set('q', query)
  if (st) params.set('state', st)
  if (levels) params.set('levels', levels)
  const qs = params.toString()
  return qs ? `/jurisdictions?${qs}` : '/jurisdictions'
}

export interface PlacesHandoffInput {
  /** The tab on screen. */
  effectiveTab: string
  /** The tab the URL asked for (`?tab=`), even when it has no hits and isn't on screen. */
  requestedTab: string
  selectedTypes: readonly string[]
  /** True when the person narrowed the result types (all types are on by default). */
  typesNarrowed: boolean
  /** The Places leg's hit count from the counts call; undefined until it has answered. */
  jurisdictionsTotal: number | undefined
  q: string
}

/**
 * Which handoff to show, if any:
 * - `banner` ("Browse all places →") on the Places tab, or when the person kept Places in a narrowed type set;
 * - `empty` (names the query) when Places is asked for (its tab, or a narrowed type set) with a query and 0 place hits.
 * With every type on by default, a search that simply finds no places shows nothing, so the link stays a choice.
 */
export function placesHandoffMode(i: PlacesHandoffInput): 'banner' | 'empty' | null {
  if (!i.selectedTypes.includes('jurisdictions')) return null
  const askedForPlaces =
    i.effectiveTab === 'jurisdictions' || i.requestedTab === 'jurisdictions' || i.typesNarrowed
  if (!askedForPlaces) return null
  if (i.jurisdictionsTotal === undefined) return null
  if (i.jurisdictionsTotal === 0) return i.q.trim() ? 'empty' : null
  return 'banner'
}
