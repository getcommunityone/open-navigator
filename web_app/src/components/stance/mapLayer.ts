/**
 * One layer at a time on a topic map (#2233, owner 2026-12-06; AGENTS.md "UX: simple first"): comment colours where the
 * public took a side, else the topic's locations layer (data center sites, or license plate reader cameras, #2229), else
 * the cities and towns with meetings. Never more than one. The reader can switch between comments and the locations
 * layer with `?layer=`.
 */
export type MapLayer = 'comments' | 'sites' | 'cameras' | 'cities' | 'shelters' | 'jobs'

/** The layers a reader can pick on the switch (cities is only a fallback). */
export type PickableLayer = 'comments' | 'sites' | 'cameras' | 'shelters' | 'jobs'

const LAYERS: readonly MapLayer[] = ['comments', 'sites', 'cameras', 'cities', 'shelters', 'jobs']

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
  /** #2400: the state's speakers took sides on the national map but none could be placed on a town: show the towns and say the split. */
  unplaced?: boolean
}

/** #2400: the state-wide split that couldn't be placed on any town, for the note. */
export interface UnplacedSplit {
  against: number
  for: number
}

/**
 * #2405: a requested locations layer the topic doesn't have is no request at all. `?layer=sites` stays in the link when
 * the reader moves from data centers to another topic, and must not bring a data center layer with it.
 */
export function ownLayer(requested: MapLayer | null, locations: 'sites' | 'cameras' | 'shelters' | 'jobs' | null): MapLayer | null {
  if ((requested === 'sites' || requested === 'cameras' || requested === 'shelters' || requested === 'jobs') && requested !== locations) return null
  return requested
}

/** #2675: the homelessness story's locations layer is shelters; the maps draw it with the sites machinery, as layer `sites`. */
export const SHELTERS_SLUG = 'homelessness-and-shelters'
/** #2709: the Jobs and workforce story's locations layer is American Job Centers, drawn the same way. */
export const JOBS_SLUG = 'jobs-and-workforce'
export type SiteKind = 'datacenters' | 'shelters' | 'jobs'

/** Shown with the shelter layer: domestic violence shelters are never mapped or counted. */
export const SHELTER_PRIVACY_NOTE = 'Domestic violence shelters are left out to keep their locations private.'


export function resolveLayer(o: { requested: MapLayer | null; hasSides: boolean; hasSites: boolean; hasCameras?: boolean; sitesPending?: boolean; unplacedSides?: boolean }): LayerChoice {
  // #2675: `?layer=shelters` is the locations layer, drawn as `sites`.
  if (o.requested === 'shelters' || o.requested === 'jobs') return resolveLayer({ ...o, requested: 'sites' })
  // #2400: sides the national map shows but no town can carry. Never an empty comments map: the towns with meetings, and a
  // note with the state-wide split. A reader who asked for the locations layer still gets it.
  if (!o.hasSides && o.unplacedSides && (o.requested == null || o.requested === 'comments' || o.requested === 'cities'))
    return { layer: 'cities', fellBack: true, unplaced: true }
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
  // #2407 (owner: "If am on comments and go from national to state it should stay on comments"): Comments, asked for or
  // the default, never turns into a locations layer on its own. With no sides here it shows the towns with meetings.
  if (o.requested == null || o.requested === 'comments') return { layer: 'cities', fellBack: true }
  return { layer: plain, fellBack: true }
}

export function layerNote(c: LayerChoice, placeName?: string | null, split?: UnplacedSplit | null, kind: SiteKind = 'datacenters'): string | null {
  if (c.unplaced && split) return unplacedSplitNote(split, placeName)
  const what = kind === 'shelters' ? 'shelter' : kind === 'jobs' ? 'job center' : 'data center'
  if (c.missing === 'sites') {
    const shows = c.layer === 'comments' ? 'comments' : c.layer === 'cameras' ? 'license plate reader cameras' : 'the cities and towns with meetings'
    return `No ${what} locations are mapped in ${placeName || 'this area'} yet, so the map shows ${shows}.`
  }
  if (!c.fellBack) return null
  if (c.layer === 'sites') return `No public comments took a side here yet, so the map shows ${what} locations.`
  if (c.layer === 'cameras') return 'No public comments took a side here yet, so the map shows license plate reader cameras.'
  return 'No public comments took a side here yet, so the map shows the cities and towns with meetings.'
}

export const LAYER_WORDS: Record<PickableLayer, string> = { comments: 'Comments', sites: 'Data center locations', cameras: 'Camera locations', shelters: 'Shelter locations', jobs: 'Job centers' }

/** "Across Alabama: 6 against, 9 for; not yet placed on towns." (#2400). A side with no speakers is left out. */
export function unplacedSplitNote(split: UnplacedSplit, placeName?: string | null): string {
  const parts = [split.against > 0 ? `${split.against.toLocaleString('en-US')} against` : null, split.for > 0 ? `${split.for.toLocaleString('en-US')} for` : null].filter(Boolean)
  return `Across ${placeName || 'this state'}: ${parts.join(', ')}; not yet placed on towns.`
}

/**
 * #2424: only the data-centers topic shows data center sites. The site query is disabled on other topics, but a disabled
 * query still returns the data cached by a data-centers visit to the same state, which brought the option back.
 */
export function topicSites<T>(topicSlug: string | null | undefined, sites: T[] | null | undefined): T[] | null {
  return topicSlug === 'data-centers' || topicSlug === SHELTERS_SLUG || topicSlug === JOBS_SLUG ? (sites ?? null) : null
}

