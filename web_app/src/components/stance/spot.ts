import { createContext } from 'react'
import type { MapSite } from './siteMarkers'

/** An address or a town the reader searched for on Maps (#5639). It lives in the page's memory only: an address is private. */
export interface Spot {
  lat: number
  lon: number
  zoom: number
  label: string
  kind: 'address' | 'place'
  stateCode: string | null
  /** The county it is in, for the outline; null when the search doesn't say. */
  countyGeoid: string | null
}

/** What the street maps draw around a pinned spot: every street map under this context shows the pin. */
export interface SpotView {
  spot: Spot
  satellite: boolean
  county: GeoJSON.Feature | null
  zips: readonly GeoJSON.Feature[]
  /** Called when none of the pictures of the streets arrive. */
  onNoTiles: () => void
}
export const SpotContext = createContext<SpotView | null>(null)

export const SPOT_COLOR = '#be123c'
export const COUNTY_LINE = '#b45309'
export const ZIP_LINE = '#0e7490'

const RAD = Math.PI / 180
/** Miles in a straight line. */
export function milesApart(a: { lat: number; lon: number }, b: { lat: number; lon: number }): number {
  const h = Math.sin(((b.lat - a.lat) * RAD) / 2) ** 2 + Math.cos(a.lat * RAD) * Math.cos(b.lat * RAD) * Math.sin(((b.lon - a.lon) * RAD) / 2) ** 2
  return 2 * 3958.8 * Math.asin(Math.min(1, Math.sqrt(h)))
}

/** How far the street map looks for places: past the edge of any town, and over a state line. */
const NEARBY_MILES = 100

/** The places within reach of the spot, nearest first. */
export function sitesNear<T extends MapSite & { latitude: number; longitude: number }>(sites: readonly T[], spot: Pick<Spot, 'lat' | 'lon'>): { site: T; miles: number }[] {
  return sites
    .map((site) => ({ site, miles: milesApart(spot, { lat: site.latitude, lon: site.longitude }) }))
    .filter((s) => s.miles <= NEARBY_MILES)
    .sort((a, b) => a.miles - b.miles)
}

/** The zoom that puts a place this many miles from the pin in view with it, on a map a phone wide. */
export function zoomToSee(miles: number, lat: number): number {
  const across = (320 * 156_543 * Math.cos(lat * RAD)) / 1609.34 // miles across 320 pixels at zoom 0
  return Math.max(6, Math.min(17, Math.floor(Math.log2(across / (2.4 * Math.max(miles, 0.05))) * 4) / 4))
}

export function milesWords(miles: number): string {
  if (miles < 1) return 'less than a mile'
  const n = Math.round(miles)
  return `about ${n} ${n === 1 ? 'mile' : 'miles'}`
}
