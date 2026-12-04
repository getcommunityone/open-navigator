/** Pure decisions that keep a chart from re-laying itself out in front of the reader (#1731). */

/**
 * The width a chart is laid out at. A real reading wins. A reading of 0 means the host is hidden or not laid out yet (the
 * phone fit hides blocks with display: none for a moment), so the last real width stays. The fallback is only for a chart
 * that has never had a real reading (no host at all, as in static markup).
 */
export function chartWidthOf(reading: number | null, lastReal: number | null, fallback: number): number {
  if (reading != null && reading > 0) return Math.round(reading)
  return lastReal ?? fallback
}

/**
 * Whether the squares glide to their new places in this render: only for a change of grouping at the same width. The first
 * draw, a change of width (the phone zoom arriving, a window resize) and a change of both place the squares at once.
 */
export function shouldSlide(o: { prevGrouping: string | null; grouping: string; prevWidth: number | null; width: number }): boolean {
  if (o.prevGrouping == null || o.prevWidth == null) return false
  return o.prevGrouping !== o.grouping && o.prevWidth === o.width
}
