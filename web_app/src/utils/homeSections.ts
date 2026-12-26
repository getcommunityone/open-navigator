// Home sections that moved to pages of their own (#4138): the Data Stories tiles and the map are on /maps.
const MOVED: Record<string, string> = { '#national': '/maps', '#data-stories': '/maps' }
/** Parameters only the old home map read. A link carrying one, with no section named, opens /maps. */
const MAP_PARAMS = ['map_state', 'story']

/** The new address for an old home link, with the parameters it carried, or null when it is still home's. */
export function movedHomeSection(hash: string, search = ''): string | null {
  const to = MOVED[hash]
  if (to) return `${to}${search}`
  const params = new URLSearchParams(search)
  return !hash && !params.has('q') && MAP_PARAMS.some((k) => params.has(k)) ? `/maps${search}` : null
}
