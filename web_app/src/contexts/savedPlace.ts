import type { LocationData } from './LocationContext'

/**
 * What the site keeps of a picked place (#4258): the state, county, city, school board, kind of place and
 * the place's record id. A typed street
 * address and its coordinates find the place and are then dropped (AGENTS.md, "Our users' data").
 */
export function savedPlace(loc: LocationData): LocationData {
  return {
    state: loc.state,
    county: loc.county,
    city: loc.city,
    ...(loc.granularity ? { granularity: loc.granularity } : {}),
    ...(loc.school_board ? { school_board: loc.school_board } : {}),
    ...(loc.jurisdiction_id ? { jurisdiction_id: loc.jurisdiction_id } : {}),
  }
}

/** The saved place's record id, when the state and name in an address are that same place. */
export function savedPlaceId(saved: Partial<LocationData> | null, stateCode: string, name: string): string | undefined {
  if (!saved?.jurisdiction_id) return undefined
  const same = (a: string | undefined, b: string) => (a ?? '').trim().toLowerCase() === b.trim().toLowerCase()
  return same(saved.state, stateCode) && same(saved.city || saved.county, name) ? saved.jurisdiction_id : undefined
}
