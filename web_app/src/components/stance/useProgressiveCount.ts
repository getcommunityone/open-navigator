import { useEffect, useState } from 'react'
import { useBoxFlight } from './BoxFlightProvider'

/**
 * How many of `total` items to draw now (#1458). A unit-box map is 2,240 to 4,188 `<rect>`s; mounting them in one commit is one
 * long task of seconds on a phone at 4x CPU. The first `step` are drawn at once and the rest follow, `step` per frame, so each
 * commit stays well under 100 ms and the map fills in over a few frames. It only grows: boxes already drawn are never
 * remounted, and a map that gets smaller is clamped. Under reduced motion the cost is the same, so it applies there too.
 */
export function useProgressiveCount(total: number, step = 400): number {
  const [shown, setShown] = useState(step)
  useEffect(() => {
    if (shown >= total) return
    const id = window.requestAnimationFrame(() => setShown((n) => (step >= total ? total : n + step)))
    return () => window.cancelAnimationFrame(id)
  }, [shown, total, step])
  return Math.min(shown, total)
}

/** Set from the hero place snapshot, before React paints the next map, so that map's first render is the whole grid. */
let flightGrid = false

/** The next map should mount every box on its first render (#1511). A 400-box first slice is the top of the state, then the rest pop in. */
export function armFlightGrid(): void {
  flightGrid = true
}

/**
 * The same slice mount as `useProgressiveCount`, except while a box flight is hiding the map (or one was just armed):
 * then the whole grid mounts immediately. A flight planned against the first 400 boxes lands a sparse cloud and the
 * rest of the map pops in when the canvas hands off (#1511).
 */
export function useFlightProgressiveCount(total: number, step = 400): number {
  const armed = flightGrid
  const flying = useBoxFlight().isFlying || armed
  useEffect(() => {
    if (armed && total > 0) flightGrid = false
  }, [armed, total])
  return useProgressiveCount(total, flying && total > 0 ? total : step)
}
