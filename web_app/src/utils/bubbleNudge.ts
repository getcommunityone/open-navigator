/**
 * #2411: a light, deterministic collision nudge for the town bubbles on a state map. Bubbles keep their sizes (they follow the
 * real meeting counts); only their places move, a few pixels, so the smaller ones in a dense cluster (Birmingham, Homewood and
 * Hoover; the Seattle area) are not hidden under the larger ones and can each be hovered or tapped.
 *
 * Everything is in SCREEN pixels: callers pass `scale` (map units per pixel) and the bubble radii in pixels. The same input
 * always gives the same output (no randomness; ties broken by id), so a re-render never shuffles the bubbles.
 */

export interface BubbleIn {
  id: string
  /** The true place, in map units. */
  x: number
  y: number
  /** Radius in pixels. */
  r: number
}

export interface BubbleOut extends BubbleIn {
  /** The true place (where the town is), in map units. */
  ox: number
  oy: number
  /** Pixels the bubble was moved from its true place. */
  moved: number
  /** True when it moved more than its own radius: draw a thin leader line back to the true place. */
  leader: boolean
}

export interface NudgeOptions {
  /** Map units per screen pixel. */
  scale: number
  /** Air left between two bubbles, in pixels. */
  gap?: number
  /** The most a bubble may move from its true place, in pixels. */
  maxMove?: number
  /** Relaxation passes. */
  passes?: number
}

const GOLDEN_ANGLE = 2.399963229728653

export function nudgeBubbles(items: readonly BubbleIn[], { scale, gap = 1.5, maxMove = 34, passes = 60 }: NudgeOptions): BubbleOut[] {
  const s = scale > 0 ? scale : 1
  // Larger first, so they hold their ground and the smaller ones give way; ids break ties.
  const order = [...items].sort((a, b) => b.r - a.r || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))
  const px = order.map((b) => ({ id: b.id, r: b.r, ox: b.x / s, oy: b.y / s, x: b.x / s, y: b.y / s }))
  for (let pass = 0; pass < passes; pass++) {
    let any = false
    for (let i = 0; i < px.length; i++) {
      for (let j = i + 1; j < px.length; j++) {
        const a = px[i]!
        const b = px[j]!
        const need = a.r + b.r + gap
        let dx = b.x - a.x
        let dy = b.y - a.y
        let d = Math.hypot(dx, dy)
        if (d >= need - 1e-6) continue
        any = true
        if (d < 1e-6) {
          // On the same spot: spread along a fixed spiral angle for this pair.
          const t = (i * 31 + j) * GOLDEN_ANGLE
          dx = Math.cos(t)
          dy = Math.sin(t)
          d = 1
        }
        const push = need - d
        // The larger bubble moves less (by the other's share of the radii).
        const shareA = b.r / (a.r + b.r)
        const ux = dx / d
        const uy = dy / d
        a.x -= ux * push * shareA * 0.6
        a.y -= uy * push * shareA * 0.6
        b.x += ux * push * (1 - shareA * 0.6)
        b.y += uy * push * (1 - shareA * 0.6)
        for (const q of [a, b]) {
          const mx = q.x - q.ox
          const my = q.y - q.oy
          const m = Math.hypot(mx, my)
          if (m > maxMove) {
            q.x = q.ox + (mx / m) * maxMove
            q.y = q.oy + (my / m) * maxMove
          }
        }
      }
    }
    if (!any) break
  }
  const byId = new Map(
    px.map((q) => {
      const moved = Math.hypot(q.x - q.ox, q.y - q.oy)
      return [q.id, { id: q.id, r: q.r, x: q.x * s, y: q.y * s, ox: q.ox * s, oy: q.oy * s, moved, leader: moved > q.r }] as const
    }),
  )
  // Back in the caller's order.
  return items.map((b) => byId.get(b.id)!)
}

/** The largest overlap (pixels, 0 when none) between any two of the bubbles; for tests and checks. */
export function worstOverlap(items: readonly BubbleIn[], scale: number): number {
  let worst = 0
  for (let i = 0; i < items.length; i++)
    for (let j = i + 1; j < items.length; j++) {
      const a = items[i]!
      const b = items[j]!
      worst = Math.max(worst, a.r + b.r - Math.hypot(a.x - b.x, a.y - b.y) / scale)
    }
  return worst
}
