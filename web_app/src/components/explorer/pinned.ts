import { useMemo } from 'react'
import { geoCentroid, geoContains } from 'd3-geo'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { milesWords, sitesNear, type Spot } from '../stance/spot'
import type { PlacesMap } from './placesMaps'
import { pointLayerFor, usePlacesData } from './usePlacesData'

/** The ZIP codes to outline: the county's, or those within about 25 miles where no county is known. Never a whole state's. */
export function zipsAround(all: readonly GeoJSON.Feature[], county: GeoJSON.Feature | null, spot: Pick<Spot, 'lat' | 'lon'>): GeoJSON.Feature[] {
  return all.filter((f) => {
    const [lon, lat] = geoCentroid(f as never)
    if (!Number.isFinite(lon)) return false
    return county ? geoContains(county as never, [lon, lat]) : Math.abs(lon - spot.lon) <= 0.4 && Math.abs(lat - spot.lat) <= 0.4
  })
}

/** What the reader pinned, in a sentence: an address is private, so the title never repeats it. */
export const spotWords = (s: Spot): string => (s.kind === 'address' ? 'the pinned address' : s.label)

/** The map's own words, from what we hold: the nearest place where we have them all, else what is drawn. */
export function pinnedTitle(spot: Spot, m: PlacesMap | null, nearest: number | null, mapped: number | null): string {
  if (!m || mapped == null) return `The streets around ${spotWords(spot)}`
  const state = spot.stateCode ? (STATE_CODE_TO_NAME[spot.stateCode] ?? spot.stateCode) : null
  if (mapped < 1) return `No ${m.many} are mapped ${pointLayerFor(m.layer) && state ? `in ${state}` : `within 100 miles of ${spotWords(spot)}`}`
  // A town's pin is only its middle, so a distance from it says little.
  if (nearest != null && spot.kind === 'address') return `The nearest ${m.one} on our map is ${milesWords(nearest)} from ${spotWords(spot)}`
  return `${m.many.charAt(0).toUpperCase()}${m.many.slice(1)} around ${spotWords(spot)}`
}

/** A kind of place's numbers, and its places within reach of the spot, nearest first (none for a layer the server groups). */
export function useNearbySites(m: PlacesMap, spot: Spot) {
  const data = usePlacesData(m)
  return { data, near: useMemo(() => sitesNear(data.sites, spot), [data.sites, spot]) }
}
