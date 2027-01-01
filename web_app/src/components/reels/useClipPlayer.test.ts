// @vitest-environment node
// The one YouTube player behind Reels (#5900). A later clip is sent to the same player, since a phone starts a video by
// itself only in a player the reader has started; what the clip before says is ignored; and after skipping or asking for
// more, the clip's end second stops nothing. There is no DOM here, so React's hooks and the player are small stand-ins.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useClipPlayer } from './useClipPlayer'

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
      const value = typeof next === 'function' ? (next as (was: unknown) => unknown)(slot.value) : next
      if (Object.is(slot.value, value)) return
      slot.value = value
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

const HOST = 'https://www.youtube-nocookie.com'
const first = { id: 'a', videoId: 'abcdefghijk', start: 10, end: 70 }
const second = { id: 'b', videoId: 'abcdefghijk', start: 100, end: 160 }

let sent: { event: string; func?: string; args?: unknown[] }[]
let listeners: Set<(e: unknown) => void>
let frame: { contentWindow: { postMessage: (message: string) => void } }
let clip = first
let player: ReturnType<typeof useClipPlayer>

/** Draws and runs the effects until nothing changes. */
function draw(next = clip) {
  clip = next
  do {
    page.changed = false
    page.at = 0
    // The hooks are the stand-ins above, so this draws the player by calling it.
    // eslint-disable-next-line react-hooks/rules-of-hooks
    player = useClipPlayer(true, () => {}, clip)
    ;(player.frame as { current: unknown }).current = frame
    for (const run of page.effects.splice(0)) run()
  } while (page.changed)
}
function hear(message: object) {
  for (const listener of [...listeners]) listener({ origin: HOST, source: frame.contentWindow, data: JSON.stringify(message) })
  draw()
}
/** The player saying where it is, and whether it is playing (1), paused (2) or ended (0). */
const at = (currentTime: number, playerState: number) => hear({ event: 'infoDelivery', info: { currentTime, playerState } })
const ends = () => hear({ event: 'onStateChange', info: 0 })
const commands = () => sent.filter((m) => m.event === 'command').map((m) => [m.func, ...(m.args ?? [])])
const lastCommand = () => commands()[commands().length - 1]

beforeEach(() => {
  vi.useFakeTimers()
  Object.assign(page, { slots: [], effects: [] })
  sent = []
  listeners = new Set()
  clip = first
  frame = { contentWindow: { postMessage: (message) => void sent.push(JSON.parse(message)) } }
  vi.stubGlobal('window', {
    setInterval: (run: () => void, ms: number) => setInterval(run, ms),
    clearInterval: (id: ReturnType<typeof setInterval>) => clearInterval(id),
    addEventListener: (_: string, listener: (e: unknown) => void) => void listeners.add(listener),
    removeEventListener: (_: string, listener: (e: unknown) => void) => void listeners.delete(listener),
  })
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('the next clip', () => {
  it('is sent to the player already there, which keeps its address', () => {
    draw()
    at(11, 1)
    const src = player.src
    draw(second)
    expect(commands()).toContainEqual(['loadVideoById', { videoId: 'abcdefghijk', startSeconds: 100, endSeconds: 160 }])
    expect([player.take, player.src, player.ended]).toEqual([0, src, false])
  })

  it('takes no notice of an end that is the clip before’s', () => {
    draw()
    at(11, 1)
    draw(second)
    ends()
    at(69.5, 1)
    ends()
    expect(player.ended).toBe(false)
    at(101, 1)
    ends()
    expect(player.ended).toBe(true)
  })

  it('gets a new player when the one there has not answered yet', () => {
    draw()
    draw(second)
    expect(player.take).toBe(1)
    expect(player.src).toContain('100')
  })
})

describe('the end of a clip', () => {
  it('counts a player paused at the end second as ended', () => {
    draw()
    at(11, 1)
    at(69.8, 2)
    expect(player.ended).toBe(true)
  })

  it('is not there after skipping on', () => {
    draw()
    at(60, 1)
    expect(player.seek(15)).toBe(true)
    draw()
    const [func, to] = lastCommand()
    expect(func).toBe('seekTo')
    expect(to).toBeCloseTo(75, 0)
    at(90, 2)
    expect([player.ended, player.running]).toEqual([false, false])
  })

  it('sends on, once, a player that stops there all the same after a skip back', () => {
    draw()
    at(60, 1)
    player.seek(-15)
    at(70, 0)
    expect(lastCommand()).toEqual(['loadVideoById', { videoId: 'abcdefghijk', startSeconds: 70 }])
    expect(player.ended).toBe(false)
    at(71, 1)
    at(500, 0)
    expect(player.ended).toBe(true)
  })

  it('plays on with no end when the reader asks to keep watching', () => {
    draw()
    at(11, 1)
    at(70, 0)
    expect(player.ended).toBe(true)
    player.keepWatching()
    draw()
    expect(lastCommand()).toEqual(['loadVideoById', { videoId: 'abcdefghijk', startSeconds: 70 }])
    expect(player.ended).toBe(false)
  })

  it('does not skip before the player has said where it is', () => {
    draw()
    expect(player.seek(15)).toBe(false)
    expect(commands()).toEqual([])
  })
})

describe('a video YouTube won’t play here (#6010)', () => {
  it.each([100, 101, 150])('is refused on YouTube’s error %i, and the next clip gets a new player', (code) => {
    draw(first)
    const before = player.take
    hear({ event: 'onError', info: code })
    expect(player.refused).toBe(true)
    expect(player.running).toBe(false)
    draw(second)
    expect(player.refused).toBe(false)
    expect(player.running).toBe(true)
    expect(player.take).toBe(before + 1)
    expect(player.src).toContain('start=100')
  })

  it('is not refused on another error, such as a player that could not start', () => {
    draw(first)
    hear({ event: 'onError', info: 5 })
    expect(player.refused).toBe(false)
  })
})
