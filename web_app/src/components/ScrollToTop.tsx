import { useEffect, useLayoutEffect, useRef } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'
import { documentReturned, scrollKeeper, scrollMemory } from '../utils/scrollMemory'

const sessionStore = () => {
  try {
    return typeof window === 'undefined' ? null : window.sessionStorage
  } catch {
    return null
  }
}

/**
 * ScrollToTop decides where the window is after every change of address (`scrollPlan`, #5496):
 *
 * - A link to another page starts at the top. The jump uses `behavior: 'instant'` to override the global
 *   `html { scroll-behavior: smooth }` rule: a smooth animation is interrupted as the new page loads and often never
 *   reaches the top.
 * - Back, Forward or a reload puts the reader where they were on that page, and holds them there while the page fills
 *   in. The browser's own attempt ran while the page was still short and left the reader near the top, so the app
 *   remembers each entry's place itself and `history.scrollRestoration` is `manual`. Back out of home's search (#5277)
 *   is one case of this.
 * - A change within the same page (a filter, a feed pill) stays where it is.
 * - A link to an address with a hash (`/#impact`, `/explore#explore-build`) is the page's own anchor scroll, and a
 *   story (`/stories/<story>`) lands itself (`useStoryScreens`, #991, #1367): both are left alone.
 *
 * The work is in `scrollKeeper` (`utils/scrollMemory.ts`), which has the tests. Mounted once, in `main.tsx`.
 */
export default function ScrollToTop() {
  const { pathname, hash, key } = useLocation()
  const navType = useNavigationType()
  const made = useRef<ReturnType<typeof scrollKeeper> | null>(null)
  if (!made.current) made.current = scrollKeeper(scrollMemory(sessionStore(), !documentReturned()))
  const keeper = made.current

  // A layout effect: the new entry is the current one before the browser reports the scroll that removing the old
  // page caused, and a place that can be reached at once is reached before the page is painted.
  useLayoutEffect(() => {
    keeper.arrive({ key, pathname, hash, navType })
  }, [keeper, key, pathname, hash, navType])

  useEffect(() => {
    const before = window.history.scrollRestoration
    window.history.scrollRestoration = 'manual'
    window.addEventListener('scroll', keeper.scrolled, { passive: true })
    window.addEventListener('pagehide', keeper.leave)
    return () => {
      window.removeEventListener('scroll', keeper.scrolled)
      window.removeEventListener('pagehide', keeper.leave)
      window.history.scrollRestoration = before
    }
  }, [keeper])

  return null
}
