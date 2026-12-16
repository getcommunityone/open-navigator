import { feature } from 'topojson-client'

/** us-atlas in longitude and latitude (the Albers files the SVG maps use can't be drawn on Leaflet). */
export const STATES_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/states-10m.json'
export const COUNTIES_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/counties-10m.json'

export interface AtlasShape {
  id?: string | number
}
export interface Atlas {
  objects: { states: { geometries: AtlasShape[] }; counties?: { geometries: AtlasShape[] } }
}

/** topojson-client has no types here (`types/geo-untyped.d.ts`): the chosen shapes as GeoJSON. */
export const asGeo = (topo: Atlas, geometries: AtlasShape[]) => feature(topo, { type: 'GeometryCollection', geometries }) as GeoJSON.FeatureCollection

export async function fetchAtlas(url: string): Promise<Atlas> {
  const r = await fetch(url)
  if (!r.ok) throw new Error(`map shapes ${r.status}`)
  return (await r.json()) as Atlas
}

/** The react-query key the clustered maps share for one atlas file, so it loads once. */
export const atlasKey = (url: string) => ['us-atlas-lonlat', url] as const
