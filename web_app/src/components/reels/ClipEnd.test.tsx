// @vitest-environment node
// What happens when a clip ends (#5900): the same meeting plays on at once, another meeting is named and starts after two
// seconds, and a press, something open over the card or a page out of sight keeps the reader where they are. There is no
// DOM here, so React's hooks and the page are small stand-ins. Every clip here is a test stand-in.
import type { ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Reel } from '../../utils/reels'
import ClipEnd from './ClipEnd'

const page = vi.hoisted(() => ({
  slots: [] as { value?: unknown; current?: unknown; deps?: unknown[]; cleanup?: void | (() => void) }[],
  at: 0,
  effects: [] as (() => void)[],
  changed: false,
}))
vi.mock('react', async (load) => ({
  ...(await load<typeof import('react')>()),
  useState: (first: unknown) => {
    const i = page.at++
    const slot = (page.slots[i] ??= { value: typeof first === 'function' ? (first as () => unknown)() : first })
    const set = (next: unknown) => {
      if (Object.is(slot.value, next)) return
      slot.value = next
      page.changed = true
    }
    return [slot.value, set]
  },
  useRef: (first: unknown) => (page.slots[page.at++] ??= { current: first }),
  useEffect: (run: () => void | (() => void), deps?: unknown[]) => {
    const slot = (page.slots[page.at++] ??= {})
    if (slot.deps && deps && deps.every((d, n) => Object.is(d, slot.deps![n]))) return
    page.effects.push(() => {
      slot.cleanup?.()
      slot.deps = deps
      slot.cleanup = run()
    })
  },
}))

const next = { headline: 'A vote on the pool', townName: 'Testville', place: 'Testville city' } as Reel
const none = () => {}
let props: Parameters<typeof ClipEnd>[0]
let box: ReactElement<{ onPointerDown: () => void; onFocus: () => void }>
let sight: 'visible' | 'hidden'
let watchers: Set<() => void>

function draw(change: Partial<typeof props> = {}) {
  props = { ...props, ...change }
  do {
    page.changed = false
    page.at = 0
    box = ClipEnd(props) as typeof box
    for (const run of page.effects.splice(0)) run()
  } while (page.changed)
}

beforeEach(() => {
  vi.useFakeTimers()
  Object.assign(page, { slots: [], at: 0, effects: [] })
  sight = 'visible'
  watchers = new Set()
  props = { next, inMeeting: false, onNext: vi.fn(), onKeep: none, onAgain: none }
  vi.stubGlobal('window', { setTimeout: (run: () => void, ms: number) => setTimeout(run, ms), clearTimeout: (id: ReturnType<typeof setTimeout>) => clearTimeout(id) })
  vi.stubGlobal('document', {
    get visibilityState() {
      return sight
    },
    addEventListener: (_: string, watch: () => void) => void watchers.add(watch),
    removeEventListener: (_: string, watch: () => void) => void watchers.delete(watch),
  })
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('what follows a clip', () => {
  it('plays the next clip of the same meeting at once', () => {
    draw({ inMeeting: true })
    expect(props.onNext).toHaveBeenCalledExactlyOnceWith(false)
  })

  it('waits two seconds before another meeting', () => {
    draw()
    vi.advanceTimersByTime(1999)
    expect(props.onNext).not.toHaveBeenCalled()
    vi.advanceTimersByTime(1)
    expect(props.onNext).toHaveBeenCalledExactlyOnceWith(false)
  })

  it('stays put after a press on the box', () => {
    draw()
    box.props.onPointerDown()
    draw()
    vi.advanceTimersByTime(10_000)
    expect(props.onNext).not.toHaveBeenCalled()
  })

  it('stays put when the keyboard reaches the box, with “Stay here” keeping its place', () => {
    draw()
    box.props.onFocus()
    draw()
    vi.advanceTimersByTime(10_000)
    expect(props.onNext).not.toHaveBeenCalled()
    expect(JSON.stringify(box)).toContain('invisible')
  })

  it('stays put while something is open over the card, and after it closes', () => {
    draw({ hold: true, inMeeting: true })
    draw({ hold: false })
    vi.advanceTimersByTime(10_000)
    expect(props.onNext).not.toHaveBeenCalled()
  })

  it('waits until the page is in sight', () => {
    sight = 'hidden'
    draw()
    vi.advanceTimersByTime(10_000)
    expect(props.onNext).not.toHaveBeenCalled()
    sight = 'visible'
    for (const watch of watchers) watch()
    vi.advanceTimersByTime(2000)
    expect(props.onNext).toHaveBeenCalledOnce()
  })

  it('does nothing by itself at the end of the list', () => {
    draw({ next: null })
    vi.advanceTimersByTime(10_000)
    expect(props.onNext).not.toHaveBeenCalled()
  })
})

describe('the box where the video was', () => {
  const words = (change: Partial<typeof props>) => {
    Object.assign(page, { slots: [], at: 0, effects: [] })
    return renderToStaticMarkup(<ClipEnd {...props} {...change} />)
  }

  it('names a clip from another meeting and its town, and offers to stay', () => {
    const box = words({})
    for (const said of ['Keep watching this meeting', 'Next in 2 seconds', 'A vote on the pool', 'Testville', 'Watch again', 'Stay here']) expect(box).toContain(said)
  })

  it('counts nothing down within a meeting', () => {
    const box = words({ inMeeting: true })
    expect(box).toContain('Next in this meeting')
    expect(box).not.toContain('Stay here')
    expect(box).not.toContain('Testville')
  })

  it('has no next button at the end of the list', () => {
    expect(words({ next: null })).not.toContain('clip-end-next')
  })
})
