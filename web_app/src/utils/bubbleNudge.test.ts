import { describe, expect, it } from 'vitest'
import { nudgeBubbles, worstOverlap, type BubbleIn } from './bubbleNudge'

// A Birmingham-like cluster: a big bubble with three smaller ones within a few pixels, and one far away. Radii are pixels,
// coordinates are map units at 0.5 units per pixel.
const SCALE = 0.5
const cluster: BubbleIn[] = [
  { id: 'birmingham', x: 100, y: 100, r: 20 },
  { id: 'homewood', x: 104, y: 103, r: 9 },
  { id: 'hoover', x: 96, y: 108, r: 6 },
  { id: 'vestavia', x: 103, y: 96, r: 5 },
  { id: 'mobile', x: 400, y: 400, r: 8 },
]

describe('the town bubble collision nudge (#2411)', () => {
  it('leaves no two bubbles overlapping beyond a pixel', () => {
    expect(worstOverlap(cluster, SCALE)).toBeGreaterThan(15)
    const out = nudgeBubbles(cluster, { scale: SCALE })
    expect(worstOverlap(out, SCALE)).toBeLessThan(1)
  })

  it('keeps every size (they follow the real meeting counts) and every bubble', () => {
    const out = nudgeBubbles(cluster, { scale: SCALE })
    expect(out.map((b) => [b.id, b.r])).toEqual(cluster.map((b) => [b.id, b.r]))
  })

  it('moves a bubble no more than the cap, and not one that has room', () => {
    const out = nudgeBubbles(cluster, { scale: SCALE, maxMove: 34 })
    for (const b of out) expect(b.moved).toBeLessThanOrEqual(34 + 1e-6)
    const far = out.find((b) => b.id === 'mobile')!
    expect([far.x, far.y, far.moved, far.leader]).toEqual([400, 400, 0, false])
  })

  it('remembers the true place and asks for a leader line only past its own radius', () => {
    const out = nudgeBubbles(cluster, { scale: SCALE })
    for (const b of out) {
      const t = cluster.find((c) => c.id === b.id)!
      expect([b.ox, b.oy]).toEqual([t.x, t.y])
      expect(b.leader).toBe(b.moved > b.r)
    }
    expect(out.find((b) => b.id === 'hoover')!.leader).toBe(true)
  })

  it('is deterministic, whatever the order the bubbles come in', () => {
    const a = nudgeBubbles(cluster, { scale: SCALE })
    const b = nudgeBubbles([...cluster].reverse(), { scale: SCALE })
    for (const x of a) {
      const y = b.find((q) => q.id === x.id)!
      expect(y.x).toBeCloseTo(x.x, 9)
      expect(y.y).toBeCloseTo(x.y, 9)
    }
  })

  it('pulls apart bubbles stacked on the very same spot', () => {
    const stack: BubbleIn[] = [
      { id: 'a', x: 10, y: 10, r: 8 },
      { id: 'b', x: 10, y: 10, r: 8 },
      { id: 'c', x: 10, y: 10, r: 8 },
    ]
    expect(worstOverlap(nudgeBubbles(stack, { scale: 1 }), 1)).toBeLessThan(1)
  })
})
