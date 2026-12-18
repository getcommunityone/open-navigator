import { escapeHtml } from '../../lib/mapPopup'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { addressCreditLine, siteAddressLine } from './siteDetails'

/** Plain logic for the story maps' Leaflet point layers (#2279), kept free of Leaflet so it is unit-tested without a DOM. */

/** The country with Alaska and Hawaii, as [south, west, north, east]; panning stops at its edge. */
export const US_MAX_BOX = [15, -180, 72, -60] as const
/** The lower 48, the first view of a national map. */
export const US_BOX = [24.4, -125, 49.5, -66.9] as const
/** Zoom 3 shows the whole country; never further out. */
export const MIN_ZOOM = 3
/**
 * #4023: street level, where a locations map swaps its shaded state and county shapes for the road map. At zoom 12 the
 * map covers a town and its streets can be read; any wider view shows the shapes.
 */
export const STREET_MAP_ZOOM = 12

export function isStreetMap(zoom: number): boolean {
  return zoom >= STREET_MAP_ZOOM
}

/** The us-atlas shapes (a state, or its counties) whose FIPS id belongs to `stateCode`. */
export function stateShapes<T extends { id?: string | number }>(shapes: readonly T[], stateCode: string): T[] {
  return shapes.filter((s) => {
    const id = String(s.id ?? '')
    return STATE_FIPS_TO_CODE[id.padStart(id.length > 2 ? 5 : 2, '0').slice(0, 2)] === stateCode
  })
}

export function inBox(box: readonly [number, number, number, number], lat: number, lon: number): boolean {
  return lat >= box[0] && lat <= box[2] && lon >= box[1] && lon <= box[3]
}

/** How far out the reader may zoom from the fitted view: `slack` steps (one by default), and never past the country. */
export function floorZoom(fitted: number, slack = 1): number {
  return Math.max(MIN_ZOOM, fitted - slack)
}

/** A bubble's number: exact under 10,000, else rounded thousands ("43k"). */
export function countLabel(count: number): string {
  return count >= 10_000 ? `${Math.round(count / 1000)}k` : count.toLocaleString('en-US')
}

/**
 * The box a server-clustered map asks for (#2308), as [west, south, east, north]: the view padded by half its size each way,
 * so grid cells cut by the box edge stay off screen, and rounded outward to 2 decimals so small pans share a cache entry.
 * Outward, because at street level the view is narrower than the rounding: to the nearest, the box could miss part of it.
 */
export function paddedBbox(b: { west: number; south: number; east: number; north: number }): readonly [number, number, number, number] {
  const dx = (b.east - b.west) / 2
  const dy = (b.north - b.south) / 2
  const down = (v: number, lo: number) => Math.max(lo, Math.floor(v * 100) / 100)
  const up = (v: number, hi: number) => Math.min(hi, Math.ceil(v * 100) / 100)
  return [down(b.west - dx, -180), down(b.south - dy, -85), up(b.east + dx, 180), up(b.north + dy, 85)]
}

/** [south, west, north, east] around the points, or null when there are none. */
export function boxOf(points: readonly (readonly [number, number])[]): [number, number, number, number] | null {
  if (!points.length) return null
  let s = 90, w = 180, n = -90, e = -180
  for (const [la, lo] of points) {
    if (la < s) s = la
    if (la > n) n = la
    if (lo < w) w = lo
    if (lo > e) e = lo
  }
  return [s, w, n, e]
}

const STATUS_WORDS: Record<string, string> = { operating: 'Operating', under_construction: 'Under construction', planned: 'Planned' }

export interface SitePopupFields {
  name: string
  operator: string | null
  status: string | null
  city: string | null
  address: string | null
  stateCode: string | null
  sourceName: string | null
  sourceUrl: string | null
  /** #3482: a looked-up address reads "Near ..." and carries its credit. */
  addressApproximate?: boolean | null
  addressSource?: string | null
}

/** A data center site's popup (#2279): name, operator, status, where it is, and the inventory it came from. */
export function sitePopupHtml(s: SitePopupFields): string {
  // #3482: a looked-up address already names its town ("Near Industrial Avenue, Janesville"), so the city isn't repeated.
  const near = s.addressApproximate ? siteAddressLine(s.address, true) : null
  const place = (near ? [near, s.stateCode] : [s.address, s.city, s.stateCode]).filter((x): x is string => Boolean(x && x.trim())).join(', ')
  const credit = near ? addressCreditLine(s.addressSource) : null
  const line = (text: string) => `<div style="color:#4b5563;font-size:12px;margin-top:2px">${text}</div>`
  const source = s.sourceName ? escapeHtml(s.sourceName) : 'source'
  const safeUrl = s.sourceUrl && /^https?:\/\//i.test(s.sourceUrl) ? s.sourceUrl : null
  return (
    `<div style="min-width:180px">` +
    `<div style="font-weight:700;color:#111827;font-size:14px">${escapeHtml(s.name)}</div>` +
    (s.operator ? line(`Operator: ${escapeHtml(s.operator)}`) : '') +
    (s.status ? line(escapeHtml(STATUS_WORDS[s.status] ?? s.status)) : '') +
    (place ? line(escapeHtml(place)) : '') +
    (credit ? `<div style="color:#6b7280;font-size:11px;margin-top:2px">${escapeHtml(credit)}</div>` : '') +
    (safeUrl
      ? `<div style="font-size:12px;margin-top:6px"><a href="${escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer">Source: ${source} →</a></div>`
      : s.sourceName
        ? line(`Source: ${source}`)
        : '') +
    `</div>`
  )
}

export interface ScreenCluster<T> {
  /** Screen position in pixels. */
  x: number
  y: number
  lat: number
  lon: number
  count: number
  item: T
}

/**
 * Merge server clusters whose bubbles would overlap on screen (#2308). Grid cells are fixed, so two neighbouring cells
 * can each centre near their shared edge; the largest absorbs every cluster within `minPx`, summing counts and taking
 * the count-weighted centre. A merged cluster keeps no `item` (it is no longer one camera). A few hundred clusters at most,
 * so the quadratic pass is cheap.
 */
export function mergeClose<T>(clusters: readonly ScreenCluster<T>[], minPx: number): ScreenCluster<T | null>[] {
  const order = [...clusters].sort((a, b) => b.count - a.count)
  const used = new Array<boolean>(order.length).fill(false)
  const out: ScreenCluster<T | null>[] = []
  const r2 = minPx * minPx
  for (let i = 0; i < order.length; i++) {
    if (used[i]) continue
    const a = order[i]!
    let count = a.count, lat = a.lat * a.count, lon = a.lon * a.count, merged = false
    for (let j = i + 1; j < order.length; j++) {
      if (used[j]) continue
      const b = order[j]!
      const dx = a.x - b.x, dy = a.y - b.y
      if (dx * dx + dy * dy < r2) {
        used[j] = true
        merged = true
        count += b.count
        lat += b.lat * b.count
        lon += b.lon * b.count
      }
    }
    out.push(merged ? { x: a.x, y: a.y, lat: lat / count, lon: lon / count, count, item: null } : a)
  }
  return out
}
