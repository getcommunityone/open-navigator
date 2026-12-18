/**
 * One layer at a time on a topic map (#2233, owner 2026-12-06; AGENTS.md "UX: simple first"). Comments shade the regions
 * (a state's counties, the states nationally): for and against colours where the public took a side, else one sequential
 * shade by real meetings (#2916). Dots appear only on a locations layer (data center sites, cameras, shelters, job
 * centers), which the reader picks with `?layer=`. Never more than one.
 */
export type MapLayer = 'comments' | 'sites' | 'cameras' | 'shelters' | 'jobs' | 'health' | 'crashes' | 'venues' | 'stations' | 'rules'

/** The layers a reader can pick on the switch. */
export type PickableLayer = 'comments' | 'sites' | 'cameras' | 'shelters' | 'jobs' | 'health' | 'crashes' | 'venues' | 'stations' | 'rules'

const LAYERS: readonly MapLayer[] = ['comments', 'sites', 'cameras', 'shelters', 'jobs', 'health', 'crashes', 'venues', 'stations', 'rules']

/** #2916: an old `?layer=cities` link is a request for Comments now. */
const LEGACY_CITIES = 'cities'

export function parseLayer(sp: Pick<URLSearchParams, 'get'>): MapLayer | null {
  const v = sp.get('layer')
  if (v === LEGACY_CITIES) return 'comments'
  return v && (LAYERS as readonly string[]).includes(v) ? (v as MapLayer) : null
}

