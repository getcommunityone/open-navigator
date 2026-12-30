import api from '../lib/api'
import type { components } from '../lib/api.types'

/** One state's mapped places by county (#5638), counted from the same rows as the map's state totals. */
export type PlacesByCounty = components['schemas']['PlacesByCounty']
export type CountyLayer = PlacesByCounty['layer']

const COUNTY_LAYERS: readonly string[] = ['cameras', 'crashes', 'venues'] satisfies CountyLayer[]
/** Health centers and hospitals carry no county, so they have no list by county. */
export const hasCounties = (layer: string): layer is CountyLayer => COUNTY_LAYERS.includes(layer)

export async function fetchPlacesByCounty(layer: CountyLayer, state: string): Promise<PlacesByCounty> {
  const res = await api.get<PlacesByCounty>('/places-map/counties', { params: { layer, state } })
  return res.data
}
