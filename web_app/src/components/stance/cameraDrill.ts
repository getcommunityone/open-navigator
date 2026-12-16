/**
 * #3492: how the camera map goes from a state to the street in one click. At the state's own zoom (or wider) the map
 * shows one bubble per county with its count, like the data center sites' county view; a click fits the county's
 * cameras, and the API sends every camera on its own once the view holds few enough of them (`INDIVIDUAL_MAX`). A group
 * bubble below that fits its own cameras' bounds rather than stepping in one zoom.
 */

export type LatLngBox = [[number, number], [number, number]]

export interface Fit {
  bounds: LatLngBox
  maxZoom: number
}

/** County bubbles show on a state's map at its opening zoom or wider; never on the national map. */
export function showCountyBubbles(stateCode: string | null, zoom: number, stateZoom: number | null): boolean {
  return Boolean(stateCode) && stateZoom != null && zoom <= stateZoom
}

/**
 * Where a click on a county or a group goes: its cameras' bounds, at most `streetZoom`, the street-level zoom the API
 * sends with the clusters (`individual_zoom`, #2413). Null with no bounds.
 */
export function fitOf(
  b: { west?: number | null; south?: number | null; east?: number | null; north?: number | null },
  streetZoom: number,
): Fit | null {
  if (b.west == null || b.south == null || b.east == null || b.north == null) return null
  return { bounds: [[b.south, b.west], [b.north, b.east]], maxZoom: streetZoom }
}

/** At street level every camera is its own pin and nothing merges: the API said so, or the view is at its zoom. */
export function isStreetLevel(d: { individual?: boolean; zoom: number; individual_zoom: number }): boolean {
  return Boolean(d.individual) || d.zoom >= d.individual_zoom
}

/** A county bubble's hover line: the county, its real count, and what a click does. */
export function countyBubbleTitle(name: string | null, cameras: number): string {
  const n = `${cameras.toLocaleString('en-US')} camera${cameras === 1 ? '' : 's'}`
  return `${name ?? 'County not named'}: ${n} · click to see them on the street`
}
