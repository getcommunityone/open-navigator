/**
 * The map's own drill (#2304), kept in the URL apart from the story's scope: `map_state` is the state the map shows,
 * whatever place the story speaks for. Clicking the map changes only this; the story is a separate link.
 */

import { USPS_TO_FIPS2, applyDrillParams, parseDrillParams } from '../lib/censusDrillUrl'
import { STATE_FIPS_TO_CODE } from './stateFips'

export const MAP_STATE_PARAM = 'map_state'
/** #4254: the county the reader opened on a state's map, as its 5-digit FIPS code, so the view can be sent to a neighbor. */
export const MAP_COUNTY_PARAM = 'county'

export function mapDrillState(sp: Pick<URLSearchParams, 'get'>): string | null {
  const v = sp.get(MAP_STATE_PARAM)
  return v && /^[A-Za-z]{2}$/.test(v) ? v.toUpperCase() : null
}

/** The params with the map drilled to `code` (or back to the country). An open site pin belongs to the old view. */
export function withMapState(sp: URLSearchParams, code: string | null): URLSearchParams {
  const next = new URLSearchParams(sp)
  next.delete('site')
  next.delete(MAP_COUNTY_PARAM)
  if (code) next.set(MAP_STATE_PARAM, code.toUpperCase())
  else next.delete(MAP_STATE_PARAM)
  return next
}

/** The county the address opens on `stateCode`'s map; null for none, a malformed code, or a county of another state. */
export function mapCounty(sp: Pick<URLSearchParams, 'get'>, stateCode: string | null): string | null {
  const v = sp.get(MAP_COUNTY_PARAM)
  if (!stateCode || !v || !/^\d{5}$/.test(v)) return null
  return STATE_FIPS_TO_CODE[v.slice(0, 2)] === stateCode.toUpperCase() ? v : null
}

/** The params with `geoid` opened on the state's map, or none. */
export function withMapCounty(sp: URLSearchParams, geoid: string | null): URLSearchParams {
  const next = new URLSearchParams(sp)
  if (geoid) next.set(MAP_COUNTY_PARAM, geoid)
  else next.delete(MAP_COUNTY_PARAM)
  return next
}

/**
 * The two kinds of map keep the open state under two names (#5597): `state` on the community map, `map_state` on the local
 * government map, each with its `county`. Going from one to the other carries both, so the reader stays where they were.
 */
export function communityToGovernment(sp: URLSearchParams): URLSearchParams {
  const { stateFips, countyGeoid } = parseDrillParams(sp)
  const next = applyDrillParams(sp, { stateFips: null, countyGeoid: null, level: null })
  return withMapCounty(withMapState(next, stateFips ? (STATE_FIPS_TO_CODE[stateFips] ?? null) : null), countyGeoid)
}

export function governmentToCommunity(sp: URLSearchParams): URLSearchParams {
  const code = mapDrillState(sp)
  const countyGeoid = mapCounty(sp, code)
  return applyDrillParams(withMapState(sp, null), { stateFips: code ? (USPS_TO_FIPS2[code] ?? null) : null, countyGeoid, level: null })
}
