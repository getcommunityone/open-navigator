import type { LocationData } from './LocationContext'

/**
 * What the site keeps of a picked place (#4258): the state, county, city, school board and kind of place. A typed street
 * address and its coordinates find the place and are then dropped (AGENTS.md, "Our users' data").
 */
export function savedPlace(loc: LocationData): LocationData {
  return {
    state: loc.state,
    county: loc.county,
    city: loc.city,
    ...(loc.granularity ? { granularity: loc.granularity } : {}),
    ...(loc.school_board ? { school_board: loc.school_board } : {}),
  }
}
