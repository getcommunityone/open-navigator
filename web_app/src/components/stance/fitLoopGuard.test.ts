import { describe, expect, it } from 'vitest'
import { createLoopGuard } from './fitLoopGuard'

const guard = () => createLoopGuard({ maxInWindow: 12, windowMs: 2000, maxInBurst: 40 })
/** How many measures, `step` ms apart, are allowed before one is refused (or `limit` if none is). */
const allowedBeforeRefusal = (step: number, limit = 500) => {
  const g = guard()
  for (let i = 0; i < limit; i++) if (!g.allow(1000 + i * step)) return i
  return limit
}

describe('the phone fit\'s loop guard (#1415, #1724)', () => {
  it('stops a layout that measures on every frame within a quarter of a second', () => {
    const n = allowedBeforeRefusal(16)
    expect(n).toBe(12)
    expect(n * 16).toBeLessThan(250)
  })

  it('lets an ordinary load through: seven measures in about a second, then quiet', () => {
    const g = guard()
    const load = [0, 43, 60, 73, 170, 691, 1073]
    expect(load.every((t) => g.allow(2000 + t))).toBe(true)
  })

  it('stops a slow loop too, one that never measures often enough to trip the rate', () => {
    // Every 200ms is ten in two seconds, under the rate. With no quiet gap it is refused at the 41st measure, 8s in.
    expect(allowedBeforeRefusal(200)).toBe(40)
    // Every 400ms the same way.
    expect(allowedBeforeRefusal(400)).toBe(40)
  })

  it('does not count measures that have a quiet gap between them as one run', () => {
    // A measure every 2.5 seconds (the late timers, a reader opening and closing things) is never a loop.
    expect(allowedBeforeRefusal(2500, 200)).toBe(200)
  })

  it('starts over after a quiet gap, and when told to', () => {
    const g = guard()
    for (let i = 0; i < 12; i++) expect(g.allow(i * 16)).toBe(true)
    expect(g.allow(12 * 16)).toBe(false)
    // After two quiet seconds the window is empty and the run is new.
    expect(g.allow(12 * 16 + 2001)).toBe(true)
    const h = guard()
    for (let i = 0; i < 13; i++) h.allow(i * 16)
    h.reset()
    expect(h.allow(13 * 16)).toBe(true)
  })
})
