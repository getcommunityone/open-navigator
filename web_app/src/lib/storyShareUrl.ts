/** The only parameters a shared story address keeps: the place, the county drilled into on the map (#4269), the screen (#1697, #4392), a topic site's page (#5254) and that page's map layer (#5264). */
const KEPT = ['state', 'city', 'county', 'screen', 'section', 'layer'] as const

/**
 * The address a reader shares for a story: the story's path with its place and screen, and nothing else. Tracking
 * parameters (utm_*, fbclid, ...) and any unknown parameter are dropped, and the fragment is dropped.
 * `origin` is `window.location.origin`; `search` is the current query string.
 */
export function buildStoryShareUrl(origin: string, pathname: string, search: string): string {
  const from = new URLSearchParams(search)
  const out = new URLSearchParams()
  for (const k of KEPT) {
    const v = (from.get(k) ?? '').trim()
    if (v) out.set(k, v)
  }
  const q = out.toString()
  return `${origin}${pathname}${q ? `?${q}` : ''}`
}
