import type { AddressMatch } from '../api/addressLookup'
import type { MapPlaceResult } from '../components/MapPlaceSearch'

/** Maps is the one place that takes a street address (owner, 2026-12-29, #5639). This says what happens to it, before it is sent. */
export const ADDRESS_NOTE = 'The U.S. Census Bureau looks the address up once, to place the pin. We don’t keep it.'
export const ADDRESS_NOT_FOUND = 'We couldn’t find that address. Add the city and state, or the ZIP code.'
export const ADDRESS_UNAVAILABLE = 'We can’t look up addresses right now. A city, county or ZIP code still works.'

/** A matched address as a search result, or null for one with no place on the map. */
export function addressResult(m: AddressMatch): MapPlaceResult | null {
  if (!m.found || !m.label || m.latitude == null || m.longitude == null) return null
  return { displayName: m.label, shortLabel: m.label, lat: m.latitude, lon: m.longitude, stateCode: m.state_code ?? null, county: '', city: '', granularity: 'address', countyGeoid: m.county_geoid ?? null }
}
