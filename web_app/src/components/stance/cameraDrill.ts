/**
 * #3492: how the camera map goes from a state to the street in one click. At the state's own zoom (or wider) the map
 * shows one bubble per county with its count, like the data center sites' county view; a click fits the county's
 * cameras, and the API sends every camera on its own once the view holds few enough of them (`INDIVIDUAL_MAX`). A group
 * bubble below that fits its own cameras' bounds rather than stepping in one zoom.
 */

/** The API's street-level zoom (`INDIVIDUAL_ZOOM` in the route): a fit never zooms past it. */
export const INDIVIDUAL_ZOOM = 17

export type LatLngBox = [[number, number], [number, number]]

export interface Fit {
  bounds: LatLngBox
  maxZoom: number
}

/** County bubbles show on a state's map at its opening zoom or wider; never on the national map. */
export function showCountyBubbles(stateCode: string | null, zoom: number, stateZoom: number | null): boolean {
  return Boolean(stateCode) && stateZoom != null && zoom <= stateZoom
}

/** Where a click on a county or a group goes: its cameras' bounds, at most street level. Null with no bounds. */
export function fitOf(b: { west?: number | null; south?: number | null; east?: number | null; north?: number | null }): Fit | null {
  if (b.west == null || b.south == null || b.east == null || b.north == null) return null
  return { bounds: [[b.south, b.west], [b.north, b.east]], maxZoom: INDIVIDUAL_ZOOM }
}

/** A county bubble's hover line: the county, its real count, and what a click does. */
export function countyBubbleTitle(name: string | null, cameras: number): string {
  const n = `${cameras.toLocaleString('en-US')} camera${cameras === 1 ? '' : 's'}`
  return `${name ?? 'County not named'}: ${n} · click to see them on the street`
}
