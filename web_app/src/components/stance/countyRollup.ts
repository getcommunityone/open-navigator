/**
 * #2916: a town's meetings count toward the county it lies in. The county comes from the API (`county_geoid`: a county
 * government is its own county; a city or town comes from the containing-county crosswalk, one row per government, so a
 * consolidated city-county is counted once). Only a government the API gave no county (a school district, a place the
 * crosswalk lacks) is placed by its coordinates. Pure: the geometry lookup is passed in.
 */
export interface RollPlace {
  jurisdiction_type?: string | null
  geoid?: string | null
  county_geoid?: string | null
  latitude?: number | null
  longitude?: number | null
  meetings: number
}

export interface Rolled<P extends RollPlace> {
  byCounty: Map<string, P[]>
  /** Each government with a point, at that point (the page's own town is marked there). */
  rings: { x: number; y: number; place: P; county: string }[]
  unplaced: P[]
}

export function rollUpCounties<P extends RollPlace>(
  places: readonly P[],
  countyIds: ReadonlySet<string>,
  /** Project a longitude/latitude to the map's plane. */
  project: (lon: number, lat: number) => [number, number] | null,
  /** The county whose shape holds a projected point (used only where the API gave no county). */
  countyAt: (x: number, y: number) => string | null,
): Rolled<P> {
  const byCounty = new Map<string, P[]>()
  const rings: Rolled<P>['rings'] = []
  const unplaced: P[] = []
  for (const p of places) {
    const pt = p.latitude != null && p.longitude != null ? project(p.longitude, p.latitude) : null
    let county: string | null = null
    if (p.county_geoid && countyIds.has(p.county_geoid)) county = p.county_geoid
    else if (p.jurisdiction_type === 'county' && p.geoid && countyIds.has(p.geoid)) county = p.geoid
    else if (pt) county = countyAt(pt[0], pt[1])
    if (!county) {
      unplaced.push(p)
      continue
    }
    byCounty.set(county, [...(byCounty.get(county) ?? []), p])
    if (pt) rings.push({ x: pt[0], y: pt[1], place: p, county })
  }
  return { byCounty, rings, unplaced }
}

/** Each county's meetings: its governments' sum. */
export const countyMeetingSums = (byCounty: ReadonlyMap<string, readonly RollPlace[]>): Map<string, number> =>
  new Map([...byCounty].map(([id, ps]) => [id, ps.reduce((a, p) => a + Math.max(0, p.meetings), 0)]))
