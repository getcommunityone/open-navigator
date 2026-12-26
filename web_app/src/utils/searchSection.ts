/**
 * Search is a section at the end of home (#5277, #5385); `/search` is also a page. These are the addresses, labels and the glide to it. Doc: web_docs/docs/development/top-navigation-decision.md.
 */
import { expandStateName } from './formatters'

export const SEARCH_SECTION_ID = 'search'
export const SEARCH_HASH = `#${SEARCH_SECTION_ID}`

/** History state on the search's own address changes (a new word, a filter): the reader is already there. */
export const SEARCH_OWN_STATE = { searchOwn: true }

/** The one town home's search is held to. */
export interface SearchPlace {
  stateCode: string
  city: string
  label: string
  /** A county reader: the search is held by county (its own government and its towns), not by a city of that name. */
  countyFips?: string
}

/**
 * The reader's town as search's place. `record` is the town's place record: for a county it carries the county's FIPS.
 * Until it answers, the search is held to the county government by name, which is never wider than the label.
 */
export function townSearchPlace(
  town: { stateCode: string; name: string },
  record: { jurisdiction_type?: string | null; county_geoid?: string | null } | null | undefined,
): SearchPlace {
  const place = { stateCode: town.stateCode, city: town.name, label: searchScopeLabel(town.stateCode, town.name) }
  return record?.jurisdiction_type === 'county' && record.county_geoid ? { ...place, countyFips: record.county_geoid } : place
}

/**
 * Kinds of result a town's search leaves out: the API can't hold them to one town (state bills come back for any town in
 * the state; questions, causes and grant opportunities are national lists).
 */
export const TOWN_LEFT_OUT: readonly string[] = ['bills', 'questions', 'causes', 'grant_opportunities']

/** "Tuscaloosa, Alabama", "Alabama" or "National". */
export function searchScopeLabel(stateCode: string, city: string): string {
  if (!stateCode) return 'National'
  const state = expandStateName(stateCode) || stateCode
  return city ? `${city}, ${state}` : state
}

/** The address parameters that are a search, beyond the place a page already reads. */
const SEARCH_KEYS = [
  'q', 'types', 'tab', 'page', 'sort', 'topic_id', 'cause_id', 'question_id', 'full_text', 'jurisdiction_details',
  'ein', 'document_type', 'ntee', 'org_type', 'date_from', 'date_to', 'body', 'county_fips', 'type', 'subtype',
]

export function asksForSearch(search: string): boolean {
  const params = new URLSearchParams(search)
  return SEARCH_KEYS.some((key) => params.has(key))
}

/** The page that ends with a search section: home (#5385). `/search` stays a page of its own. */
export function hasSearchSection(pathname: string): boolean {
  return pathname === '/'
}

/**
 * Where "Search" goes: the section of this page when it has one (its own address is kept), else home's, with
 * the header's place (`placeQuery`, "?state=AL&city=Tuscaloosa" or ""). `term` fills the box.
 */
export function sectionSearchHref(pathname: string, search: string, placeQuery: string, term = ''): string {
  const here = hasSearchSection(pathname)
  const params = new URLSearchParams(here ? search : placeQuery)
  if (term) {
    params.set('q', term)
    params.delete('tab')
    params.delete('page')
  }
  const text = params.toString()
  return `${here ? pathname : '/'}${text ? `?${text}` : ''}${SEARCH_HASH}`
}

/**
 * True when a change of address should leave the scroll alone: Back or Forward within a page that ends with search. The
 * first search adds `#search`; going back removes it, and the browser puts the reader where they were.
 */
export function keepsScroll(previousPath: string | null, pathname: string, navType: string): boolean {
  return previousPath === pathname && navType === 'POP' && hasSearchSection(pathname)
}

const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false

/** How long the glide keeps the section in place while the page above it is still loading. */
const SETTLE_MS = 8000
const TICK_MS = 200

let stopLast: (() => void) | null = null

/** Stop keeping the section in place. */
export function stopJump(): void {
  stopLast?.()
}

/**
 * Glide to the section (at once under reduced motion) and keep it there while content above loads late and moves it.
 * The first touch, wheel, click or key from the reader ends that.
 */
export function jumpToSection(el: HTMLElement | null): void {
  stopJump()
  if (!el) return
  const go = () => el.scrollIntoView?.({ block: 'start', behavior: (reducedMotion() ? 'instant' : 'smooth') as ScrollBehavior })
  const margin = parseFloat(window.getComputedStyle(el).scrollMarginTop) || 0
  const where = () => el.getBoundingClientRect().top + window.scrollY
  let lastTop = where()
  let lastY = window.scrollY
  let ticks = 0
  // `popstate`: Back or Forward puts the reader somewhere else, and the glide must not pull them back.
  const inputs = ['wheel', 'touchstart', 'pointerdown', 'keydown', 'popstate'] as const
  const stop = () => {
    window.clearInterval(timer)
    inputs.forEach((name) => window.removeEventListener(name, stop))
    stopLast = null
  }
  go()
  const timer = window.setInterval(() => {
    if (!el.isConnected || ++ticks > SETTLE_MS / TICK_MS) return stop()
    const top = where()
    const moved = Math.abs(top - lastTop) > 2
    const still = Math.abs(window.scrollY - lastY) < 2
    const off = Math.abs(el.getBoundingClientRect().top - margin) > 4
    lastTop = top
    lastY = window.scrollY
    if (off && (moved || still)) go()
  }, TICK_MS)
  inputs.forEach((name) => window.addEventListener(name, stop, { passive: true }))
  stopLast = stop
}
