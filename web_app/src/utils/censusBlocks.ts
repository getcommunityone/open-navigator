// The U.S. Census Bureau's public map service (TIGERweb): where a ZIP code is, and the 2020 Census block outlines in the
// part of the map on screen. We hold no block shapes. The reader's browser asks it, sending only the ZIP code and the area
// shown; what the reader taps stays on their device until they say it is their block.
import type { DevicePoint } from './devicePoint'

const SERVICE = 'https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb'
const ZIP_LAYER = `${SERVICE}/PUMA_TAD_TAZ_UGA_ZCTA/MapServer/1/query`
const BLOCK_LAYER = `${SERVICE}/tigerWMS_Census2020/MapServer/10/query`

/** We draw blocks from this map zoom in: further out there are too many to tap. */
export const BLOCK_ZOOM = 15

export interface MapBox {
  west: number
  south: number
  east: number
  north: number
}

export interface BlockProperties {
  GEOID: string
  /** Homes counted in the block in 2020. */
  HU100: number
  /** A point inside the block, as the Census writes it: "+33.2100999". */
  INTPTLAT: string
  INTPTLON: string
}

export interface BlockShapes {
  type: 'FeatureCollection'
  features: { type: 'Feature'; properties: BlockProperties; geometry: unknown }[]
}

export function zipCentreUrl(zip: string): string {
  if (!/^\d{5}$/.test(zip)) throw new Error('A ZIP code is 5 digits.')
  return `${ZIP_LAYER}?${new URLSearchParams({ where: `ZCTA5='${zip}'`, outFields: 'INTPTLAT,INTPTLON', returnGeometry: 'false', f: 'json' })}`
}

/** The box widened to the next thousandth of a degree, so a small drag asks nothing new. */
export function widened({ west, south, east, north }: MapBox): MapBox {
  const out = (value: number, round: (n: number) => number) => round(value * 1000) / 1000
  return { west: out(west, Math.floor), south: out(south, Math.floor), east: out(east, Math.ceil), north: out(north, Math.ceil) }
}

export function blocksUrl({ west, south, east, north }: MapBox): string {
  return `${BLOCK_LAYER}?${new URLSearchParams({
    geometry: [west, south, east, north].join(','),
    geometryType: 'esriGeometryEnvelope',
    inSR: '4326',
    spatialRel: 'esriSpatialRelIntersects',
    outFields: 'GEOID,HU100,INTPTLAT,INTPTLON',
    returnGeometry: 'true',
    outSR: '4326',
    geometryPrecision: '5',
    f: 'geojson',
  })}`
}

/** The ZIP code's own middle point; null when the Census has no such ZIP code. */
export function readZipCentre(answer: unknown): [number, number] | null {
  const found = (answer as { features?: { attributes?: { INTPTLAT?: string; INTPTLON?: string } }[] }).features?.[0]?.attributes
  const centre: [number, number] = [Number(found?.INTPTLAT), Number(found?.INTPTLON)]
  return centre.every(Number.isFinite) ? centre : null
}

/** Asks the service. Its errors come back as answers, so both kinds are thrown. */
export async function askCensus<T>(url: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, { signal })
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

/** The block drawn under a point, its holes left out; for choosing without a tap. */
export function blockAt(shapes: BlockShapes, longitude: number, latitude: number): BlockProperties | undefined {
  return shapes.features.find((f) => {
    const { type, coordinates } = f.geometry as { type: string; coordinates: unknown }
    const polygons = (type === 'Polygon' ? [coordinates] : type === 'MultiPolygon' ? coordinates : []) as Ring[][]
    return polygons.some(([outer, ...holes]) => inRing(longitude, latitude, outer!) && !holes.some((h) => inRing(longitude, latitude, h)))
  })?.properties
}

/** "Census tract 116, block 3030 · 4 homes". */
export function blockLabel(geoid: string, homes: number): string {
  const suffix = geoid.slice(9, 11)
  const tract = `${Number(geoid.slice(5, 9))}${suffix === '00' ? '' : `.${suffix}`}`
  return `Census tract ${tract}, block ${geoid.slice(11)} · ${homes.toLocaleString('en-US')} ${homes === 1 ? 'home' : 'homes'}`
}

/** The point to ask about: inside the block tapped, and never where the reader tapped. */
export function blockPoint(block: Pick<BlockProperties, 'INTPTLAT' | 'INTPTLON'>): DevicePoint {
  return { latitude: Number(block.INTPTLAT), longitude: Number(block.INTPTLON) }
}
