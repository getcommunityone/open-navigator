/**
 * Where the reader was on each page they have been to, so Back and Forward return them there (#5496).
 * Doc: web_docs/docs/guides/site-navigation.md.
 */

/** The sessionStorage name the places are kept under, so a reload keeps them too. */
export const SCROLL_KEY = 'c1:scroll'
/** How many history entries are remembered; the oldest is dropped first. */
export const SCROLL_ENTRIES = 50
/** The router's key for the first entry of every document: two documents in one tab can share it. */
export const FIRST_KEY = 'default'

type Store = Pick<Storage, 'getItem' | 'setItem'>

/**
 * One history entry: the router's key for it and the page's path. Never the query string: that can carry a sign-in or
 * unsubscribe token, and the reader's search words, and none of it belongs in storage.
 */
export function entryId(key: string, pathname: string): string {
  return `${key} ${pathname}`
}

export interface EntryMemory<T> {
  remember(id: string, value: T): void
  recall(id: string): T | null
  /** Write what is remembered to the store. */
  flush(): void
}

/**
 * Values kept by history entry, newest last, in memory and (on `flush`) in `store`.
 * `fresh`: this document was opened by a link or a typed address, so what an earlier document kept under the first
 * entry's key is not this visit's and is dropped.
 */
export function entryMemory<T>(o: {
  name: string
  store: Store | null
  most: number
  valid: (value: unknown) => value is T
  fresh?: boolean
}): EntryMemory<T> {
  let kept: Map<string, T> | null = null
  const load = (): Map<string, T> => {
    if (kept) return kept
    kept = new Map()
    try {
      const list: unknown = JSON.parse(o.store?.getItem(o.name) ?? '[]')
      if (Array.isArray(list)) {
        for (const pair of list) {
          if (!Array.isArray(pair) || typeof pair[0] !== 'string' || !o.valid(pair[1])) continue
          if (o.fresh && pair[0].startsWith(`${FIRST_KEY} `)) continue
          kept.set(pair[0], pair[1])
        }
      }
    } catch {
      // No storage (private mode) or a value we can't read: start with nothing remembered.
    }
    return kept
  }
  return {
    remember(id, value) {
      const all = load()
      all.delete(id)
      all.set(id, value)
      while (all.size > o.most) all.delete(all.keys().next().value as string)
    },
    recall(id) {
      return load().get(id) ?? null
    },
    flush() {
      try {
        o.store?.setItem(o.name, JSON.stringify([...load()]))
      } catch {
        // Storage is full or off: the values last as long as this page does.
      }
    },
  }
}

const isNumber = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value)

/** How far down the reader was, by history entry. */
export function scrollMemory(store: Store | null, fresh = false): EntryMemory<number> {
  const memory = entryMemory<number>({ name: SCROLL_KEY, store, most: SCROLL_ENTRIES, valid: isNumber, fresh })
  return { ...memory, remember: (id, y) => memory.remember(id, Math.max(0, Math.round(y))) }
}

export type ScrollPlan = 'keep' | 'top' | { restore: number }

/**
 * What a change of address does to the scroll.
 * - A story (`/stories/<story>`) lands itself (`useStoryScreens`): always left alone.
 * - Back, Forward or a reload: where the reader was on that entry. If they never moved, the top, or the page's own
 *   anchor scroll when the address has a `#section`.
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
  if (o.pathname.startsWith('/stories/')) return 'keep'
  if (o.returning) {
    if (o.saved != null && o.saved > 0) return { restore: o.saved }
    return o.hash ? 'keep' : 'top'
  }
  if (o.hash) return 'keep'
  return o.previousPath === o.pathname ? 'keep' : 'top'
}

/** True when this document was opened by Back, Forward or a reload, not by a link or a typed address. */
export function documentReturned(): boolean {
  const entry = globalThis.performance?.getEntriesByType?.('navigation')[0] as { type?: string } | undefined
  return entry?.type === 'back_forward' || entry?.type === 'reload'
}

/** How long a returned-to place is held while the page above it is still loading. */
export const HOLD_MS = 6000
const TICK_MS = 100

let held: { y: number; reached: boolean; stop: () => void } | null = null

/** Stop holding the reader's place. */
export function stopHolding(): void {
  held?.stop()
}

/** The place being held, or null. A page's own scroll (to a `#section`, say) gives way while there is one. */
export function holdingAt(): number | null {
  return held ? held.y : null
}

