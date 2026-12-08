import { townName, type PlaceLike } from '../stance/countyPlaces'

export interface ScopeMark {
  /** The county (id) that holds the reader's town. */
  county: string
  /** The town's own spot in the map's coordinates, when the town has one. */
  town: { x: number; y: number } | null
}

const norm = (s?: string | null) => (s ?? '').trim().toLowerCase()

/**
 * #2433: where the reader's picked town (`scopeCity`) is on the drilled state's map. The town is the place whose name, as
 * people say it ("Tuscaloosa", not "Tuscaloosa city"), is the city; its county is the one that holds it. A town with no spot
 * of its own (no coordinates) still marks its county. With no city, or none found in this state's places, nothing is marked.
 */
export function scopeMark<P extends PlaceLike>(
  scopeCity: string | null | undefined,
  byCounty: ReadonlyMap<string, readonly P[]>,
  rings: readonly { x: number; y: number; place: P; county: string }[],
): ScopeMark | null {
  const want = norm(scopeCity)
  if (!want) return null
  const isTown = (p: P) => p.jurisdiction_type !== 'county' && p.jurisdiction_type !== 'school_district' && norm(townName(p)) === want
  const ring = rings.find((g) => isTown(g.place))
  if (ring) return { county: ring.county, town: { x: ring.x, y: ring.y } }
  for (const [county, ps] of byCounty) if (ps.some(isTown)) return { county, town: null }
  return null
}
