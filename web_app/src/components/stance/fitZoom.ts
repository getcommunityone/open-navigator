/**
 * The largest zoom, in whole hundredths between `min` and 1, at which `fits` holds (#1731). `min` when it holds at none.
 *
 * `fits` lays the block out at that zoom in the browser and says whether it ends above the bar, so each call costs a
 * layout: the search halves the range, about eight calls for the fit's 0.55 to 1 (1 itself, the smallest, then six halvings). It assumes what holds for a zoomed
 * block: if it fits at one zoom it fits at every smaller one. The same question always gets the same answer, which is
 * what lets the phone fit choose once instead of correcting itself as its chart catches up.
 */
export function largestZoomThatFits(fits: (zoom: number) => boolean, min: number): number {
  if (fits(1)) return 1
  let lo = Math.ceil(min * 100 - 1e-9)
  let hi = 99
  if (lo > hi || !fits(lo / 100)) return min
  // `lo` fits; find the last hundredth that does.
  while (lo < hi) {
    const mid = Math.ceil((lo + hi) / 2)
    if (fits(mid / 100)) lo = mid
    else hi = mid - 1
  }
  return lo / 100
}

/**
 * How many pixels to take off the part of a block that gives way first (#1724). A figure can name one part of itself, a
 * map, that may be drawn shorter: the phone fit shortens it before it zooms anything, because a zoom shrinks the figure's
 * controls and words along with the map. The part never goes under `min`; what is still over after that is the zoom's.
 */
export function flexCut(over: number, height: number, min: number): number {
  if (!(over > 0)) return 0
  return Math.min(over, Math.max(0, height - min))
}
