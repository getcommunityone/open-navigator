/**
 * The phone fit's loop guard (#1415, #1724). A fit changes sizes, and a size change asks for another fit: when a layout
 * never settles, the fit has to stop asking. Two limits decide that, on the measures an observer asked for:
 *
 * - a rate: more than `maxInWindow` measures inside `windowMs`. A layout that measures on every frame passes it in a
 *   quarter of a second;
 * - a run: more than `maxInBurst` measures with no quiet gap of `windowMs` between any two. This is for a slow loop, one
 *   paced by a timer or a transition, that never measures often enough to pass the rate.
 *
 * An ordinary load is under both: measured on December 4, 2026 on the Over time screen, seven measures in 1.1 seconds as
 * the screen's parts arrived, then nothing. The earlier guard counted observer calls and allowed six in two seconds,
 * which that load passed, so the fit switched itself off and missed what came after.
 */
export interface LoopGuard {
  /** Record a measure at `now` (ms). False once the layout is judged a loop. */
  allow: (now: number) => boolean
  /** Start over: a real change of the window. */
  reset: () => void
}

export function createLoopGuard({ maxInWindow, windowMs, maxInBurst }: { maxInWindow: number; windowMs: number; maxInBurst: number }): LoopGuard {
  let recent: number[] = []
  let burst = 0
  let last = -Infinity
  return {
    allow: (now) => {
      recent = recent.filter((t) => now - t < windowMs)
      recent.push(now)
      if (now - last > windowMs) burst = 0
      burst += 1
      last = now
      return recent.length <= maxInWindow && burst <= maxInBurst
    },
    reset: () => {
      recent = []
      burst = 0
      last = -Infinity
    },
  }
}
