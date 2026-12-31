// The header's place control (#1191): which place it names, and the address a pick writes. Pure, so it is tested.
// The place in the address (?state=&city=) wins over the saved location, as on the home page (CLAUDE.md: scope via URL).
import { STATE_CODES } from '../lib/usStates'
import { DATA_EXPLORER_MAP_BASE } from './dataExplorerPaths'
import { MAP_STATE_PARAM, mapDrillState, withMapState } from './mapDrill'
import { MEETING_PARAM } from './meetingTopics'
import { placesMapOf } from '../components/explorer/placesMaps'

export interface HeaderPlace {
  stateCode: string
  city: string | null
}

/** The place the header names: the URL's ?state=&city= when it carries a valid state, else the saved location. */
export function headerPlace(
  search: URLSearchParams,
  saved: { state?: string | null; city?: string | null } | null | undefined,
): HeaderPlace | null {
  const urlState = (search.get('state') ?? '').trim().toUpperCase()
  if (STATE_CODES.includes(urlState)) return { stateCode: urlState, city: (search.get('city') ?? '').trim() || null }
  const st = (saved?.state ?? '').trim().toUpperCase()
  if (!STATE_CODES.includes(st)) return null
  return { stateCode: st, city: (saved?.city ?? '').trim() || null }
}

/**
 * Where the header's Search starts (#4267): the place the header is naming, as a query string. On home or a person's page
 * that is the reader's own town; on a page showing national data it is the whole country. The search page names the place
 * on a chip that takes it off.
 */
export function searchStartQuery(shown: HeaderPlaceState): string {
  const place = shown.kind === 'scoped' || shown.kind === 'town' ? shown.place : null
  if (!place) return ''
  return `?${new URLSearchParams({ state: place.stateCode, ...(place.city ? { city: place.city } : {}) })}`
}

/** The explorer's Local issues map (a meeting topic, or its places). It keeps its open state in `map_state`, not `state`. */
const isGovernmentMap = (pathname: string, search: URLSearchParams) =>
  pathname.startsWith(DATA_EXPLORER_MAP_BASE) && (search.has(MEETING_PARAM) || placesMapOf(search) != null)

/**
 * Reels plays a state's clips at `/reels?state=AL` (#5589), and its own bar names that state. It isn't the reader's town, so
 * there the header names the saved town, Home's link carries no place, and a picked town leaves the address alone.
 */
const stateIsAFilter = (pathname: string) => pathname.replace(/\/+$/, '') === '/reels'

const isHome = (pathname: string) => (pathname.replace(/\/+$/, '') || '/') === '/'

/**
 * #2719 (owner, 8 Dec 2026): on home, the state a topic map is drilled into (`map_state`, #2304) is the page's place, so the
 * header, the searches, the headline and the numbers card all name the state the map shows. The place the page had before
 * (the address's ?state=&city=, else the saved one) comes back when the drill ends. A drill into another state drops the
 * city; into the page's own state keeps it. Null when nothing is drilled. `map_state` stays the one place in the address.
 */
export function homeDrilledPlace(
  search: URLSearchParams,
  saved: { state?: string | null; city?: string | null } | null | undefined,
): HeaderPlace | null {
  const drilled = mapDrillState(search)
  if (!drilled || !STATE_CODES.includes(drilled)) return null
  const base = headerPlace(search, saved)
  return base && base.stateCode === drilled ? base : { stateCode: drilled, city: null }
}

/** The place the address carries to the header's links and searches (#2719): ?state=&city=, or on home the drilled state. */
export function carriedPlace(pathname: string, search: URLSearchParams): { state: string; city: string | null } | null {
  if (stateIsAFilter(pathname)) return null
  const place = (isHome(pathname) ? homeDrilledPlace(search, null) : null) ?? headerPlace(search, null)
  return place ? { state: place.stateCode, city: place.city } : null
}

