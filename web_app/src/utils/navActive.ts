// Which header link is lit (#1191, #1513, #4138). Pure, so the rule is tested without rendering the header.
// Each link opens its own page, so the route decides; on home only the search section lights its link (scroll-spy).

export type NavKey = 'home' | 'stories' | 'places' | 'search' | 'how'

/** Home section ids the header's scroll-spy watches, and the link each lights. */
export const HOME_SECTION_NAV: Record<string, NavKey> = {
  search: 'search',
}

/** The pages behind each header link: the path itself, and everything under it. */
const SECTIONS: [NavKey, string[]][] = [
  ['stories', ['/stories', '/challenge']],
  ['places', ['/your-town', '/jurisdiction', '/this-week']],
  ['how', ['/how-it-works']],
]

/** The lit header link for `pathname`. `homeSection` is the home section in view (empty off home or between sections). */
export function activeNavKey(pathname: string, homeSection = ''): NavKey | null {
  const path = pathname.replace(/\/+$/, '') || '/'
  if (path === '/') return HOME_SECTION_NAV[homeSection] ?? 'home'
  if (path === '/search') return 'search'
  return SECTIONS.find(([, bases]) => bases.some((base) => path === base || path.startsWith(`${base}/`)))?.[0] ?? null
}

/** Whether `pathname` is inside the Data explorer section (lights the profile menu item, #672). */
export function isDataExplorerPath(pathname: string): boolean {
  const path = pathname.replace(/\/+$/, '') || '/'
  return path === '/data-explorer' || path.startsWith('/data-explorer/')
}

export interface SearchFiltersNavigation {
  to: { pathname: '/search'; search: string }
  replace: boolean
  state: Record<string, unknown>
}

function plainStateObject(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {}
}

/**
 * Target for the header's "Open search filters" control (#1543).
 *
 * React Router v7 wraps navigations in `startTransition`, so after submitting search from Home
 * `window.location` is already `/search?q=...` while the header's `useLocation()` can still hold
 * the previous route for a frame. Reading the live browser path/search/history state keeps `q`,
 * every active Search filter, and `fromHome` instead of overwriting them with the carried
 * place-only query. Falling back to `routerPathname === '/search'` keeps non-browser routers
 * (e.g. `MemoryRouter`) working where `window.location` stays `'/'`.
 */
export function searchFiltersTarget(
  routerPathname: string,
  routerSearch: string,
  routerState: unknown,
  carried: string,
  livePathname = routerPathname,
  liveSearch = routerSearch,
  liveState?: unknown,
): SearchFiltersNavigation {
  const routerPath = routerPathname.replace(/\/+$/, '') || '/'
  const livePath = livePathname.replace(/\/+$/, '') || '/'
  const onLiveSearch = livePath === '/search'
  const onSearch = onLiveSearch || routerPath === '/search'
  if (onSearch) {
    const transitioningIntoSearch = onLiveSearch && routerPath !== '/search'
    const baseState = transitioningIntoSearch
      ? { ...(routerPath === '/' ? { fromHome: true } : {}), ...plainStateObject(liveState) }
      : plainStateObject(routerState)
    return {
      to: { pathname: '/search', search: onLiveSearch ? liveSearch : routerSearch },
      replace: true,
      state: { ...baseState, openSearchFilters: true },
    }
  }
  return {
    to: { pathname: '/search', search: carried },
    replace: false,
    state: { fromHome: routerPath === '/', openSearchFilters: true },
  }
}
