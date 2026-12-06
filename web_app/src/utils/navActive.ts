// Which header link is lit (#1191, #1513). Pure, so the rule is tested without rendering the header.
// On home the links name page sections, so the one in view is lit (scroll-spy); elsewhere the route decides.

export type NavKey = 'home' | 'stories' | 'search' | 'how'

/** Home section ids the header's scroll-spy watches, and the link each lights. */
export const HOME_SECTION_NAV: Record<string, NavKey> = {
  'data-stories': 'stories',
  search: 'search',
  'how-it-works': 'how',
}

/**
 * The lit header link for `pathname`. `homeSection` is the home section in view (empty off home or between sections).
 * Clean home (no section in view) → Home (#1513). `/stories*` and `/challenge*` → Data Stories; `/search` → Search.
 */
export function activeNavKey(pathname: string, homeSection = ''): NavKey | null {
  const path = pathname.replace(/\/+$/, '') || '/'
  if (path === '/') return HOME_SECTION_NAV[homeSection] ?? 'home'
  if (path === '/stories' || path.startsWith('/stories/') || path === '/challenge' || path.startsWith('/challenge/')) return 'stories'
  if (path === '/search') return 'search'
  return null
}

export interface SearchFiltersNavigation {
  to: { pathname: '/search'; search: string }
  replace: boolean
  state: Record<string, unknown>
}

/**
 * Target for the header's "Open search filters" control (#1543).
 *
 * React Router v7 wraps navigations in `startTransition`, so after submitting search from Home
 * `window.location` is already `/search?q=...` while the header's `useLocation()` can still hold
 * the previous route for a frame. Reading the live browser path/search keeps `q` and every active
 * Search filter instead of overwriting them with the carried place-only query.
 */
export function searchFiltersTarget(
  routerPathname: string,
  routerSearch: string,
  routerState: unknown,
  carried: string,
  livePathname = routerPathname,
  liveSearch = routerSearch,
): SearchFiltersNavigation {
  const routerPath = routerPathname.replace(/\/+$/, '') || '/'
  const livePath = livePathname.replace(/\/+$/, '') || '/'
  const onLiveSearch = livePath === '/search'
  const onSearch = onLiveSearch || routerPath === '/search'
  const baseState =
    routerState && typeof routerState === 'object' && !Array.isArray(routerState)
      ? (routerState as Record<string, unknown>)
      : {}
  if (onSearch) {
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