/**
 * Routes that read `?state=&city=` for their data (#1205). On these the header names the page's actual scope, so a page
 * showing national data never sits under a town label (CLAUDE.md, scope label rule).
 */
export const SCOPED_ROUTE_PREFIXES = [
  '/stories',
  '/search',
  '/jurisdictions',
  '/browse-topics',
  '/browse-causes',
  '/decisions-map',
  '/policy-questions',
  '/data-centers',
  '/advocacy-topics',
  '/what-people-say',
] as const

/** True when `pathname` is one of `SCOPED_ROUTE_PREFIXES` or below it (`/stories/guns`), not a lookalike (`/stories-old`). Of
 *  /meetings only the page itself is (#5596): the pages of one meeting below it are not about a scope. */
export function isScopeAwarePath(pathname: string): boolean {
  const path = pathname.replace(/\/+$/, '') || '/'
  return path === '/meetings' || SCOPED_ROUTE_PREFIXES.some((p) => path === p || path.startsWith(`${p}/`))
}

export type HeaderPlaceState =
  /** The page is scoped to this place (it is in the URL): "📍 Tuscaloosa, AL ▾". */
  | { kind: 'scoped'; place: HeaderPlace }
  /** The page shows national data and a town is saved: "📍 National · Use Tuscaloosa, AL". */
  | { kind: 'national-saved'; saved: HeaderPlace }
  /** The page shows national data and no town is saved: "📍 National · Find your town". */
  | { kind: 'national' }
  /** Home (its own level picker) or a page that isn't scope-aware: the reader's town, or none. */
  | { kind: 'town'; place: HeaderPlace | null }

/**
 * What the header's place control shows on `pathname` (#1205). `pagePlace` is the place a page is about when its address
 * names it by id, not by ?state=&city= (a town page, /jurisdiction/:id, or its weekly edition, /this-week/:id): the header
 * names that town, never the reader's saved one or "Find your town" over it (release review 2026-12-18).
 */
export function headerPlaceState(
  pathname: string,
  search: URLSearchParams,
  saved: { state?: string | null; city?: string | null } | null | undefined,
  pagePlace?: HeaderPlace | null,
): HeaderPlaceState {
  if (pagePlace) return { kind: 'scoped', place: pagePlace }
  // #2719: a drilled state is the page's place on home, ahead of National and the saved place.
  if (isHomePath(pathname)) {
    const drilled = homeDrilledPlace(search, saved)
    if (drilled) return { kind: 'town', place: drilled }
  }
  // Home with National chosen (#1285, `?scope=national`): the header says National and offers the place back in one click.
  if (isHomePath(pathname) && search.get('scope') === 'national') {
    const back = headerPlace(search, saved)
    return back ? { kind: 'national-saved', saved: back } : { kind: 'national' }
  }
  if (!isScopeAwarePath(pathname)) return { kind: 'town', place: headerPlace(stateIsAFilter(pathname) ? new URLSearchParams() : search, saved) }
  const fromUrl = headerPlace(search, null)
  if (fromUrl) return { kind: 'scoped', place: fromUrl }
  const savedPlace = headerPlace(new URLSearchParams(), saved)
  return savedPlace ? { kind: 'national-saved', saved: savedPlace } : { kind: 'national' }
}

const isHomePath = (pathname: string) => (pathname.replace(/\/+$/, '') || '/') === '/'

/** The header's place for a page about one place (`headerPlaceState`'s `pagePlace`): a state names no city. */
export function pagePlaceOf(place: { state_code?: string | null; name: string; jurisdiction_type?: string | null } | null | undefined): HeaderPlace | null {
  const st = (place?.state_code ?? '').trim().toUpperCase()
  if (!place || !STATE_CODES.includes(st)) return null
  return { stateCode: st, city: place.jurisdiction_type === 'state' ? null : place.name }
}

/**
 * Home reads `?scope=` and `?state=` on every render and flies the hero into the new map (#1511). Remounting it drops
 * that snapshot, so the new map mounts in slices and flashes. Every other page still remounts: many of them read
 * their scope once, on mount.
 */
