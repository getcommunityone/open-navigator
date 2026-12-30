import type { Feat } from '../../lib/dotMatrix'
import { albersLonLat, featAt } from '../../lib/dotMatrix'
import { COUNTRY_FRAME, type ViewBox } from '../../utils/heroZoom'
import { fitFrame } from '../home/shapeMeasure'
import type { LonLatBox, PointMark, StreetFocus } from '../stance/pointLayers'
import { featCentre, zoomHelps, zoomSplits, zoomToBox, type MapSite, type SiteBox } from '../stance/siteMarkers'
import { FOCUS_ZOOM } from '../stance/siteStreet'

/**
 * The steps of a places map (#5638): the country, a state, then closer and closer on the plain county shapes, and the
 * streets with their building shapes last, as the topic pages' map does (#2641). Every step but the last is one camera
 * move on the same drawing. The steps are kept in the page, not in its address.
 */
export const ASPECT = COUNTRY_FRAME[2] / COUNTRY_FRAME[3]
/** The closest view of the county shapes, in map units (about 5.5 km each): closer than this they are a blank colour. */
export const CLOSEST = 6
/** A view this narrow has nothing left to show but the streets. */
const STREETS_FROM = 14
/** How much closer one press on a group the server counted brings the view: its members' spread isn't known. */
const STEP = 4

export type Street =
  | { kind: 'sites'; fit: MapSite[]; centre: MapSite | null }
  | { kind: 'points'; focus: StreetFocus }

export interface Step {
  frame: ViewBox
  /** The county this step was opened on, for its name and its list. */
  county: Feat | null
  /** The streets, opened once the camera has landed on `frame`. */
  street?: Street
}

export const boxOfFrame = (f: ViewBox): SiteBox => [f[0], f[1], f[0] + f[2], f[1] + f[3]]
const frameOfBox = (b: SiteBox): ViewBox => [b[0], b[1], b[2] - b[0], b[3] - b[1]]

export const stateFrame = (outline: Feat): ViewBox => fitFrame(outline.bbox, ASPECT, 0.06, 40)

/** Closer on some points, or the same frame when closer isn't possible. */
function closeOn(box: SiteBox, from: ViewBox): ViewBox {
  const target = zoomToBox(box, ASPECT, { minSpan: CLOSEST })
  return zoomHelps(boxOfFrame(from), target) ? frameOfBox(target) : from
}

/** A press on one place: straight in, then the streets on it. */
export function stepToSite(site: MapSite, at: [number, number], from: Step): Step {
  return { frame: closeOn([at[0], at[1], at[0], at[1]], from.frame), county: from.county, street: { kind: 'sites', fit: [site], centre: site } }
}

/** A press on a number of places close together: closer while that pulls them apart, else the streets around them. */
export function stepToSites(sites: MapSite[], box: SiteBox, from: Step, clusterDist: number): Step {
  const target = zoomToBox(box, ASPECT, { minSpan: CLOSEST })
  const now = boxOfFrame(from.frame)
  if (zoomHelps(now, target) && zoomSplits(box, now, target, clusterDist)) return { frame: frameOfBox(target), county: from.county }
  return { frame: closeOn(box, from.frame), county: from.county, street: { kind: 'sites', fit: sites, centre: null } }
}

/** A press on a mark the server counted: closer by steps while the county shapes still say something, then the streets. */
export function stepToPoint(m: Pick<PointMark, 'x' | 'y' | 'lat' | 'lon' | 'count'>, from: Step): Step {
  const at: SiteBox = [m.x, m.y, m.x, m.y]
  if (m.count === 1) return { frame: closeOn(at, from.frame), county: from.county, street: { kind: 'points', focus: { lat: m.lat, lon: m.lon, zoom: FOCUS_ZOOM } } }
  if (from.frame[2] > STREETS_FROM) return { frame: frameOfBox(zoomToBox(at, ASPECT, { minSpan: Math.max(CLOSEST, from.frame[2] / STEP) })), county: from.county }
  return { frame: from.frame, county: from.county, street: { kind: 'points', focus: { lat: m.lat, lon: m.lon, zoom: 15 } } }
}

/** A press on a county, or null when the view is already as close as the county allows. */
export function stepToCounty(county: Feat, from: Step): Step | null {
  const frame = fitFrame(county.bbox, ASPECT, 0.1, CLOSEST)
  return zoomHelps(boxOfFrame(from.frame), boxOfFrame(frame)) || (from.county && from.county.id !== county.id) ? { frame, county } : null
}

const GRID = 8
/**
 * The longitudes and latitudes a frame covers, a little over, to ask the server for that part of the state. Null when they
 * can't be told or lie across the date line: the caller then asks for the whole state.
 */
export function lonLatBox(frame: ViewBox): LonLatBox | null {
  let [w, s, e, n] = [Infinity, Infinity, -Infinity, -Infinity]
  for (let i = 0; i <= GRID; i++) {
    for (let j = 0; j <= GRID; j++) {
      const at = albersLonLat(frame[0] + (frame[2] * i) / GRID, frame[1] + (frame[3] * j) / GRID)
      if (!at) return null
      w = Math.min(w, at[0])
      e = Math.max(e, at[0])
      s = Math.min(s, at[1])
      n = Math.max(n, at[1])
    }
  }
  const padX = (e - w) * 0.03
  const padY = (n - s) * 0.03
  const box = [w - padX, s - padY, e + padX, n + padY].map((v) => Math.round(v * 1000) / 1000) as [number, number, number, number]
  return box[2] - box[0] < 90 && box[0] >= -180 && box[2] <= 180 ? box : null
}

/** The marks a step shows: a county's own when it was opened on one, else those in the frame. */
export function marksIn<T extends { x: number; y: number }>(marks: readonly T[], step: Pick<Step, 'frame' | 'county'>): T[] {
  const { county } = step
  if (county) return marks.filter((m) => featAt(m.x, m.y, [county]) != null)
  const [x0, y0, x1, y1] = boxOfFrame(step.frame)
  return marks.filter((m) => m.x >= x0 && m.x <= x1 && m.y >= y0 && m.y <= y1)
}

export interface CountyName {
  id: string
  name: string
  x: number
  y: number
}
/** The county names that fit on a zoomed-in map: inside their own shape, with the shape's middle in view and no mark on
 *  them. `px` is map units to a screen pixel. */
export function countyNames(counties: readonly Feat[], frame: ViewBox, px: number, marks: readonly { x: number; y: number; r: number }[] = []): CountyName[] {
  const [x0, y0, x1, y1] = boxOfFrame(frame)
  return counties.flatMap((f) => {
    const [x, y] = featCentre(f)
    const wide = (f.bbox[2] - f.bbox[0]) / px
    const half = (f.name.length * 3.75 + 4) * px
    const free = marks.every((m) => Math.abs(m.x - x) > half + m.r || Math.abs(m.y - y) > 9 * px + m.r)
    return free && x > x0 && x < x1 && y > y0 && y < y1 && wide > f.name.length * 7.5 + 12 ? [{ id: f.id, name: f.name, x, y }] : []
  })
}
