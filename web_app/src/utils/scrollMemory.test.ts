// @vitest-environment node
// Back and Forward return the reader to where they were on a page (#5496).
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  documentReturned, entryId, HOLD_MS, holdingAt, holdPlace, holdWaiting, SCROLL_ENTRIES, SCROLL_KEY, scrollKeeper,
  scrollMemory, scrollPlan, stopHolding,
} from './scrollMemory'

function fakeStore(start: Record<string, string> = {}) {
  const values = { ...start }
  return {
    values,
    getItem: (name: string) => values[name] ?? null,
    setItem: (name: string, value: string) => {
      values[name] = value
    },
  }
}

/** A page `height` tall in a window 800 tall. `scrollTo` moves it as a browser would, never past the end. */
function page(height: number) {
  vi.useFakeTimers()
  const section = { scrollIntoView: vi.fn() }
  const doc = { documentElement: { scrollHeight: height }, getElementById: vi.fn((id: string) => (id === 'search' ? section : null)) }
  const win = Object.assign(new EventTarget(), {
    innerHeight: 800,
    scrollY: 150,
    setInterval, clearInterval, setTimeout, clearTimeout,
    scrollTo: vi.fn((o: { top: number }) => {
      win.scrollY = Math.max(0, Math.min(o.top, doc.documentElement.scrollHeight - 800))
    }),
  })
  vi.stubGlobal('window', win)
  vi.stubGlobal('document', doc)
  return { win, doc, section }
}