export function placePickRemounts(pathname: string): boolean {
  return !isHomePath(pathname)
}

/**
 * The query string for the header's one-click National (#1285). On home the place stays (it's the reader's town) and
 * `scope=national` is added; on a scoped page the place is dropped, so the label, the URL and the data go national together.
 * Null when there is nothing to reset.
 */
/** A story (`/stories/:id`) walks its screens by `?screen=`; a new place starts it on its first one (#1450). */
// A story page in either form: /stories/guns or /stories/guns/alabama (#2216).
const isStoryPath = (pathname: string) => /^\/stories\/[^/]+(\/[^/]+)?\/?$/.test(pathname)

export function searchForNational(pathname: string, search: URLSearchParams, hasTown: boolean): URLSearchParams | null {
  const next = new URLSearchParams(search)
  next.delete('page')
  if (isHomePath(pathname)) {
    if (!hasTown || next.get('scope') === 'national') return null
    next.set('scope', 'national')
    // #2337: a place change resets the map's own drill (#2304), so the map follows the place.
    next.delete(MAP_STATE_PARAM)
    return next
  }
  if (!next.has('state') && !next.has('city')) return null
  next.delete('state')
  next.delete('city')
  next.delete('town')
  next.delete(MAP_STATE_PARAM)
  // The page is remounted on this change (Layout); its fresh mount reads `?screen=`, so a stale mid-story screen must not travel.
  if (isStoryPath(pathname) && next.has('screen')) next.set('screen', 'overview')
  return next
}

/** "Tuscaloosa, AL", or "AL" for a state-only place. */
export function headerPlaceLabel(p: HeaderPlace | null): string | null {
  return p ? [p.city, p.stateCode].filter(Boolean).join(', ') : null
}

/**
 * The query string after a pick. On home the saved location is the scope, so a carried place is cleared (what the home
 * picker always did); elsewhere the pick becomes the page's ?state=&city=, so the page's label and data follow it. The Local
 * government map opens on the picked town's state (#5597), under its own name for it.
 */
export function searchAfterPick(pathname: string, search: URLSearchParams, loc: { state?: string; city?: string }): URLSearchParams {
  const next = new URLSearchParams(search)
  if (stateIsAFilter(pathname)) return next
  next.delete('state')
  next.delete('city')
  next.delete('town')
  next.delete('scope')
  const st = (loc.state ?? '').trim().toUpperCase()
  if (STATE_CODES.includes(st) && isGovernmentMap(pathname, next)) return withMapState(next, st)
  if (pathname !== '/' && STATE_CODES.includes(st)) {
    next.set('state', st)
    const c = (loc.city ?? '').trim()
    if (c) next.set('city', c)
  }
  // A picked town opens on its own decisions, not on the filter the last list had (#5566).
  if (pathname === '/') for (const key of ['feed', 'topic']) next.delete(key)
  next.delete('page')
  next.delete(MAP_STATE_PARAM)
  if (isStoryPath(pathname) && next.has('screen')) next.set('screen', 'overview')
  return next
}

// --- the phone header's selector (#1301) ------------------------------------------------------------------------------

/** Home's National with a saved town kept (#1301): `?scope=national`, read by the home level. */
export const SCOPE_PARAM = 'scope'
export const SCOPE_NATIONAL = 'national'

export type PhonePlaceState =
  /** No town saved or in the address: the pin + ZIP field. */
  | { mode: 'zip' }
  /** A town: "[📍 Tuscaloosa, AL | National]"; `canToggle` false on a page with no place scope (the chip only). */
  | { mode: 'toggle'; place: string; active: 'place' | 'national'; canToggle: boolean }

type Saved = { state?: string | null; city?: string | null } | null | undefined

