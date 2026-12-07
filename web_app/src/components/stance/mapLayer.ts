/**
 * One layer at a time on a topic map (#2233, owner 2026-12-06; AGENTS.md "UX: simple first"): comment colours where the
 * public took a side, else the topic's locations layer (data center sites, or license plate reader cameras, #2229), else
 * the cities and towns with meetings. Never more than one. The reader can switch between comments and the locations
 * layer with `?layer=`.
 */
export type MapLayer = 'comments' | 'sites' | 'cameras' | 'cities'

/** The layers a reader can pick on the switch (cities is only a fallback). */
export type PickableLayer = 'comments' | 'sites' | 'cameras'

const LAYERS: readonly MapLayer[] = ['comments', 'sites', 'cameras', 'cities']

export function parseLayer(sp: Pick<URLSearchParams, 'get'>): MapLayer | null {
  const v = sp.get('layer')
  return v && (LAYERS as readonly string[]).includes(v) ? (v as MapLayer) : null
}

export interface LayerChoice {
  layer: MapLayer
  /** True when the map shows something other than comments because no comment took a side. */
  fellBack: boolean
  /** #2393: the reader asked for the locations layer and its locations are still loading; show a loading state, not comments. */
  pending?: boolean
  /** #2393: the reader asked for this locations layer but none could be drawn here (none mapped, or the request failed). */
  missing?: 'sites' | 'cameras'
}

/**
 * #2405: a requested locations layer the topic doesn't have is no request at all. `?layer=sites` stays in the link when
 * the reader moves from data centers to another topic, and must not bring a data center layer with it.
 */
export function ownLayer(requested: MapLayer | null, locations: 'sites' | 'cameras' | null): MapLayer | null {
  if ((requested === 'sites' || requested === 'cameras') && requested !== locations) return null
  return requested
}

export function resolveLayer(o: { requested: MapLayer | null; hasSides: boolean; hasSites: boolean; hasCameras?: boolean; sitesPending?: boolean }): LayerChoice {
  const plain: MapLayer = o.hasSites ? 'sites' : o.hasCameras ? 'cameras' : 'cities'
  if (o.requested === 'sites' && o.hasSites) return { layer: 'sites', fellBack: false }
  // #2393: a drilled state keeps the reader's layer. While its locations load it waits for them instead of flashing
  // comments; if none can be drawn, it says so rather than switching silently.
  if (o.requested === 'sites' && o.sitesPending) return { layer: 'sites', fellBack: false, pending: true }
  if (o.requested === 'sites') {
    const rest = resolveLayer({ ...o, requested: null, hasSites: false, sitesPending: false })
    return { ...rest, missing: 'sites' }
  }
  if (o.requested === 'cameras' && o.hasCameras) return { layer: 'cameras', fellBack: false }
  if (o.requested === 'cities') return { layer: 'cities', fellBack: false }
  if (o.hasSides) return { layer: 'comments', fellBack: false }
  return { layer: plain, fellBack: true }
}

export function layerNote(c: LayerChoice, placeName?: string | null): string | null {
  if (c.missing === 'sites') {
    const shows = c.layer === 'comments' ? 'comments' : c.layer === 'cameras' ? 'license plate reader cameras' : 'the cities and towns with meetings'
    return `No data center locations are mapped in ${placeName || 'this area'} yet, so the map shows ${shows}.`
  }
  if (!c.fellBack) return null
  if (c.layer === 'sites') return 'No public comments took a side here yet, so the map shows data center locations.'
  if (c.layer === 'cameras') return 'No public comments took a side here yet, so the map shows license plate reader cameras.'
  return 'No public comments took a side here yet, so the map shows the cities and towns with meetings.'
}

export const LAYER_WORDS: Record<PickableLayer, string> = { comments: 'Comments', sites: 'Data center locations', cameras: 'Camera locations' }
