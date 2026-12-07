/**
 * One layer at a time on a topic map (#2233, owner 2026-12-06; AGENTS.md "UX: simple first"): comment colours where the
 * public took a side, else data center locations (the data-centers topic), else the cities and towns with meetings. Never
 * more than one. The reader can switch between comments and data center locations with `?layer=`.
 */
export type MapLayer = 'comments' | 'sites' | 'cities'

const LAYERS: readonly MapLayer[] = ['comments', 'sites', 'cities']

export function parseLayer(sp: Pick<URLSearchParams, 'get'>): MapLayer | null {
  const v = sp.get('layer')
  return v && (LAYERS as readonly string[]).includes(v) ? (v as MapLayer) : null
}

export interface LayerChoice {
  layer: MapLayer
  /** True when the map shows something other than comments because no comment took a side. */
  fellBack: boolean
}

export function resolveLayer(o: { requested: MapLayer | null; hasSides: boolean; hasSites: boolean }): LayerChoice {
  const plain: MapLayer = o.hasSites ? 'sites' : 'cities'
  if (o.requested === 'sites' && o.hasSites) return { layer: 'sites', fellBack: false }
  if (o.requested === 'cities') return { layer: 'cities', fellBack: false }
  if (o.hasSides) return { layer: 'comments', fellBack: false }
  return { layer: plain, fellBack: true }
}

export function layerNote(c: LayerChoice): string | null {
  if (!c.fellBack) return null
  return c.layer === 'sites'
    ? 'No public comments took a side here yet, so the map shows data center locations.'
    : 'No public comments took a side here yet, so the map shows the cities and towns with meetings.'
}

export const LAYER_WORDS: Record<'comments' | 'sites', string> = { comments: 'Comments', sites: 'Data center locations' }
