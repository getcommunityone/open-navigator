import { useEffect } from 'react'
import { useLocation, useNavigate, useNavigationType } from 'react-router-dom'
import { queryFormLocation } from '../utils/storyPath'
import { useLocation as useLocationContext } from '../contexts/LocationContext'
import { placePickRemounts, searchAfterPick } from '../utils/headerPlace'
import { PLACE_PICK_STATE } from './usePlacePick'

/** When the reader last picked a place in the header (ms), set by `usePlacePick` (#2426). */
export const PICKED_AT_KEY = 'place_picked_at'
/** History entry key → when this tab first showed it (ms), so Back can tell an entry from before the last pick. */
const SEEN_KEY = 'place_entry_seen'
const SEEN_CAP = 200

const PLACE_KEYS = ['state', 'city', 'scope'] as const

/**
 * #2426 (owner: "if i search for tuscaloosa and select it should be sticky if i hit back it is changing"): the search an
 * entry reached with Back should have, or null to leave it. Only an entry first shown before the last pick, whose address
 * names another place than the picked one, is rewritten, the same way a pick rewrites an address (`searchAfterPick`).
 */
export function stickyRewrite(o: {
  pathname: string
  search: URLSearchParams
  saved: { state?: string | null; city?: string | null } | null | undefined
  seenAt: number
  pickedAt: number
}): URLSearchParams | null {
  if (!o.pickedAt || !o.saved?.state || o.seenAt >= o.pickedAt) return null
  const next = searchAfterPick(o.pathname, o.search, { state: o.saved.state ?? '', city: o.saved.city ?? '' })
  const differs = PLACE_KEYS.some((k) => (o.search.get(k) ?? '') !== (next.get(k) ?? ''))
  return differs ? next : null
}

export function markPlacePicked(at = Date.now()): void {
  try {
    sessionStorage.setItem(PICKED_AT_KEY, String(at))
  } catch {
    /* storage off: Back keeps the old behaviour */
  }
}

function readSeen(): Record<string, number> {
  try {
    return JSON.parse(sessionStorage.getItem(SEEN_KEY) || '{}') as Record<string, number>
  } catch {
    return {}
  }
}

function writeSeen(seen: Record<string, number>): void {
  const keys = Object.keys(seen)
  const kept = keys.length > SEEN_CAP ? Object.fromEntries(keys.slice(-SEEN_CAP).map((k) => [k, seen[k]!])) : seen
  try {
    sessionStorage.setItem(SEEN_KEY, JSON.stringify(kept))
  } catch {
    /* storage off */
  }
}

/**
 * When this tab first showed a history entry. React Router calls the first entry of every page load `default`, so a link,
 * bookmark or typed address (`loadType` "navigate") opened after a pick would look like a page from before it, and its
 * place would be swapped for the reader's town (#4273). It counts as new. A reload or the browser's Back doesn't.
 */
export function entrySeenAt(o: {
  seen: Record<string, number>
  key: string
  now: number
  /** The first entry this page load shows. */
  first: boolean
  loadType: string | undefined
}): number {
  return o.first && o.loadType === 'navigate' ? o.now : o.seen[o.key] ?? o.now
}

function loadType(): string | undefined {
  const [entry] = typeof performance === 'undefined' ? [] : performance.getEntriesByType('navigation')
  return (entry as PerformanceNavigationTiming | undefined)?.type
}

/** The first entry is looked at once per page load; after that, coming back to it is the reader pressing Back. */
let firstEntry = true

/** Keeps the header's picked place when the reader goes Back to a page from before the pick (#2426). Mounted once, in Layout. */
export function useStickyPlace(): void {
  const loc = useLocation()
  const navType = useNavigationType()
  const navigate = useNavigate()
  const { location: saved } = useLocationContext()
  useEffect(() => {
    const seen = readSeen()
    const now = Date.now()
    const seenAt = entrySeenAt({ seen, key: loc.key, now, first: firstEntry, loadType: loadType() })
    firstEntry = false
    if (seen[loc.key] !== seenAt) writeSeen({ ...seen, [loc.key]: seenAt })
    if (navType !== 'POP') return
    let pickedAt = 0
    try {
      pickedAt = Number(sessionStorage.getItem(PICKED_AT_KEY) || 0)
    } catch {
      return
    }
    // A story's path URL (/stories/guns/alabama, #2216) reads as ?state=; StoryRoute moves a new ?state= back into the path.
    const here = queryFormLocation(loc.pathname, loc.search)
    const next = stickyRewrite({ pathname: here.pathname, search: here.search, saved, seenAt, pickedAt })
    if (!next) return
    const qs = next.toString()
    // Off home the page reads its scope on mount, so the pick marker remounts it (Layout); home follows the URL in place.
    const remount = placePickRemounts(here.pathname)
    navigate(`${here.pathname}${qs ? `?${qs}` : ''}${loc.hash}`, {
      replace: true,
      state: remount ? { ...((loc.state as Record<string, unknown> | null) ?? {}), [PLACE_PICK_STATE]: Date.now() } : loc.state,
    })
    // Runs once per history entry; the saved place is read as it stands then.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loc.key])
}
