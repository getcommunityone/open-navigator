// @vitest-environment node
// Back and Forward return the reader to where they were on a page (#5496).
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  documentReturned, entryId, HOLD_MS, holdPlace, SCROLL_ENTRIES, SCROLL_KEY, scrollMemory, scrollPlan, stopHolding,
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

  it('tells two documents that share the first history key apart by their address', () => {
    expect(entryId('default', '/', '')).not.toBe(entryId('default', '/reels', ''))
    expect(entryId('default', '/', '?feed=latest')).not.toBe(entryId('default', '/', ''))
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

  it('leaves Back from another page to a section to the page, which scrolls to it as it loads', () => {
    expect(scrollPlan({ returning: true, hash: '#search', previousPath: '/meetings/1', pathname: '/', saved: 5400 })).toBe('keep')
    expect(scrollPlan({ returning: true, hash: '#search', previousPath: null, pathname: '/', saved: 5400 })).toBe('keep')
  })

  it('never moves a story, which lands itself', () => {
    for (const pathname of ['/stories', '/stories/data-centers']) {
      expect(scrollPlan({ ...link, previousPath: '/', pathname })).toBe('keep')
      expect(scrollPlan({ ...back, previousPath: '/', pathname, saved: 1300 })).toBe('keep')
    }
    // A page whose name only starts the same way is an ordinary page.
    expect(scrollPlan({ ...link, previousPath: '/', pathname: '/stories-old' })).toBe('top')
  })
})

describe('how this document was opened', () => {
  afterEach(() => vi.unstubAllGlobals())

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
  afterEach(() => {
    stopHolding()
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  /** A page `height` tall in a window 800 tall. `scrollTo` moves it as a browser would, never past the end. */
  function page(height: number) {
    vi.useFakeTimers()
    const doc = { documentElement: { scrollHeight: height } }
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
    return { win, doc }
  }

  it('goes straight there when the page is already tall enough, without animating', () => {
    const { win } = page(10_000)
    holdPlace(3480)
    expect(win.scrollY).toBe(3480)
    expect(win.scrollTo).toHaveBeenCalledWith({ top: 3480, left: 0, behavior: 'instant' })
  })

  it('waits at the top of a page that is still short, then goes there once it has grown', () => {
    const { win, doc } = page(1127)
    holdPlace(3480)
    expect(win.scrollY).toBe(0)
    vi.advanceTimersByTime(400)
    expect(win.scrollY).toBe(0)
    doc.documentElement.scrollHeight = 10_580
    vi.advanceTimersByTime(100)
    expect(win.scrollY).toBe(3480)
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
    holdPlace(3480)
    win.scrollY = 5200
    vi.advanceTimersByTime(100)
    expect(win.scrollY).toBe(5200)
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
      doc.documentElement.scrollHeight = 10_580
      vi.advanceTimersByTime(1000)
      expect(win.scrollY, input).toBe(0)
      vi.useRealTimers()
    }
  })

  it('gives up after a few seconds: a page that never grows is left at the top', () => {
    const { win, doc } = page(1127)
    holdPlace(3480)
    vi.advanceTimersByTime(HOLD_MS + 100)
    expect(win.scrollY).toBe(0)
    doc.documentElement.scrollHeight = 10_580
    vi.advanceTimersByTime(1000)
    expect(win.scrollY).toBe(0)
  })

  it('lets go once the hold is over, so a later move is the reader’s own', () => {
    const { win } = page(10_000)
    holdPlace(3480)
    vi.advanceTimersByTime(HOLD_MS + 100)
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

describe('the component that applies it', () => {
  const read = (path: string) => readFileSync(fileURLToPath(new URL(path, import.meta.url)), 'utf8')

  it('is mounted once: two copies would each move the page', () => {
    expect(read('../main.tsx').match(/<ScrollToTop\b/g)).toHaveLength(1)
    expect(read('../App.tsx')).not.toMatch(/<ScrollToTop\b/)
  })

  it('takes the scroll from the browser, whose own attempt runs while the page is still short', () => {
    const source = read('../components/ScrollToTop.tsx')
    expect(source).toContain("window.history.scrollRestoration = 'manual'")
    expect(source).toContain('useLayoutEffect')
  })
})
