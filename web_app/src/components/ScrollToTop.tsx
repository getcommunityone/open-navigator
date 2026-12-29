import { useEffect, useLayoutEffect, useRef } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'
import { documentReturned, entryId, holdPlace, scrollMemory, scrollPlan, stopHolding } from '../utils/scrollMemory'

const sessionStore = () => {
  try {
    return window.sessionStorage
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
 * - A link to an address with a hash (`/#impact`, `/explore#explore-build`) is the page's own anchor scroll, and
 *   `/stories/*` lands itself (`useStoryScreens`, #991, #1367): both are left alone.
 *
 * Mounted once, in `main.tsx`.
 */
export default function ScrollToTop() {
  const { pathname, search, hash, key } = useLocation()
  const navType = useNavigationType()
  const memory = useRef(scrollMemory(typeof window === 'undefined' ? null : sessionStore())).current
  const last = useRef<{ key: string; pathname: string } | null>(null)
  // The entry that scroll events are saved under. Set as the new page is drawn, before the browser can report the
  // scroll the old page's removal caused.
  const current = useRef<string | null>(null)

  useLayoutEffect(() => {
    if (last.current?.key === key) return // React runs an effect twice in development
    const previousPath = last.current?.pathname ?? null
    last.current = { key, pathname }
    const id = entryId(key, pathname, search)
    current.current = id
    stopHolding()
    const returning = navType === 'POP' && (previousPath !== null || documentReturned())
    const plan = scrollPlan({ previousPath, pathname, hash, returning, saved: memory.recall(id) })
    if (plan === 'top') {
      window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior })
      memory.remember(id, 0)
    } else if (plan === 'keep') {
      memory.remember(id, window.scrollY)
    } else {
      holdPlace(plan.restore)
    }
    memory.flush()
  }, [key, pathname, search, hash, navType, memory])

  useEffect(() => {
    const before = window.history.scrollRestoration
    window.history.scrollRestoration = 'manual'
    const onScroll = () => {
      if (current.current) memory.remember(current.current, window.scrollY)
    }
    const onHide = () => memory.flush()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('pagehide', onHide)
    return () => {
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('pagehide', onHide)
      window.history.scrollRestoration = before
    }
  }, [memory])

  return null
}
