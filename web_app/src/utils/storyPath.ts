// A story's state page as a path URL (#2216): /stories/<slug>/<state-slug>, e.g. /stories/guns/new-york.
// `?state=XX` still works: StoryRoute rewrites it to the path form, and the server's canonical names the path form.
// The state slug is the lowercase, hyphenated state name from data/seo/states.json (the server's `state_slug`).
// `?city=` and every other story parameter stay in the query string.
import stateNames from '../data/seo/states.json'

const NAMES: Record<string, string> = stateNames

/** `"NY"` -> `"new-york"`; null for anything that isn't a state in states.json. */
export function stateSlug(code: string | null | undefined): string | null {
  const name = NAMES[(code ?? '').trim().toUpperCase()]
  return name ? name.trim().toLowerCase().replace(/\s+/g, '-') : null
}

const CODE_BY_SLUG: Record<string, string> = Object.fromEntries(Object.keys(NAMES).map((c) => [stateSlug(c)!, c]))

/** `"new-york"` -> `"NY"`; null for anything that isn't a state slug. */
export function stateFromSlug(slug: string | null | undefined): string | null {
  return CODE_BY_SLUG[(slug ?? '').trim().toLowerCase()] ?? null
}

/** `/stories/guns/new-york` for a state, `/stories/guns` for none (or a code that isn't a state). */
export function storyStatePath(storyId: string, stateCode: string | null | undefined): string {
  const base = `/stories/${encodeURIComponent(storyId)}`
  const s = stateSlug(stateCode)
  return s ? `${base}/${s}` : base
}

/**
 * A story link in the path form: `/stories/guns/alabama?city=…&screen=overview`. `query` may carry `state` (it moves into
 * the path) and any other story parameter; a leading `?` is fine.
 */
export function storyHref(storyId: string, stateCode: string | null | undefined, query?: string | URLSearchParams): string {
  const q = new URLSearchParams(query ?? '')
  const st = stateCode ?? q.get('state')
  q.delete('state')
  if (!stateSlug(st)) q.delete('city')
  const qs = q.toString()
  return `${storyStatePath(storyId, st)}${qs ? `?${qs}` : ''}`
}

const STORY_PATH = /^\/stories\/([^/]+)(?:\/([^/]+))?\/?$/

/** The story and the state slug a path names, or null when it isn't a story page. */
export function parseStoryPath(pathname: string): { storyId: string; stateSlug: string | null } | null {
  const m = STORY_PATH.exec(pathname)
  if (!m) return null
  return { storyId: decodeURIComponent(m[1]!), stateSlug: m[2] ? decodeURIComponent(m[2]) : null }
}

/**
 * The address in the query form every scope reader understands (`/stories/guns?state=NY&…`). A path URL's state moves
 * into `?state=` (an explicit `?state=` wins, as when the header just picked a new place); any other address is returned
 * as it is. The header and the story pages read their place through this, so both URL forms name the same scope.
 */
export function queryFormLocation(pathname: string, search: string | URLSearchParams): { pathname: string; search: URLSearchParams } {
  const q = new URLSearchParams(search)
  const story = parseStoryPath(pathname)
  if (!story || !story.stateSlug) return { pathname, search: q }
  const code = stateFromSlug(story.stateSlug)
  if (code && !q.get('state')) q.set('state', code)
  return { pathname: `/stories/${encodeURIComponent(story.storyId)}`, search: q }
}

/**
 * The canonical path-form address for a story page in either form, or null when the address is already canonical (or
 * isn't a story page). `?state=XX` moves into the path; a path state that isn't a state is dropped.
 */
export function canonicalStoryLocation(pathname: string, search: string | URLSearchParams): string | null {
  const story = parseStoryPath(pathname)
  if (!story) return null
  const { search: q } = queryFormLocation(pathname, search)
  const href = storyHref(story.storyId, null, q)
  const here = new URLSearchParams(search).toString()
  const current = `${pathname.replace(/\/+$/, '')}${here ? `?${here}` : ''}`
  return href === current ? null : href
}
