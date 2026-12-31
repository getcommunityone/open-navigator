/**
 * The keep-list of routes (#5467).
 *
 * The site is moving to a new design. A page can lose its route in a redesign and nothing else fails, so this test
 * holds every `path="..."` that `App.tsx` serves. It reads the source text, as `SiteHeader.profileMenu.test.ts` does.
 *
 * When it fails:
 *  - You removed a page on purpose: add a row to `OLD_PAGE_REDIRECTS` so old links still open (its `from` must be the
 *    path itself), or add the path to `RETIRED` below with the reason and the issue. A route nested under another
 *    (an admin page, say) always goes in `RETIRED`.
 *  - You added a page: add its path to `SERVED` below, so it is protected too.
 */
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { OLD_PAGE_REDIRECTS } from './data/oldPageRedirects'
import * as adminPaths from './utils/adminPaths'

const src = readFileSync(new URL('./App.tsx', import.meta.url), 'utf8')

/** Every `path="..."` in App.tsx on 2026-12-28, sorted. A path drawn twice (a page and its old address) is listed twice. */
const SERVED: string[] = [
  '*', '/', '/', '/maps', '/reels', 'about', 'admin', 'advocacy-topics', 'alerts', 'application-links', 'batch-jobs',
  'batch-jobs', 'batch-jobs/discover-misses', 'batch-jobs/failures', 'bill/:billId', 'bills/:id', 'bodies/:bodyId',
  'browse-causes', 'browse-topics', 'browse-topics/all', 'build/jurisdiction-mapping-quality', 'census-map/*',
  'census-map/county/:vintage/:metric', 'challenge', 'challenge/:packId', 'chat', 'community',
  'community/:jurisdictionId', 'corrections', 'data-centers', 'data-explorer', 'data-requests', 'decision-stance',
  'decisions-map', 'decisions/:id', 'developers', 'efile990', 'efile990/:objectId', 'events', 'events', 'explore',
  'facebook-meetings', 'government', 'grants/:id', 'hackathons', 'how-it-works', 'how-it-works/:guide',
  'jurisdiction-quality', 'jurisdiction-quality', 'jurisdiction/:jurisdictionId',
  'jurisdiction/:jurisdictionId/meetings/:eventMeetingId/compare', 'jurisdictions', 'lighthouse-report',
  'lighthouse-report', 'map', 'map-legacy/*', 'map-v2/*', 'map/place/:stateFips/:vintage/:metric',
  'map/state/:stateFips/:vintage/:metric', 'map/us/:vintage/:metric', 'matrix', 'meeting-kinds', 'meetings', 'meetings',
  'meetings/:id', 'meetings/openpublica/:meetingId', 'meetings/platform/:platformMeetingId', 'meetings/video/:videoId', 'money', 'money-and-talk',
  'near-home', 'news', 'news-refresh', 'news/:newsStoryId', 'newsletter/confirm', 'nonprofits', 'obituaries',
  'obituaries/:slug', 'obituaries/open-data', 'obituaries/submit', 'opensource', 'ordinances/:ordinanceUid',
  'organizations/:masterOrgId', 'partners', 'people', 'person/:id', 'play', 'play/:packId', 'policy-map',
  'policy-question/:questionId', 'policy-questions', 'profile', 'public-safety', 'read-review', 'research',
  'schools', 'scorecard', 'search', 'settings', 'stories', 'stories/:storyId/:stateSlug?', 'story-quality',
  'story-quality', 'text-alerts', 'this-week', 'this-week/:jurisdictionId', 'this-week/:jurisdictionId/:weekStart',
  'topics/:topicId', 'unsubscribe', 'website-lookup', 'what-people-say', 'where-towns-stand', 'who-governs', 'your-town',
]

/** Paths taken out on purpose, each with why and the issue. */
const RETIRED: Record<string, string> = {}

const count = (list: readonly string[]) => {
  const n = new Map<string, number>()
  for (const p of list) n.set(p, (n.get(p) ?? 0) + 1)
  return n
}

/** Entries of `a` that `b` lacks, counting repeats. */
const minus = (a: readonly string[], b: readonly string[]) => {
  const left = count(b)
  return a.filter((p) => {
    const n = left.get(p) ?? 0
    if (n > 0) left.set(p, n - 1)
    return n === 0
  })
}

const drawn = [...src.matchAll(/\bpath="([^"]+)"/g)].map((m) => m[1])
/** An old address that redirects is exactly the path, with or without its leading slash. A nested route has no such row: retire it. */
const redirected = (path: string) => OLD_PAGE_REDIRECTS.some(({ from }) => from === path || from === `/${path}`)
/** The routes drawn inside `<Route path="admin" element={<AdminLayout />}>`, up to its closing tag. */
const adminBlock = src.match(/<Route path="admin" element=\{<AdminLayout \/>\}>([\s\S]*?)\n {8}<\/Route>/)
const adminDrawn = [...(adminBlock?.[1] ?? '').matchAll(/\bpath="([^"]+)"/g)].map((m) => m[1])

describe('route keep-list (#5467)', () => {
  it('finds the routes in App.tsx', () => {
    expect(drawn.length).toBeGreaterThan(90)
  })

  it('every path served on 2026-12-28 is still served, redirected or retired with a reason', () => {
    const gone = minus(SERVED, drawn).filter((p) => !redirected(p) && !(p in RETIRED))
    expect(gone, `Routes removed from App.tsx with no redirect and no RETIRED entry: ${gone.join(', ')}`).toEqual([])
  })

  it('every path App.tsx serves is on the keep-list', () => {
    const unlisted = minus(drawn, SERVED)
    expect(unlisted, `New routes not in SERVED (add them to App.routes.test.ts): ${unlisted.join(', ')}`).toEqual([])
  })

  it('a retired path says why', () => {
    for (const [path, why] of Object.entries(RETIRED)) expect(why.length, path).toBeGreaterThan(10)
  })

  it('every admin page in adminPaths is still routed under /admin', () => {
    const pages = Object.entries(adminPaths).flatMap(([name, value]) =>
      typeof value === 'string' && value.startsWith(`${adminPaths.ADMIN_BASE}/`) ? [[name, value] as const] : [],
    )
    expect(adminBlock, 'the admin route block in App.tsx').not.toBeNull()
    expect(pages.length).toBeGreaterThanOrEqual(11)
    for (const [name, path] of pages) expect(adminDrawn, name).toContain(path.slice(adminPaths.ADMIN_BASE.length + 1))
  })

  it('the page-not-found route stays, whatever old addresses redirect', () => {
    expect(drawn).toContain('*')
    expect(redirected('*')).toBe(false)
  })
})
