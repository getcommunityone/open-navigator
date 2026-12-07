import { escapeHtml } from '../../lib/mapPopup'

/** Plain logic for the story maps' Leaflet point layers (#2279), kept free of Leaflet so it is unit-tested without a DOM. */

/** The country with Alaska and Hawaii, as [south, west, north, east]; panning stops at its edge. */
export const US_MAX_BOX = [15, -180, 72, -60] as const
/** The lower 48, the first view of a national map. */
export const US_BOX = [24.4, -125, 49.5, -66.9] as const
/** Zoom 3 shows the whole country; never further out. */
export const MIN_ZOOM = 3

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
}

/** A data center site's popup (#2279): name, operator, status, where it is, and the inventory it came from. */
export function sitePopupHtml(s: SitePopupFields): string {
  const place = [s.address, s.city, s.stateCode].filter((x): x is string => Boolean(x && x.trim())).join(', ')
  const line = (text: string) => `<div style="color:#4b5563;font-size:12px;margin-top:2px">${text}</div>`
  const source = s.sourceName ? escapeHtml(s.sourceName) : 'source'
  const safeUrl = s.sourceUrl && /^https?:\/\//i.test(s.sourceUrl) ? s.sourceUrl : null
  return (
    `<div style="min-width:180px">` +
    `<div style="font-weight:700;color:#111827;font-size:14px">${escapeHtml(s.name)}</div>` +
    (s.operator ? line(`Operator: ${escapeHtml(s.operator)}`) : '') +
    (s.status ? line(escapeHtml(STATUS_WORDS[s.status] ?? s.status)) : '') +
    (place ? line(escapeHtml(place)) : '') +
    (safeUrl
      ? `<div style="font-size:12px;margin-top:6px"><a href="${escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer">Source: ${source} →</a></div>`
      : s.sourceName
        ? line(`Source: ${source}`)
        : '') +
    `</div>`
  )
}
