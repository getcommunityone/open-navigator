import { useEffect, useRef } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'
import { keepsScroll } from '../utils/searchSection'

/**
 * ScrollToTop scrolls the window to the top whenever the route pathname
 * changes. This guarantees that navigating to a new page (e.g. arriving at the
 * home page from anywhere) starts at the top instead of preserving the previous
 * scroll position.
 *
 * Exception: when the destination URL carries a hash (e.g. `/#impact`,
 * `/explore#explore-build`), the page owns an in-page anchor scroll, so we skip
 * the reset and let that behavior win.
 *
 * Exception: `/stories/*` owns its own landing (`useStoryScreens` scrolls to the
 * Overview hold, often ~1300px on the pinned desktop layout). Resetting to y=0
 * here races that land and can leave the reader mid-story (#991, #1367).
 *
 * Exception: Back or Forward within a page that ends with search (#5277). The first search adds `#search` to the
 * address; going back removes it, and the browser puts the reader where they were.
 *
 * The reset uses `behavior: 'instant'` to override the global
 * `html { scroll-behavior: smooth }` rule — a smooth animation on every route
 * change gets interrupted as the new page's content loads and frequently never
 * reaches the top. An instant jump lands at the top immediately.
 */
export default function ScrollToTop() {
  const { pathname, hash } = useLocation()

  const navType = useNavigationType()
  const lastPath = useRef<string | null>(null)

  useEffect(() => {
    const previous = lastPath.current
    lastPath.current = pathname
    if (hash || keepsScroll(previous, pathname, navType)) return
    if (pathname.startsWith('/stories/') || pathname === '/stories') return
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior })
  }, [pathname, hash, navType])

  return null
}