afterEach(() => {
  stopHolding()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('the places the reader was', () => {
  it('keeps a place by history entry and gives it back', () => {
    const memory = scrollMemory(fakeStore())
    memory.remember('a /', 3480.4)
    memory.remember('b /meetings/1', 0)
    expect(memory.recall('a /')).toBe(3480)
    expect(memory.recall('b /meetings/1')).toBe(0)
    expect(memory.recall('c /about')).toBeNull()
  })

  it('never keeps a place above the top of the page', () => {
    const memory = scrollMemory(fakeStore())
    memory.remember('a /', -40)
    expect(memory.recall('a /')).toBe(0)
  })

  it('survives a reload: what is written to the store is read back', () => {
    const store = fakeStore()
    const before = scrollMemory(store)
    before.remember('a /', 3480)
    expect(store.values[SCROLL_KEY]).toBeUndefined()
    before.flush()
    expect(scrollMemory(store).recall('a /')).toBe(3480)
  })

  it('drops the oldest entry past the limit, and a place visited again counts as new', () => {
    const memory = scrollMemory(fakeStore())
    for (let i = 0; i < SCROLL_ENTRIES; i++) memory.remember(`k${i} /`, i + 1)
    memory.remember('k0 /', 7)
    memory.remember('one-more /', 9)
    expect(memory.recall('k0 /')).toBe(7)
    expect(memory.recall('k1 /')).toBeNull()
    expect(memory.recall('one-more /')).toBe(9)
  })

  it('starts with nothing when the store holds something else, or there is no store', () => {
    for (const bad of ['not json', '{"a":1}', '[["a /","far"],[3,4],"x"]']) {
      expect(scrollMemory(fakeStore({ [SCROLL_KEY]: bad })).recall('a /')).toBeNull()
    }
    const none = scrollMemory(null)
    none.remember('a /', 12)
    none.flush()
    expect(none.recall('a /')).toBe(12)
    const refuses = scrollMemory({
      getItem: () => {
        throw new Error('storage is off')
      },
      setItem: () => {
        throw new Error('storage is full')
      },
    })
    refuses.remember('a /', 5)
    expect(() => refuses.flush()).not.toThrow()
    expect(refuses.recall('a /')).toBe(5)
  })

  it('a document opened by a link drops what an earlier document kept under the shared first key', () => {
    const stored = { [SCROLL_KEY]: JSON.stringify([['default /', 3480], ['k7 /', 900]]) }
    const fresh = scrollMemory(fakeStore(stored), true)
    expect(fresh.recall('default /')).toBeNull()
    expect(fresh.recall('k7 /')).toBe(900)
    // A reload or Back to the document is the same visit: it keeps its place.
    expect(scrollMemory(fakeStore(stored), false).recall('default /')).toBe(3480)
  })

  it('names an entry by its key and path, so two first entries in one tab stay apart', () => {
    expect(entryId('default', '/')).not.toBe(entryId('default', '/reels'))
  })
})

describe('what a change of address does to the scroll', () => {
  const link = { returning: false, saved: null, hash: '' }
  const back = { returning: true, hash: '' }

  it('opens another page at the top', () => {
    expect(scrollPlan({ ...link, previousPath: '/', pathname: '/meetings/82144' })).toBe('top')
    expect(scrollPlan({ ...link, previousPath: null, pathname: '/' })).toBe('top')
    // A place remembered for an address is not used by a link to it.
    expect(scrollPlan({ ...link, saved: 900, previousPath: '/reels', pathname: '/' })).toBe('top')
  })

  it('stays where it is for a change within the page (a feed pill, a filter)', () => {
    expect(scrollPlan({ ...link, previousPath: '/', pathname: '/' })).toBe('keep')
  })

  it('puts the reader back where they were after Back or Forward', () => {
    expect(scrollPlan({ ...back, previousPath: '/meetings/82144', pathname: '/', saved: 3480 })).toEqual({ restore: 3480 })
    expect(scrollPlan({ ...back, previousPath: '/', pathname: '/meetings/82144', saved: 220 })).toEqual({ restore: 220 })
    expect(scrollPlan({ ...back, previousPath: '/', pathname: '/', saved: 1200 })).toEqual({ restore: 1200 })
  })

  it('goes to the top after Back to a page the reader never scrolled', () => {
    expect(scrollPlan({ ...back, previousPath: '/meetings/82144', pathname: '/', saved: null })).toBe('top')
    expect(scrollPlan({ ...back, previousPath: '/meetings/82144', pathname: '/', saved: 0 })).toBe('top')
  })

  it('keeps the place over a reload', () => {
    expect(scrollPlan({ ...back, previousPath: null, pathname: '/', saved: 3480 })).toEqual({ restore: 3480 })
  })

  it('leaves a link to a section to the page', () => {
    expect(scrollPlan({ ...link, hash: '#impact', previousPath: '/about', pathname: '/' })).toBe('keep')
    expect(scrollPlan({ ...link, hash: '#search', previousPath: '/', pathname: '/' })).toBe('keep')
  })

  it('returns to the place in a section too: Back from a search result lands on that result', () => {
    expect(scrollPlan({ returning: true, hash: '#search', previousPath: '/meetings/1', pathname: '/', saved: 5400 })).toEqual({ restore: 5400 })
    expect(scrollPlan({ returning: true, hash: '#search', previousPath: null, pathname: '/', saved: 5400 })).toEqual({ restore: 5400 })
    // With no place kept, the page scrolls to its section as it loads.
    expect(scrollPlan({ returning: true, hash: '#search', previousPath: '/meetings/1', pathname: '/', saved: null })).toBe('keep')
  })

  it('never moves a story, which lands itself', () => {
    expect(scrollPlan({ ...link, previousPath: '/', pathname: '/stories/data-centers' })).toBe('keep')
    expect(scrollPlan({ ...back, previousPath: '/', pathname: '/stories/data-centers/alabama', saved: 1300 })).toBe('keep')
  })

  it('treats the list of stories as an ordinary page', () => {
    expect(scrollPlan({ ...link, previousPath: '/', pathname: '/stories' })).toBe('top')
    expect(scrollPlan({ ...back, previousPath: '/stories/data-centers', pathname: '/stories', saved: 1300 })).toEqual({ restore: 1300 })
    expect(scrollPlan({ ...link, previousPath: '/', pathname: '/stories-old' })).toBe('top')
  })
})

describe('how this document was opened', () => {
  it('counts Back, Forward and a reload as returning, and a link or typed address as new', () => {
    const opened = (type: string | undefined) =>
      vi.stubGlobal('performance', { getEntriesByType: () => (type ? [{ type }] : []) })
    opened('back_forward')
    expect(documentReturned()).toBe(true)
    opened('reload')
    expect(documentReturned()).toBe(true)
    opened('navigate')
    expect(documentReturned()).toBe(false)
    opened(undefined)
    expect(documentReturned()).toBe(false)
  })
})

describe('holding the place while the page fills in', () => {
  it('goes straight there when the page is already tall enough, without animating', () => {
    const { win } = page(10_000)
    holdPlace(3480)
    expect(win.scrollY).toBe(3480)
    expect(win.scrollTo).toHaveBeenCalledWith({ top: 3480, left: 0, behavior: 'instant' })
    expect(holdingAt()).toBe(3480)
    expect(holdWaiting()).toBe(false)
  })

  it('waits at the top of a page that is still short, then goes there once it has grown', () => {
    const { win, doc } = page(1127)
    holdPlace(3480)
    expect(win.scrollY).toBe(0)
    expect(holdWaiting()).toBe(true)
    vi.advanceTimersByTime(400)
    expect(win.scrollY).toBe(0)
    doc.documentElement.scrollHeight = 10_580
    vi.advanceTimersByTime(100)
    expect(win.scrollY).toBe(3480)
    expect(holdWaiting()).toBe(false)
  })

  it('puts the reader back when late content above moves the place', () => {
    const { win, doc } = page(10_000)
    holdPlace(3480)
    // Content arrived above, and the browser kept the same card in view by moving the scroll with it.
    doc.documentElement.scrollHeight = 10_420
    win.scrollY = 3900
    vi.advanceTimersByTime(100)
    expect(win.scrollY).toBe(3480)
  })

  it('lets go when the reader drags the scrollbar: the place moved and the page did not change', () => {
    const { win, doc } = page(10_000)
    const onMoved = vi.fn()
    holdPlace(3480, { onMoved })
    win.scrollY = 5200
    vi.advanceTimersByTime(100)
    expect(win.scrollY).toBe(5200)
    expect(onMoved).toHaveBeenCalledTimes(1)
    expect(holdingAt()).toBeNull()
    // Content arriving later no longer pulls them back.
    doc.documentElement.scrollHeight = 10_420
    win.scrollY = 5620
    vi.advanceTimersByTime(1000)
    expect(win.scrollY).toBe(5620)
  })

  it('lets go when the reader scrolls a page that is still short', () => {
    const { win, doc } = page(1127)
    holdPlace(3480)
    win.scrollY = 200
    vi.advanceTimersByTime(100)
    doc.documentElement.scrollHeight = 10_580
    vi.advanceTimersByTime(1000)
    expect(win.scrollY).toBe(200)
  })

  it('stops as soon as the reader scrolls, touches, clicks or presses a key', () => {
    for (const input of ['wheel', 'touchstart', 'pointerdown', 'keydown']) {
      const { win, doc } = page(1127)
      holdPlace(3480)
      win.dispatchEvent(new Event(input))
      expect(holdingAt(), input).toBeNull()
      doc.documentElement.scrollHeight = 10_580
      vi.advanceTimersByTime(1000)
      expect(win.scrollY, input).toBe(0)
      vi.useRealTimers()
    }
  })

  it('gives up after a few seconds: a page that never grows is left at the top, and the caller is told', () => {
    const { win, doc } = page(1127)
    const onMissed = vi.fn()
    holdPlace(3480, { onMissed })
    vi.advanceTimersByTime(HOLD_MS + 100)
    expect(win.scrollY).toBe(0)
    expect(onMissed).toHaveBeenCalledTimes(1)
    expect(holdingAt()).toBeNull()
    doc.documentElement.scrollHeight = 10_580
    vi.advanceTimersByTime(1000)
    expect(win.scrollY).toBe(0)
  })

  it('lets go once the hold is over, so a later move is the reader’s own', () => {
    const { win } = page(10_000)
    const onMissed = vi.fn()
    holdPlace(3480, { onMissed })
    vi.advanceTimersByTime(HOLD_MS + 100)
    expect(onMissed).not.toHaveBeenCalled()
    win.scrollY = 5000
    vi.advanceTimersByTime(1000)
    expect(win.scrollY).toBe(5000)
  })

  it('a new page ends the hold on the last one', () => {
    const { win, doc } = page(1127)
    holdPlace(3480)
    stopHolding()
    doc.documentElement.scrollHeight = 10_580
    vi.advanceTimersByTime(1000)
    expect(win.scrollY).toBe(0)
    // Two holds in a row: only the newer one acts when the page grows.
    doc.documentElement.scrollHeight = 1127
    holdPlace(600)
    holdPlace(900)
    doc.documentElement.scrollHeight = 10_580
    vi.advanceTimersByTime(300)
    expect(win.scrollY).toBe(900)
  })
})

describe('the keeper: one reader moving through the site', () => {
  const home = { pathname: '/', hash: '' }
  const meeting = { pathname: '/meetings/82144', hash: '' }

  /** The reader scrolls to `y`: the browser moves the window and reports it. */
  function scroll(win: { scrollY: number }, keeper: { scrolled: () => void }, y: number) {
    win.scrollY = y
    keeper.scrolled()
  }

  it('opens a card at the top and comes back to the card', () => {
    const { win } = page(10_580)
    const keeper = scrollKeeper(scrollMemory(fakeStore()))
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    expect(win.scrollY).toBe(0)
    scroll(win, keeper, 3480)
    keeper.arrive({ key: 'k1', ...meeting, navType: 'PUSH' })
    expect(win.scrollY).toBe(0)
    scroll(win, keeper, 400)
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    expect(win.scrollY).toBe(3480)
    stopHolding()
    keeper.arrive({ key: 'k1', ...meeting, navType: 'POP' })
    expect(win.scrollY).toBe(400)
  })

  it('does not take the scroll the old page’s removal caused as the new page’s place', () => {
    const { win, doc } = page(10_580)
    const memory = scrollMemory(fakeStore())
    const keeper = scrollKeeper(memory)
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    scroll(win, keeper, 3480)
    keeper.arrive({ key: 'k1', ...meeting, navType: 'PUSH' })
    // Back: Home is drawn short (still loading). The hold waits at the top; that scroll is not the reader's place.
    doc.documentElement.scrollHeight = 1127
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    keeper.scrolled()
    expect(win.scrollY).toBe(0)
    expect(memory.recall(entryId('default', '/'))).toBe(3480)
    // Forward and Back again before it loaded: the place is still known.
    keeper.arrive({ key: 'k1', ...meeting, navType: 'POP' })
    doc.documentElement.scrollHeight = 10_580
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    expect(win.scrollY).toBe(3480)
  })

  it('goes on holding the place when the page rewrites its own address', () => {
    const { win, doc } = page(10_580)
    const memory = scrollMemory(fakeStore())
    const keeper = scrollKeeper(memory)
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    scroll(win, keeper, 3480)
    keeper.arrive({ key: 'k1', ...meeting, navType: 'PUSH' })
    doc.documentElement.scrollHeight = 1127
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    // The header adds the reader's place to the address (a replace), which gives the entry a new key.
    keeper.arrive({ key: 'k2', ...home, navType: 'REPLACE' })
    expect(holdingAt()).toBe(3480)
    expect(memory.recall(entryId('k2', '/'))).toBe(3480)
    doc.documentElement.scrollHeight = 10_580
    vi.advanceTimersByTime(100)
    expect(win.scrollY).toBe(3480)
  })

  it('stays put for a change within the page, and remembers that place for the new entry', () => {
    const { win } = page(10_580)
    const memory = scrollMemory(fakeStore())
    const keeper = scrollKeeper(memory)
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    scroll(win, keeper, 1500)
    keeper.arrive({ key: 'k1', ...home, navType: 'PUSH' }) // the "Latest meetings" pill
    expect(win.scrollY).toBe(1500)
    expect(memory.recall(entryId('k1', '/'))).toBe(1500)
    keeper.arrive({ key: 'k2', ...meeting, navType: 'PUSH' })
    keeper.arrive({ key: 'k1', ...home, navType: 'POP' })
    expect(win.scrollY).toBe(1500)
  })

  it('takes the reader’s own scroll after a scrollbar drag as the place', () => {
    const { win } = page(10_580)
    const memory = scrollMemory(fakeStore())
    const keeper = scrollKeeper(memory)
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    scroll(win, keeper, 3480)
    keeper.arrive({ key: 'k1', ...meeting, navType: 'PUSH' })
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    win.scrollY = 5200 // dragged, then a link is followed before any other scroll
    vi.advanceTimersByTime(100)
    expect(memory.recall(entryId('default', '/'))).toBe(5200)
  })

  it('falls back to the section the address names when the place in it can no longer be reached', () => {
    const { win, doc, section } = page(10_580)
    const keeper = scrollKeeper(scrollMemory(fakeStore()))
    keeper.arrive({ key: 'default', pathname: '/', hash: '#search', navType: 'POP' })
    scroll(win, keeper, 9000)
    keeper.arrive({ key: 'k1', ...meeting, navType: 'PUSH' })
    doc.documentElement.scrollHeight = 4000 // the results are gone
    keeper.arrive({ key: 'default', pathname: '/', hash: '#search', navType: 'POP' })
    vi.advanceTimersByTime(HOLD_MS + 100)
    expect(doc.getElementById).toHaveBeenCalledWith('search')
    expect(section.scrollIntoView).toHaveBeenCalledTimes(1)
  })

  it('does nothing the second time React runs the effect for the same entry', () => {
    const { win } = page(10_580)
    const keeper = scrollKeeper(scrollMemory(fakeStore()))
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    scroll(win, keeper, 700)
    keeper.arrive({ key: 'default', ...home, navType: 'POP' })
    expect(win.scrollY).toBe(700)
  })

  it('writes nothing of the address but its path: no token, no search words', () => {
    const { win } = page(10_580)
    const store = fakeStore()
    const keeper = scrollKeeper(scrollMemory(store))
    // The address was /?token=abc123&q=my+search: the keeper is never given the query string.
    keeper.arrive({ key: 'default', pathname: '/', hash: '', navType: 'POP' })
    scroll(win, keeper, 300)
    keeper.leave()
    expect(JSON.parse(store.values[SCROLL_KEY])).toEqual([['default /', 300]])
  })
})

describe('the component that applies it', () => {
  const read = (path: string) => readFileSync(fileURLToPath(new URL(path, import.meta.url)), 'utf8')

  it('is mounted once: two copies would each move the page', () => {
    expect(read('../main.tsx').match(/<ScrollToTop\b/g)).toHaveLength(1)
    expect(read('../App.tsx')).not.toMatch(/<ScrollToTop\b/)
  })

  it('takes the scroll from the browser, whose own attempt runs while the page is still short', () => {
    const source = read('../components/ScrollToTop.tsx')
    expect(source).toContain("window.history.scrollRestoration = 'manual'")
    expect(source).toMatch(/useLayoutEffect\(\(\) => \{\s*keeper\.arrive\(\{ key, pathname, hash, navType \}\)/)
    expect(source).toContain("window.addEventListener('scroll', keeper.scrolled")
    expect(source).toContain("window.addEventListener('pagehide', keeper.leave")
    // The query string never reaches the keeper: it can carry a sign-in token.
    expect(source).toContain('const { pathname, hash, key } = useLocation()')
  })

  it('the header never scrolls a page the reader is leaving, which would be saved as their place on it', () => {
    const header = read('../components/SiteHeader.tsx')
    // Home's logo and tab: the window is only moved when the reader is already on home.
    expect(header).toMatch(/\} else \{\s*if \(!onCleanHome && location\.hash\) navigate\([^\n]*\n\s*window\.scrollTo\(/)
    // The other tabs: only when the tab is the page they are on.
    expect(header).toMatch(/if \(href\.split\(\/\[\?#\]\/\)\[0\] === location\.pathname\) window\.scrollTo\(/)
  })

  it('home’s own scroll to a section gives way while a place is being held', () => {
    expect(read('../pages/HomeV9.tsx')).toMatch(/if \(holdingAt\(\) != null\) return/)
    expect(read('../components/search/SearchSection.tsx')).toMatch(/\|\| holdingAt\(\) != null\) return/)
  })
})
