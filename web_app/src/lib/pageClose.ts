import { PLAIN_NAMES } from '../utils/plainNames'
/**
 * Where a page's Close (x) goes (#1405). In-app history first: if the entry before this one is ours, Close goes back to it
 * (`navigate(-1)`). Otherwise it goes home, keeping the scope (`?state=&city=` / `?scope=`) and `?topic=`. The scope is never
 * dropped: when the place was changed on this page, Close goes to the previous page with the page's current scope applied.
 */

export const SCOPE_KEYS = ['state', 'city', 'scope', 'topic'] as const

export interface TrailEntry {
  pathname: string
  search: string
}

export type CloseDestination = { kind: 'back'; label: string } | { kind: 'to'; to: string; label: string }

// The entries of this tab's history, keyed by react-router's history index, so "the previous entry" is exact after Back too.
const trail = new Map<number, TrailEntry>()

/** The history index react-router keeps in `history.state` (0 for the first entry of the tab). */
export function historyIndex(): number {
  const idx = (window.history.state as { idx?: number } | null)?.idx
  return typeof idx === 'number' ? idx : 0
}

export function recordLocation(entry: TrailEntry, idx: number = historyIndex()): void {
  trail.set(idx, { pathname: entry.pathname, search: entry.search })
}

export function previousEntry(idx: number = historyIndex()): TrailEntry | null {
  return idx > 0 ? (trail.get(idx - 1) ?? null) : null
}

export function scopeParams(search: string): URLSearchParams {
  const from = new URLSearchParams(search.replace(/^\?/, ''))
  const out = new URLSearchParams()
  for (const k of SCOPE_KEYS) {
    const v = from.get(k)
    if (v) out.set(k, v)
  }
  return out
}

const LABELS: Record<string, string> = {
  '': 'home',
  search: 'search results',
  'browse-topics': 'browse topics',
  'browse-causes': 'browse causes',
  'data-explorer': PLAIN_NAMES.explore,
  jurisdictions: 'jurisdictions',
  jurisdiction: 'the jurisdiction',
  decisions: 'the decision',
  meetings: 'the meeting',
  bodies: 'the body',
  community: 'the community page',
  stories: 'data stories',
  organizations: 'the organization',
  nonprofits: 'nonprofits',
  settings: 'settings',
}

export function placeLabel(pathname: string): string {
  const seg = pathname.split('/')[1] ?? ''
  return LABELS[seg] ?? 'the previous page'
}

const sameScope = (a: URLSearchParams, b: URLSearchParams) => SCOPE_KEYS.every((k) => (a.get(k) ?? '') === (b.get(k) ?? ''))

export function closeDestination(current: TrailEntry, prev: TrailEntry | null): CloseDestination {
  const scope = scopeParams(current.search)
  if (prev && prev.pathname !== current.pathname) {
    const prevScope = scopeParams(prev.search)
    // The page carries no scope of its own, or the same one: plain Back keeps whatever the previous page had.
    if (scope.size === 0 || sameScope(scope, prevScope)) return { kind: 'back', label: placeLabel(prev.pathname) }
    // The place was changed here: go to the previous page with this page's scope, never the stale one.
    const qs = new URLSearchParams(prev.search.replace(/^\?/, ''))
    for (const k of SCOPE_KEYS) qs.delete(k)
    scope.forEach((v, k) => qs.set(k, v))
    const q = qs.toString()
    return { kind: 'to', to: `${prev.pathname}${q ? `?${q}` : ''}`, label: placeLabel(prev.pathname) }
  }
  const q = scope.toString()
  return { kind: 'to', to: `/${q ? `?${q}` : ''}`, label: 'home' }
}

/**
 * Top-level pages reached from the site menu or the footer. They have no floating Close (#4568, #4594).
 * Home and Settings are hubs too; Settings is a dialog with its own Close.
 * A one-segment page that is not in this set (`/where-towns-stand`, `/decision-stance`) is a sub-page and keeps Close.
 */
export const HUBS: ReadonlySet<string> = new Set([
  '/',
  '/settings',
  '/stories',
  '/what-people-say',
  '/meetings',
  '/search',
  '/browse-topics',
  '/jurisdictions',
  '/nonprofits',
  '/your-town',
  '/alerts',
  '/policy-questions',
  '/decisions-map',
  '/how-it-works',
  '/chat',
  '/about',
  '/corrections',
  '/research',
  '/partners',
  '/profile',
  '/this-week',
  '/explore',
  '/developers',
  '/data-explorer',
])

/**
 * Close shows on a sub-page. Hubs are named in `HUBS` rather than counted by path segments, so a one-segment sub-page
 * still has Close. A story carries its own Close.
 */
export function showsPageClose(pathname: string): boolean {
  const path = pathname.replace(/\/+$/, '') || '/'
  if (/^\/stories\/[^/]+/.test(path)) return false
  // Maps in the menu opens the map itself, at an address of its own (#5774).
  if (/^\/data-explorer\/map(\/|$)/.test(path)) return false
  // My Town in the menu opens a town's front page, and its breadcrumb is the way up (#5765).
  if (/^\/jurisdiction\/[^/]+$/.test(path)) return false
  return !HUBS.has(path)
}
