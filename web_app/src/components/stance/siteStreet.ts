import { BUILDING_INK, MARK_STYLE, markPath, siteMark, type MapSite } from './siteMarkers'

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
 * #2813: the building outline's colours. Blue since #3108 (amber before), so the matched building stands out from the base map's own grey
 * buildings (the site ink at a light fill looked like any other building). Not teal or red: those mean for and against
 * on our maps, and locations layers draw no teal (map colour rule, #2801).
 */
export const OUTLINE_STROKE = BUILDING_INK // #2902: the building pin and its outline share one ink
export const OUTLINE_FILL = '#60A5FA'

/** An operating site's building outline: a blue edge and fill, see-through enough that the street names stay readable. */
export function outlineStyle(): { color: string; weight: number; fillColor: string; fillOpacity: number } {
  return { color: OUTLINE_STROKE, weight: 3, fillColor: OUTLINE_FILL, fillOpacity: 0.45 }
}

/** The key row for the outlines, shown only once one is drawn. */
export const OUTLINE_KEY_LABEL = 'Building of an operating site'

/**
 * #2886: a street-drill pin is a teardrop map pin, `PIN_W` x `PIN_H` px, whose tip sits on the site's point. The 24 px
 * diamonds (#2831) got lost among the base map's roads and labels. The whole pin is the click target.
 */
export const PIN_W = 30
export const PIN_H = 40
/** The centre of the pin's round head, where the status mark sits; the name label starts beside it. */
export const PIN_HEAD_Y = 15
/** The smallest numbered circle on the street drill. */
export const CLUSTER_MIN = 36

/**
 * A site's pin (#2845, #2886): a teardrop in the mark's colour with a white edge and a shadow, and the status mark
 * (`siteMark`, `MARK_STYLE`: the same glyphs as the key and the state map) in white inside the head. A planned site's pin
 * is white with an ink edge and an ink outline mark, as its mark is elsewhere.
 */
export function sitePinHtml(site: Pick<MapSite, 'status' | 'hasStructure'>): string {
  const mark = siteMark(site)
  const st = MARK_STYLE[mark]
  const planned = st.shape === 'diamond-outline'
  const body = planned ? '#ffffff' : st.fill
  const edge = planned ? st.stroke : '#ffffff'
  const cx = PIN_W / 2
  const r = cx - 2
  const tip = PIN_H - 1.5
  const drop = `M${cx} ${tip}C${cx - 3} ${tip - 9} ${cx - r} ${PIN_HEAD_Y + r * 0.75} ${cx - r} ${PIN_HEAD_Y}A${r} ${r} 0 1 1 ${cx + r} ${PIN_HEAD_Y}C${cx + r} ${PIN_HEAD_Y + r * 0.75} ${cx + 3} ${tip - 9} ${cx} ${tip}Z`
  const glyph = markPath(st.shape, cx, PIN_HEAD_Y, 6.5)
  return (
    `<span class="site-pin" data-pin-mark="${mark}" style="display:block;width:${PIN_W}px;height:${PIN_H}px;cursor:pointer">` +
    `<svg width="${PIN_W}" height="${PIN_H}" viewBox="0 0 ${PIN_W} ${PIN_H}" style="overflow:visible;filter:drop-shadow(0 2px 3px rgba(0,0,0,.5))" aria-hidden="true">` +
    `<path class="site-pin-body" d="${drop}" fill="${body}" stroke="${edge}" stroke-width="2.5" stroke-linejoin="round"/>` +
    `<path class="site-pin-glyph" d="${glyph}" fill="${planned ? '#ffffff' : '#ffffff'}" stroke="${planned ? st.stroke : 'none'}" stroke-width="${planned ? 2 : 0}" stroke-linejoin="round"/>` +
    `</svg></span>`
  )
}

/** A name's box on screen (px) with its rank; a lower `priority` number is placed first. */
export interface LabelBox {
  id: string
  x: number
  y: number
  w: number
  h: number
  priority: number
}

/** #2812: the rank a site's name gets when names compete for room: an operating site with a building first, then operating, under construction, planned, anything else. */
export function labelPriority(site: Pick<MapSite, 'status' | 'hasStructure'>): number {
  const st = (site.status ?? '').toLowerCase()
  if (st === 'operating') return site.hasStructure ? 0 : 1
  if (st.includes('construction')) return 2
  if (st === 'planned' || st.includes('propos')) return 3
  return 4
}

/**
 * #2812: which names to show when they would overlap. Greedy: boxes sorted by priority (ties by id, so the result never
 * depends on input order), and a box is kept only if it misses every box already kept (`pad` px of breathing room). A
 * name that can't be placed is left out; its pin stays and the name returns once the reader zooms in far enough.
 */
export function labelsToKeep(boxes: readonly LabelBox[], pad = 2): Set<string> {
  const kept: LabelBox[] = []
  const sorted = [...boxes].sort((a, b) => a.priority - b.priority || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))
  for (const b of sorted) {
    const clash = kept.some((k) => b.x < k.x + k.w + pad && k.x < b.x + b.w + pad && b.y < k.y + k.h + pad && k.y < b.y + b.h + pad)
    if (!clash) kept.push(b)
  }
  return new Set(kept.map((k) => k.id))
}
