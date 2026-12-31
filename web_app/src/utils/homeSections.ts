import { asksForSearch } from './searchSection'

// Home sections that are pages of their own: the Data Stories tiles and the map (#4138) on /maps, and our mission (which took
// How it works' place, #5845) and Search (#5566), which Home no longer repeats.
const MOVED: Record<string, string> = { '#national': '/maps', '#data-stories': '/maps', '#search': '/search' }
const MOVED_PLAIN: Record<string, string> = { '#how-it-works': '/about', '#impact': '/about#impact' }
/** Parameters only the old home map read. A link carrying one, with no section named, opens /maps. */
const MAP_PARAMS = ['map_state', 'story']

/** The new address for an old home link, with the parameters it carried, or null when it is still home's. */
export function movedHomeSection(hash: string, search = ''): string | null {
  if (MOVED_PLAIN[hash]) return MOVED_PLAIN[hash]!
  const to = MOVED[hash]
  if (to) return `${to}${search}`
  if (hash) return null
  // A search in the address (`/?q=zoning`) had its answer in Home's own Search section.
  if (asksForSearch(search)) return `/search${search}`
  const params = new URLSearchParams(search)
  return MAP_PARAMS.some((k) => params.has(k)) ? `/maps${search}` : null
}