/** True while a hold is waiting for the page to grow: the window is at the top, and that is not the reader's place. */
export function holdWaiting(): boolean {
  return held != null && !held.reached
}

const jump = (top: number) => window.scrollTo({ top, left: 0, behavior: 'instant' as ScrollBehavior })

/**
 * Put the reader back at `y` and keep them there while the page fills in: a page that is still loading is too short
 * to scroll that far, and content that arrives above the place moves it. It lets go as soon as the reader moves: a
 * wheel, touch, click or key, or a scroll while the page's height stayed the same (the scrollbar, which sends none of
 * those; `onMoved` is told). It also ends after `HOLD_MS`. A page that never grows tall enough is left at the top, and
 * `onMissed` is told.
 */
export function holdPlace(y: number, o: { onMoved?: () => void; onMissed?: () => void } = {}): void {
  stopHolding()
  const height = () => document.documentElement.scrollHeight
  const reach = () => Math.max(0, height() - window.innerHeight)
  const inputs = ['wheel', 'touchstart', 'pointerdown', 'keydown'] as const
  const stop = () => {
    window.clearInterval(timer)
    window.clearTimeout(end)
    inputs.forEach((name) => window.removeEventListener(name, stop))
    held = null
  }
  const mine = { y, reached: reach() >= y, stop }
  held = mine
  // Where this function last left the window, and how tall the page was then.
  let put = mine.reached ? y : 0
  let tall = height()
  jump(put)
  const timer = window.setInterval(() => {
    const now = height()
    const grew = now !== tall
    tall = now
    // Off the spot we left it at, on a page that didn't change: the reader moved it.
    if (Math.abs(window.scrollY - put) > 1 && !grew) {
      stop()
      o.onMoved?.()
      return
    }
    if (reach() < y || Math.abs(window.scrollY - y) <= 1) return
    put = y
    mine.reached = true
    jump(y)
  }, TICK_MS)
  const end = window.setTimeout(() => {
    const missed = !mine.reached
    stop()
    if (missed) o.onMissed?.()
  }, HOLD_MS)
  inputs.forEach((name) => window.addEventListener(name, stop, { passive: true }))
}

/**
 * Applies `scrollPlan` to each change of address, and keeps each entry's place as the reader scrolls.
 * `ScrollToTop` feeds it; it holds no React.
 */
export function scrollKeeper(memory: EntryMemory<number>) {
  let last: { key: string; pathname: string } | null = null
  // The entry that scrolls are saved under.
  let current: string | null = null
  const here = () => {
    if (current) memory.remember(current, window.scrollY)
  }
  return {
    /** The page for a new address has been drawn. `navType` is the router's: PUSH, REPLACE or POP. */
    arrive(to: { key: string; pathname: string; hash: string; navType: string }): void {
      if (last?.key === to.key) return // React runs an effect twice in development
      const previousPath = last?.pathname ?? null
      last = { key: to.key, pathname: to.pathname }
      const id = entryId(to.key, to.pathname)
      current = id
      // The same page under a new key (a place added to the address, a token taken out of it): the reader has not
      // gone anywhere, so a place being held goes on being held.
      if (to.navType === 'REPLACE' && previousPath === to.pathname) {
        memory.remember(id, holdingAt() ?? window.scrollY)
        memory.flush()
        return
      }
      stopHolding()
      const plan = scrollPlan({
        previousPath, pathname: to.pathname, hash: to.hash, returning: to.navType === 'POP', saved: memory.recall(id),
      })
      if (plan === 'top') {
        jump(0)
        memory.remember(id, 0)
      } else if (plan === 'keep') {
        memory.remember(id, window.scrollY)
      } else {
        // If the place can't be reached (the page changed), fall back to the section the address names, if any.
        const section = to.hash
          ? () => document.getElementById(to.hash.slice(1))?.scrollIntoView({ block: 'start', behavior: 'instant' as ScrollBehavior })
          : undefined
        holdPlace(plan.restore, { onMoved: here, onMissed: section })
      }
      memory.flush()
    },
    /** The window scrolled. Not saved while a hold waits at the top of a short page: that is not the reader's place. */
    scrolled(): void {
      if (!holdWaiting()) here()
    },
    /** The document is going away (a reload, another site). */
    leave(): void {
      memory.flush()
    },
  }
}
