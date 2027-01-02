// The shapes of the block map on /near-home (#4216, #6098), from the U.S. Census Bureau's public map service (TIGERweb): a ZIP
// code's outline, its Census tracts, and the 2020 blocks of one tract. We hold no such shapes, and our own API gives their
// names. The reader's browser asks the service, sending only the ZIP code or the tract shown; what the reader taps stays on
// their device until they say it is their block.
import type { components } from '../lib/api.types'
import type { DevicePoint } from './devicePoint'

export type ZipAreas = components['schemas']['ZipAreas']
export type NamedArea = components['schemas']['NamedArea']

const SERVICE = 'https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb'
const ZIP_LAYER = `${SERVICE}/PUMA_TAD_TAZ_UGA_ZCTA/MapServer/1/query`
const TRACT_LAYER = `${SERVICE}/tigerWMS_Census2020/MapServer/6/query`
const BLOCK_LAYER = `${SERVICE}/tigerWMS_Census2020/MapServer/10/query`

export interface AreaProperties {
  GEOID: string
  /** A point inside the area, as the Census writes it: "+33.2100999". */
  INTPTLAT: string
  INTPTLON: string
}
export interface BlockProperties extends AreaProperties {
  /** Homes counted in the block in 2020. */
  HU100: number
}

export interface Shapes<P = AreaProperties> {
  type: 'FeatureCollection'
  features: { type: 'Feature'; properties: P; geometry: unknown }[]
}
export type BlockShapes = Shapes<BlockProperties>

/** `coarse` is how far, in degrees, a line may be simplified: about 10 m for a ZIP, 2 m for a block. */
const ask = (layer: string, where: string, outFields: string, coarse: number) =>
  `${layer}?${new URLSearchParams({ where, outFields, returnGeometry: 'true', outSR: '4326', geometryPrecision: '5', maxAllowableOffset: String(coarse), f: 'geojson' })}`

export function zipUrl(zip: string): string {
  if (!/^\d{5}$/.test(zip)) throw new Error('A ZIP code is 5 digits.')
  return ask(ZIP_LAYER, `ZCTA5='${zip}'`, 'GEOID,INTPTLAT,INTPTLON', 0.0001)
}

export function tractsUrl(tracts: readonly string[]): string {
  if (tracts.length === 0 || !tracts.every((t) => /^\d{11}$/.test(t))) throw new Error('A tract is 11 digits.')
  return ask(TRACT_LAYER, `GEOID IN (${tracts.map((t) => `'${t}'`).join(',')})`, 'GEOID,INTPTLAT,INTPTLON', 0.0001)
}

export function blocksUrl(tract: string): string {
  if (!/^\d{11}$/.test(tract)) throw new Error('A tract is 11 digits.')
  const where = `STATE='${tract.slice(0, 2)}' AND COUNTY='${tract.slice(2, 5)}' AND TRACT='${tract.slice(5)}'`
  return ask(BLOCK_LAYER, where, 'GEOID,HU100,INTPTLAT,INTPTLON', 0.00002)
}

const TRIES = 3
const TRY_MS = 5000

/** One request, dropped when no answer has begun after 5 seconds. A slow phone may take longer than that to read the answer. */
async function askOnce(url: string, signal?: AbortSignal): Promise<Response> {
  const stop = new AbortController()
  const leave = () => stop.abort()
  signal?.addEventListener('abort', leave, { once: true })
  if (signal?.aborted) leave()
  const timer = setTimeout(leave, TRY_MS)
  try {
    return await fetch(url, { signal: stop.signal })
  } finally {
    clearTimeout(timer)
  }
}

/** Asks the service. It hangs now and then, and the next request answers at once (#6114). Its errors come back as answers, so both kinds are thrown. */
export async function askCensus<T>(url: string, signal?: AbortSignal): Promise<T> {
  let res: Response | undefined
  for (let left = TRIES - 1; !res; left--) {
    try {
      res = await askOnce(url, signal)
    } catch (e) {
      if (!left || signal?.aborted) throw e
    }
  }
  const answer = (await res.json()) as T & { error?: unknown }
  if (!res.ok || answer.error) throw new Error('The Census map service did not answer.')
  return answer
}

type Ring = [number, number][]

/** Whether the point is inside the ring, by the edges it crosses going east. */
function inRing(x: number, y: number, ring: Ring): boolean {
  let inside = false
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i]!
    const [xj, yj] = ring[j]!
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside
  }
  return inside
}

/** Whether a point is in one of the shapes, their holes left out. */
export function holds(shapes: Shapes, { latitude, longitude }: DevicePoint): boolean {
  return shapes.features.some((f) => {
    const { type, coordinates } = f.geometry as { type: string; coordinates: unknown }
    const polygons = (type === 'Polygon' ? [coordinates] : type === 'MultiPolygon' ? coordinates : []) as Ring[][]
    return polygons.some(([outer, ...holes]) => inRing(longitude, latitude, outer!) && !holes.some((h) => inRing(longitude, latitude, h)))
  })
}

/** The point to ask about: inside the block tapped, and never where the reader tapped. */
export function insidePoint(area: Pick<AreaProperties, 'INTPTLAT' | 'INTPTLON'>): DevicePoint {
  return { latitude: Number(area.INTPTLAT), longitude: Number(area.INTPTLON) }
}

/** A tract's ZIP code is the one most of its people live in, which can differ from the map's. */
const ZIP_TAIL = / \(ZIP \d{5}\)$/

const capital = (words: string) => words.charAt(0).toUpperCase() + words.slice(1)

/** An area's name on a map or a button that already says the ZIP code: "Northeast Springfield near Main St". */
export function mapName(name: string): string {
  return capital(name.replace(ZIP_TAIL, '').replace(/^the (?=Census )/, ''))
}

/** A block in the list of blocks: its streets alone, "6th St, 7th St and 19th Ave". */
export function streetsOf(name: string): string {
  return mapName(name).replace(/^Census block (?:bounded by|along) /, '')
}

export interface TappedBlock {
  geoid: string
  point: DevicePoint
  /** The block's own name, or its tract's. */
  name: string
  /** Why it goes by its tract's name; null for a block with a name of its own. */
  why: string | null
}

/** What a tapped block is called: its streets with 10 or more homes, else the wider area it is in (owner, 2026-12-29). */
export function tapped(block: BlockProperties, area: NamedArea): TappedBlock {
  const own = area.blocks?.find((b) => b.geoid === block.GEOID)
  const why = own ? null : block.HU100 < 10 ? 'Fewer than 10 homes were counted on this block in 2020, so it goes by the area around it.' : 'We have no street names for this block, so it goes by the area around it.'
  return { geoid: block.GEOID, point: insidePoint(block), name: own?.name ?? area.name.replace(ZIP_TAIL, ''), why }
}