/** What the phone header's selector shows on `pathname`: the ZIP field, or the town and which side is active. */
export function phonePlaceState(pathname: string, search: URLSearchParams, saved: Saved, pagePlace?: HeaderPlace | null): PhonePlaceState {
  // A town page or its weekly edition (`headerPlaceState`'s `pagePlace`): the control names that town, never the saved
  // one or "Find your town" over it. The page has no National side, so the town half only (#4576).
  const pageLabel = pagePlace ? headerPlaceLabel(pagePlace) : null
  if (pageLabel) return { mode: 'toggle', place: pageLabel, active: 'place', canToggle: false }
  const fromUrl = stateIsAFilter(pathname) ? null : headerPlace(search, null)
  const savedPlace = headerPlace(new URLSearchParams(), saved)
  // #2719: a drilled state is the page's place on home, with National not selected.
  const drilledHome = isHomePath(pathname) ? homeDrilledPlace(search, saved) : null
  if (drilledHome) return { mode: 'toggle', place: headerPlaceLabel(drilledHome)!, active: 'place', canToggle: true }
  const home = (pathname.replace(/\/+$/, '') || '/') === '/'
  if (isScopeAwarePath(pathname)) {
    const place = headerPlaceLabel(fromUrl ?? savedPlace)
    if (!place) return { mode: 'zip' }
    return { mode: 'toggle', place, active: fromUrl ? 'place' : 'national', canToggle: true }
  }
  const place = headerPlaceLabel(fromUrl ?? savedPlace)
  if (!place) return { mode: 'zip' }
  if (home) return { mode: 'toggle', place, active: search.get(SCOPE_PARAM) === SCOPE_NATIONAL ? 'national' : 'place', canToggle: true }
  return { mode: 'toggle', place, active: 'place', canToggle: false }
}

/**
 * The query string after one tap on the toggle. Scope-aware pages: National clears ?state=&city= (and the page number),
 * the town side writes the saved town back. Home: National sets ?scope=national, the town side removes it. Other pages:
 * unchanged. The saved town itself is never cleared, so going back needs no retyping.
 */
export function searchForScope(pathname: string, search: URLSearchParams, target: 'place' | 'national', saved: Saved): URLSearchParams {
  const next = new URLSearchParams(search)
  next.delete(MAP_STATE_PARAM)
  const home = (pathname.replace(/\/+$/, '') || '/') === '/'
  if (isScopeAwarePath(pathname)) {
    next.delete('state')
    next.delete('city')
    next.delete('town')
    next.delete('page')
    if (isStoryPath(pathname) && next.has('screen')) next.set('screen', 'overview')
    if (target === 'place') {
      const p = headerPlace(new URLSearchParams(), saved)
      if (p) {
        next.set('state', p.stateCode)
        if (p.city) next.set('city', p.city)
      }
    }
    return next
  }
  if (home) {
    if (target === 'national') next.set(SCOPE_PARAM, SCOPE_NATIONAL)
    else next.delete(SCOPE_PARAM)
  }
  return next
}

/**
 * The weekly edition link for the header's place (#3514): "/this-week?state=AL&city=Tuscaloosa", which the
 * This week page resolves to the place's jurisdiction. Null when no town is named (National, or a state alone).
 */
export function thisWeekHref(state: HeaderPlaceState): string | null {
  const place = state.kind === 'scoped' || state.kind === 'town' ? state.place : state.kind === 'national-saved' ? state.saved : null
  if (!place?.city) return null
  return `/this-week?${new URLSearchParams({ state: place.stateCode, city: place.city }).toString()}`
}

/** Where the weekly email and the topic alerts are switched on or off: Settings → Following (#4130). */
export const SUBSCRIPTIONS_PATH = '/settings?section=account&tab=following'

/** The past newsletters of the header's place (#4130). With no town named, the page asks for one. */
export function newsletterArchiveHref(state: HeaderPlaceState): string {
  const week = thisWeekHref(state)
  return week ? `${week}&view=archive` : '/this-week?view=archive'
}
