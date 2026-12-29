/**
 * Where the reader was on each page they have been to, so Back and Forward return them there (#5496).
 * Doc: web_docs/docs/guides/site-navigation.md.
 */

/** The sessionStorage name the places are kept under, so a reload keeps them too. */
export const SCROLL_KEY = 'c1:scroll'
/** How many history entries are remembered; the oldest is dropped first. */
export const SCROLL_ENTRIES = 50

type Store = Pick<Storage, 'getItem' | 'setItem'>

/** One history entry: the router's key for it, and its address in case two documents share the first key. */
export function entryId(key: string, pathname: string, search: string): string {
  return `${key} ${pathname}${search}`
}

export interface ScrollMemory {
  remember(id: string, y: number): void
  recall(id: string): number | null
  /** Write the places to the store. */
  flush(): void
}

export function scrollMemory(store: Store | null): ScrollMemory {
  let places: Map<string, number> | null = null
  const load = (): Map<string, number> => {
    if (places) return places
    places = new Map()
    try {
      const list: unknown = JSON.parse(store?.getItem(SCROLL_KEY) ?? '[]')
      if (Array.isArray(list)) {
        for (const pair of list) {
          if (Array.isArray(pair) && typeof pair[0] === 'string' && Number.isFinite(pair[1])) places.set(pair[0], pair[1])
        }
      }
    } catch {
      // No storage (private mode) or a value we can't read: start with nothing remembered.
    }
    return places
  }
  return {
    remember(id, y) {
      const all = load()
      all.delete(id)
      all.set(id, Math.max(0, Math.round(y)))
      while (all.size > SCROLL_ENTRIES) all.delete(all.keys().next().value as string)
    },
    recall(id) {
      return load().get(id) ?? null
    },
    flush() {
      try {
        store?.setItem(SCROLL_KEY, JSON.stringify([...load()]))
      } catch {
        // Storage is full or off: the places last as long as this page does.
      }
    },
  }
}

export type ScrollPlan = 'keep' | 'top' | { restore: number }

/**
 * What a change of address does to the scroll.
 * - A story lands itself (`useStoryScreens`): always left alone.
 * - Back, Forward or a reload: where the reader was on that entry, or the top if they never moved. Arriving from
 *   another page at an address with a `#section` is the one exception: that page scrolls to its section as it loads.
 * - A link to an address with a `#section`: the page's own anchor scroll.
 * - A link to another page: the top. A change within the same page (a filter, a feed pill): stay.
 */
export function scrollPlan(o: {
  previousPath: string | null
  pathname: string
  hash: string
  /** The reader has been on this entry before: Back, Forward or a reload. */
  returning: boolean
  saved: number | null
}): ScrollPlan {
  if (o.pathname === '/stories' || o.pathname.startsWith('/stories/')) return 'keep'
  const samePage = o.previousPath === o.pathname
  if (o.returning) {
    if (o.hash && !samePage) return 'keep'
    if (o.saved != null && o.saved > 0) return { restore: o.saved }
    return o.hash ? 'keep' : 'top'
  }
  if (o.hash) return 'keep'
  return samePage ? 'keep' : 'top'
}

/** True when this document was opened by Back, Forward or a reload, not by a link or a typed address. */
export function documentReturned(): boolean {
  const entry = globalThis.performance?.getEntriesByType?.('navigation')[0] as { type?: string } | undefined
  return entry?.type === 'back_forward' || entry?.type === 'reload'
}

/** How long a returned-to place is held while the page above it is still loading. */
export const HOLD_MS = 6000
const TICK_MS = 100

let stopLast: (() => void) | null = null

/** Stop holding the reader's place. */
export function stopHolding(): void {
  stopLast?.()
}

/**
 * Put the reader back at `y` and keep them there while the page fills in: a page that is still loading is too short
 * to scroll that far, and content that arrives above the place moves it. It lets go as soon as the reader moves: a
 * wheel, touch, click or key, or a scroll while the page's height stayed the same (the scrollbar, which sends none of
 * those). It also ends after `HOLD_MS`. A page that never grows tall enough is left at the top.
 */
export function holdPlace(y: number): void {
  stopHolding()
  const height = () => document.documentElement.scrollHeight
  const reach = () => Math.max(0, height() - window.innerHeight)
  const jump = (top: number) => window.scrollTo({ top, left: 0, behavior: 'instant' as ScrollBehavior })
  const inputs = ['wheel', 'touchstart', 'pointerdown', 'keydown'] as const
  const stop = () => {
    window.clearInterval(timer)
    window.clearTimeout(end)
    inputs.forEach((name) => window.removeEventListener(name, stop))
    stopLast = null
  }
  // Where this function last left the window, and how tall the page was then.
  let put = reach() >= y ? y : 0
  let tall = height()
  jump(put)
  const timer = window.setInterval(() => {
    const now = height()
    const grew = now !== tall
    tall = now
    // Off the spot we left it at, on a page that didn't change: the reader moved it.
    if (Math.abs(window.scrollY - put) > 1 && !grew) return stop()
    if (reach() < y || Math.abs(window.scrollY - y) <= 1) return
    put = y
    jump(y)
  }, TICK_MS)
  const end = window.setTimeout(stop, HOLD_MS)
  inputs.forEach((name) => window.addEventListener(name, stop, { passive: true }))
  stopLast = stop
}
