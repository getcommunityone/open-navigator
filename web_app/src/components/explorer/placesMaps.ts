import { LAYER_WORDS } from '../stance/mapLayer'

/** The maps of real places Maps can draw (#5631): one for each kind of place we hold a location for. */
export type PlacesLayer = 'sites' | 'cameras' | 'health' | 'shelters' | 'jobs' | 'crashes' | 'venues'

export interface PlacesMap {
  layer: PlacesLayer
  /** The topic it is listed under. */
  topic: string
  /** Its name in the list, the one the topic's story map uses. */
  label: string
  /** What one pin is, and several: "1 shelter", "253 shelters". */
  one: string
  many: string
  /** Said after the count: a volunteer or a public list mapped them, so there may be more. */
  mapped: boolean
}

const map = (layer: PlacesLayer, topic: string, one: string, many: string, mapped = true): PlacesMap => ({ layer, topic, label: LAYER_WORDS[layer], one, many, mapped })

export const PLACES_MAPS: readonly PlacesMap[] = [
  map('sites', 'data-centers', 'data center site', 'data center sites'),
  map('cameras', 'license-plate-readers', 'license plate reader camera', 'license plate reader cameras'),
  map('health', 'access-to-health-care', 'health center or hospital', 'health centers and hospitals', false),
  map('shelters', 'homelessness-and-shelters', 'shelter', 'shelters'),
  map('jobs', 'jobs-and-workforce', 'American Job Center', 'American Job Centers', false),
  map('crashes', 'traffic-safety', 'deadly crash', 'deadly crashes'),
  map('venues', 'entertainment', 'park, music venue, arena or stadium', 'parks, music venues, arenas and stadiums'),
]

/** The URL parameter naming the places on the map: `places=sites`. `cameras=1` is the camera map's old address and still opens it. */
export const PLACES_PARAM = 'places'
export const OLD_CAMERAS_PARAM = 'cameras'

/** The places map a URL asks for; null for a topic's meeting map, a census map or a name we don't know. */
export function placesMapOf(params: Pick<URLSearchParams, 'get'>): PlacesMap | null {
  const asked = params.get(PLACES_PARAM) ?? (params.get(OLD_CAMERAS_PARAM) === '1' ? 'cameras' : null)
  return PLACES_MAPS.find((m) => m.layer === asked) ?? null
}

/** The places map of a topic, or null: we hold no list of places for short-term rentals. */
export const placesMapFor = (topic: string): PlacesMap | null => PLACES_MAPS.find((m) => m.topic === topic) ?? null

const fmt = (n: number) => n.toLocaleString('en-US')

/** "2,136 data center sites mapped in the United States": how many the map counts, never which place has the most. A list of
 *  mapped places ranks how well a place has been mapped, so the title makes no such claim. */
export function placesTitle(m: PlacesMap, n: number, place: string): string {
  if (n < 1) return `No ${m.many} are mapped in ${place}`
  return `${fmt(n)} ${n === 1 ? m.one : m.many} ${m.mapped ? 'mapped ' : ''}in ${place}`
}