export interface LayerChoice {
  layer: MapLayer
  /** True when the map shows a locations layer because no comment took a side (Comments never falls back to dots). */
  fellBack: boolean
  /** #2393: the reader asked for the locations layer and its locations are still loading; show a loading state, not comments. */
  pending?: boolean
  /** #2393: the reader asked for this locations layer but none could be drawn here (none mapped, or the request failed). */
  missing?: 'sites' | 'cameras'
  /** #2400: the state's speakers took sides on the national map but none could be placed on a county: shade by meetings and say the split. */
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
export function ownLayer(requested: MapLayer | null, locations: 'sites' | 'cameras' | 'shelters' | 'jobs' | 'health' | 'crashes' | 'venues' | 'stations' | 'rules' | null): MapLayer | null {
  if ((requested === 'sites' || requested === 'cameras' || requested === 'shelters' || requested === 'jobs' || requested === 'health' || requested === 'crashes' || requested === 'venues' || requested === 'stations' || requested === 'rules') && requested !== locations) return null
  return requested
}

/** #2675: the homelessness story's locations layer is shelters; the maps draw it with the sites machinery, as layer `sites`. */
export const SHELTERS_SLUG = 'homelessness-and-shelters'
/** #2709: the Jobs and workforce story's locations layer is American Job Centers, drawn the same way. */
export const JOBS_SLUG = 'jobs-and-workforce'
/** #2960: the Access to health care story's locations layer is HRSA health centers, drawn as its own server-clustered map (like cameras). */
export const HEALTH_SLUG = 'access-to-health-care'
/** #4022: the Traffic safety story's locations layer is deadly road crashes, its own server-clustered map. */
export const TRAFFIC_SLUG = 'traffic-safety'
/** #3978: the Entertainment story's locations layer is music venues and parks from OpenStreetMap, its own server-clustered map. */
export const ENTERTAINMENT_SLUG = 'entertainment'
/** #3102: the Short-term rentals story's second layer: where a place's own law allows them, by area. */
export const RENTALS_SLUG = 'short-term-rentals'
/** #4220: the Fire and EMS and Police staffing stories' locations layer is USGS stations, one layer id with a kind for each topic. */
export const FIRE_EMS_SLUG = 'fire-and-ems'
export const POLICE_SLUG = 'police-staffing'
/** The kind of station a topic maps, or null when the topic has none. */
export function stationKindOf(slug: string | null | undefined): 'fire_ems' | 'police' | null {
  return slug === FIRE_EMS_SLUG ? 'fire_ems' : slug === POLICE_SLUG ? 'police' : null
}
export type SiteKind = 'datacenters' | 'shelters' | 'jobs'

/** Shown with the shelter layer: domestic violence shelters are never mapped or counted. */
export const SHELTER_PRIVACY_NOTE = 'Domestic violence shelters are left out to keep their locations private.'


export function resolveLayer(o: { requested: MapLayer | null; hasSides: boolean; hasSites: boolean; hasCameras?: boolean; hasHealth?: boolean; hasCrashes?: boolean; hasVenues?: boolean; hasStations?: boolean; hasRules?: boolean; sitesPending?: boolean; unplacedSides?: boolean }): LayerChoice {
  // #2960: `?layer=health` is the health center map; a topic without it never gets here (ownLayer), and Comments stays the default.
  if (o.requested === 'health') return o.hasHealth ? { layer: 'health', fellBack: false } : resolveLayer({ ...o, requested: null })
  // #4022: `?layer=crashes` is the deadly crashes map, on Traffic safety only.
  if (o.requested === 'crashes') return o.hasCrashes ? { layer: 'crashes', fellBack: false } : resolveLayer({ ...o, requested: null })
  // #3978: `?layer=venues` is the venues and parks map, on Entertainment only.
  if (o.requested === 'venues') return o.hasVenues ? { layer: 'venues', fellBack: false } : resolveLayer({ ...o, requested: null })
  // #4220: `?layer=stations` is the fire and EMS or police stations map, on those two topics only.
  if (o.requested === 'stations') return o.hasStations ? { layer: 'stations', fellBack: false } : resolveLayer({ ...o, requested: null })
  // #3102: `?layer=rules` shows only where a place's law has been read; anywhere else the map stays on Comments.
  if (o.requested === 'rules') return o.hasRules ? { layer: 'rules', fellBack: false } : resolveLayer({ ...o, requested: null })
  // #2675: `?layer=shelters` is the locations layer, drawn as `sites`.
  if (o.requested === 'shelters' || o.requested === 'jobs') return resolveLayer({ ...o, requested: 'sites' })
  // #2400: sides the national map shows but no town can carry. Never an empty comments map: the counties shade by their
  // meetings, with a note giving the state-wide split. A reader who asked for the locations layer still gets it.
  if (!o.hasSides && o.unplacedSides && (o.requested == null || o.requested === 'comments'))
    return { layer: 'comments', fellBack: false, unplaced: true }
  const plain: MapLayer = o.hasSites ? 'sites' : o.hasCameras ? 'cameras' : 'comments'
  if (o.requested === 'sites' && o.hasSites) return { layer: 'sites', fellBack: false }
  // #2393: a drilled state keeps the reader's layer. While its locations load it waits for them instead of flashing
  // comments; if none can be drawn, it says so rather than switching silently.
  if (o.requested === 'sites' && o.sitesPending) return { layer: 'sites', fellBack: false, pending: true }
  if (o.requested === 'sites') {
    const rest = resolveLayer({ ...o, requested: null, hasSites: false, sitesPending: false })
    return { ...rest, missing: 'sites' }
  }
  if (o.requested === 'cameras' && o.hasCameras) return { layer: 'cameras', fellBack: false }
  if (o.hasSides) return { layer: 'comments', fellBack: false }
  // #2407 (owner: "If am on comments and go from national to state it should stay on comments"): Comments, asked for or
  // the default, never turns into a locations layer on its own. With no sides here its regions shade by meetings (#2916).
  if (o.requested == null || o.requested === 'comments') return { layer: 'comments', fellBack: false }
  return { layer: plain, fellBack: plain !== 'comments' }
}

export function layerNote(c: LayerChoice, placeName?: string | null, split?: UnplacedSplit | null, kind: SiteKind = 'datacenters'): string | null {
  if (c.unplaced && split) return unplacedSplitNote(split, placeName)
  const what = kind === 'shelters' ? 'shelter' : kind === 'jobs' ? 'job center' : 'data center'
  if (c.missing === 'sites') {
    const shows = c.layer === 'cameras' ? 'license plate reader cameras' : 'meetings by county'
    return `No ${what} locations are mapped in ${placeName || 'this area'} yet, so the map shows ${shows}.`
  }
  if (!c.fellBack) return null
  if (c.layer === 'sites') return `No public comments took a side here yet, so the map shows ${what} locations.`
  if (c.layer === 'cameras') return 'No public comments took a side here yet, so the map shows license plate reader cameras.'
  return null
}

export const LAYER_WORDS: Record<PickableLayer, string> = { comments: 'Comments', sites: 'Data center locations', cameras: 'Camera locations', shelters: 'Shelter locations', jobs: 'Job centers', health: 'Health center locations', crashes: 'Deadly crashes', venues: 'Venues and parks', stations: 'Stations', rules: 'Where it’s allowed' }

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

/** A place the left column might show. Only `status` decides which topic it belongs to. */
export interface PlaceCardSite {
  status: string | null
}

/**
 * #3979: the home map stays mounted when the reader changes topic, so a shelter card opened on
 * Homelessness and shelters used to remain under "So far" and "What happens next" on Entertainment.
 * The card shows only when every place belongs to this topic. A topic with no locations layer, and a
 * fresh load that has not opened a place, show none.
 */
export function topicPlaceCard<T extends PlaceCardSite>(slug: string | null | undefined, sites: readonly T[] | null | undefined): readonly T[] | null {
  if (!slug || !sites || sites.length === 0) return null
  const kind = slug === SHELTERS_SLUG ? 'shelter' : slug === JOBS_SLUG ? 'job_center' : slug === 'data-centers' ? 'data_center' : null
  if (!kind) return null
  const belongs = (s: PlaceCardSite) =>
    kind === 'shelter' ? s.status === 'shelter' : kind === 'job_center' ? s.status === 'job_center' : s.status !== 'shelter' && s.status !== 'job_center'
  return sites.every(belongs) ? sites : null
}

/** The topic a map's location flags stand for, when that map is not given a slug. */
export function locationTopicSlug(o: { shelterLayer?: boolean; jobLayer?: boolean; siteLayer?: boolean }): string | null {
  if (o.shelterLayer) return SHELTERS_SLUG
  if (o.jobLayer) return JOBS_SLUG
  if (o.siteLayer) return 'data-centers'
  return null
}

