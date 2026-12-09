import { MARK_STYLE, markPath, siteMark, type MapSite } from './siteMarkers'

/**
 * The street-level drill of a state's data center sites (#2563): the zoom levels at which names and building outlines
 * appear, and which outlines to ask for. Pure, so the rules are tested without a map.
 */

/** Names show beside the pins from this zoom (about a city's streets); below it they would pile up. */
export const LABEL_ZOOM = 13
/** Building outlines are drawn from this zoom (a few blocks across); below it a building is a speck. */
export const OUTLINE_ZOOM = 15
/** The most new outlines asked for in one view, so a dense block never sends hundreds of requests at once. */
export const OUTLINE_CAP = 40
/** A single site opens this close: its building fills a good part of the view. */
export const FOCUS_ZOOM = 17

export const labelsShown = (zoom: number): boolean => zoom >= LABEL_ZOOM
export const outlinesShown = (zoom: number): boolean => zoom >= OUTLINE_ZOOM

/** [west, south, east, north] in degrees. */
export type GeoBox = readonly [number, number, number, number]

/**
 * The sites whose outline should be fetched for this view: only at outline zoom, only operating sites with a matched
 * building (`hasStructure`, the outlines we hold, never all of USA Structures), inside the view, not already fetched, at
 * most `cap`. Sorted by id so the same view always asks for the same sites.
 *
 * Operating only: for a planned or under-construction site the matched building is whatever stands on the spot today (a
 * planned Huntsville, TX site sits on the county courthouse), and the street map has no line to say so. Those keep their
 * pin; the site card's satellite view still draws their outline with its explanation (`outlineLine`).
 */
export function outlinesToFetch(
  sites: readonly MapSite[],
  view: GeoBox,
  zoom: number,
  have: ReadonlySet<string>,
  cap = OUTLINE_CAP,
): string[] {
  if (!outlinesShown(zoom)) return []
  const [w, s, e, n] = view
  return sites
    .filter((x) => x.status === 'operating' && x.hasStructure && !have.has(x.id) && x.longitude != null && x.latitude != null && x.longitude >= w && x.longitude <= e && x.latitude >= s && x.latitude <= n)
    .map((x) => x.id)
    .sort()
    .slice(0, cap)
}

/**
 * #2813: the building outline's colours. Amber, so the matched building stands out from the base map's own grey
 * buildings (the site ink at a light fill looked like any other building). Not teal or red: those mean for and against
 * on our maps, and locations layers draw no teal (map colour rule, #2801).
 */
export const OUTLINE_STROKE = '#b45309'
export const OUTLINE_FILL = '#f59e0b'

/** An operating site's building outline: an amber edge and fill, see-through enough that the street names stay readable. */
export function outlineStyle(): { color: string; weight: number; fillColor: string; fillOpacity: number } {
  return { color: OUTLINE_STROKE, weight: 3, fillColor: OUTLINE_FILL, fillOpacity: 0.45 }
}

/** The key row for the outlines, shown only once one is drawn. */
export const OUTLINE_KEY_LABEL = 'Building of an operating site'

/** #2831: a street-drill pin is a 24 px diamond (14 px was hard to see), inside a 36 px square a finger or mouse can hit. */
export const PIN_SIZE = 24
export const PIN_HIT = 36
/** The smallest numbered circle on the street drill. */
export const CLUSTER_MIN = 36

/**
 * A site's pin (#2845): the same mark, shape and colours as the state map and the key (`siteMark`, `MARK_STYLE`), drawn as
 * an inline SVG `size` px across, centred in a `hit` px square a finger or mouse can hit (#2831).
 */
export function sitePinHtml(site: Pick<MapSite, 'status' | 'hasStructure'>, size = PIN_SIZE, hit = PIN_HIT): string {
  const mark = siteMark(site)
  const st = MARK_STYLE[mark]
  const c = size / 2
  const d = markPath(st.shape, c, c, c - 2.5)
  return (
    `<span class="site-pin-hit" data-pin-mark="${mark}" style="display:flex;align-items:center;justify-content:center;width:${hit}px;height:${hit}px;cursor:pointer">` +
    `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" style="overflow:visible;filter:drop-shadow(0 1px 2px rgba(0,0,0,.45))" aria-hidden="true">` +
    `<path d="${d}" fill="${st.fill}" stroke="${st.stroke}" stroke-width="2.5" stroke-linejoin="round"/>` +
    `</svg></span>`
  )
}
